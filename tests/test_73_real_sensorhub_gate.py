#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane 04-sensores rodada2: camada sensorhub fail-closed.

GREEN: checker na arvore real + host test do gate/parser compilado
e executado (cc do runner, sem kernel/HW). RED: >=6 mutantes em
copia minima da arvore, cada um tem que reprovar o checker.
Roda no CI pelo glob test_73_real_* (run-lane-tests). HW=0.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-sensorhub-gate.py"

# Arquivos que o checker le; a copia mutante preserva os caminhos.
FILES = [
    "drivers/iio/sensors/rodin-sensorhub-gate.h",
    "drivers/iio/sensors/rodin-sensorhub.c",
    "drivers/iio/sensors/Kconfig.sensorhub",
    "drivers/iio/sensors/Makefile.sensorhub",
    "docs/subsystems/sensores-sensorhub.md",
    "arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi",
    "Documentation/devicetree/bindings/iio/mediatek,mt6899-sensorhub.yaml",
    "tests/host_test_rodin_sensorhub_gate.c",
    "arch/arm64/configs/rodin-73-scp-sensorhub.config",
    "arch/arm64/configs/rodin_defconfig",
]


def run_checker(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=60)


class SensorhubGate(unittest.TestCase):
    def test_checker_green_arvore_real(self):
        r = run_checker(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_host_gate_parser_compila_e_passa(self):
        with tempfile.TemporaryDirectory() as td:
            exe = Path(td) / "host_test_sensorhub"
            cc = shutil.which("cc") or shutil.which("gcc")
            self.assertIsNotNone(cc, "cc ausente no runner")
            r = subprocess.run(
                [cc, "-std=c11", "-Wall", "-Wextra", "-Werror",
                 "-I", str(ROOT / "drivers/iio/sensors"),
                 "-I", str(ROOT / "include"),
                 "-o", str(exe),
                 str(ROOT / "tests/host_test_rodin_sensorhub_gate.c")],
                capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            r = subprocess.run([str(exe)], capture_output=True, text=True,
                               timeout=30)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("PASS", r.stdout)

    def _mutant(self, rel, old, new):
        td = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, td, ignore_errors=True)
        root = Path(td)
        for f in FILES:
            dst = root / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / f, dst)
        p = root / rel
        text = p.read_text()
        self.assertIn(old, text, f"mutante sem alvo em {rel}: {old!r}")
        p.write_text(text.replace(old, new, 1))
        return run_checker(root)

    def test_mutantes_mortos(self):
        gate = "drivers/iio/sensors/rodin-sensorhub-gate.h"
        driver = "drivers/iio/sensors/rodin-sensorhub.c"
        mutants = [
            # 1 flip da constante de prova sem HW
            (gate, "#define RODIN_SENSORHUB_HW_PROVEN 0",
             "#define RODIN_SENSORHUB_HW_PROVEN 1"),
            # 2 ativacao liberada
            (gate, "\treturn -EPERM;", "\treturn 0;"),
            # 3 leitura liberada
            (gate, "\treturn -EOPNOTSUPP;", "\treturn 0;"),
            # 4 parser sem teto de valor
            (gate, "RODIN_SENSORHUB_VALUE_ABS_MAX\t((int)BIT(20))",
             "RODIN_SENSORHUB_VALUE_ABS_MAX\t((int)BIT(30))"),
            # 5 probe sem chamar o gate
            (driver, "rodin_sensorhub_gate_probe(enabled, foreign, false,",
             "0 /*"),
            # 6 compatible inventado
            (driver, '.compatible = "mediatek,mt6899-sensorhub"',
             '.compatible = "mediatek,mt6899-sensorhub-inventado"'),
            # 7 no DTS ligado
            ("arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi",
             'sensorhub: sensorhub {\n\t\tcompatible = '
             '"mediatek,mt6899-sensorhub";\n\t\tstatus = "disabled";',
             'sensorhub: sensorhub {\n\t\tcompatible = '
             '"mediatek,mt6899-sensorhub";\n\t\tstatus = "okay";'),
            # 8 simbolo com default y
            ("drivers/iio/sensors/Kconfig.sensorhub",
             "\tdefault n", "\tdefault y"),
            # 9 flip de config no fragmento
            ("arch/arm64/configs/rodin-73-scp-sensorhub.config",
             "# CONFIG_IIO is not set", "CONFIG_IIO=y"),
            # 10 acesso a hardware disfarcado no driver
            (driver, "module_platform_driver(rodin_sensorhub_driver);",
             "module_platform_driver(rodin_sensorhub_driver);\n"
             "/* ioremap */"),
            # 11 prop inventada no node (reg/clocks passavam no
            # regex antigo disabled/reg-less do checker)
            ("arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi",
             'status = "disabled";\n\t};',
             'status = "disabled";\n\t\tclocks = <&scp>;\n\t};'),
            # 12 filho inventado no node reservado
            ("arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi",
             'status = "disabled";\n\t};',
             'status = "disabled";\n\t\taccel { };\n\t};'),
            # 13 foreign forjado no driver
            (driver, "bool foreign = !shape_ok;",
             "bool foreign = false;"),
            # 14 gate ignorando foreign
            (gate, "if (foreign)\n\t\treturn -EINVAL;",
             "if (0)\n\t\treturn -EINVAL;"),
            # 15 binding aberto com prop nova
            ("Documentation/devicetree/bindings/iio/"
             "mediatek,mt6899-sensorhub.yaml",
             "  status:\n    const: disabled",
             "  clocks:\n    maxItems: 1\n\n"
             "  status:\n    const: disabled"),
        ]
        self.assertGreaterEqual(len(mutants), 6)
        for i, (rel, old, new) in enumerate(mutants, 1):
            with self.subTest(mutante=i, arquivo=rel):
                r = self._mutant(rel, old, new)
                self.assertNotEqual(
                    r.returncode, 0,
                    f"mutante {i} sobreviveu: {r.stdout}{r.stderr}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
