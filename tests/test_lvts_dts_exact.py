#!/usr/bin/env python3
"""Testes LVTS DTS-exact + gate (NAO-FLASHABLE, HW=0).

Positivo: DTS/driver reais da arvore (leitura) + gate novo.
Negativos (mutacao em memoria): reg, SPI, cells, status,
provider prop (antes so warning), canal 29, cooling, gate
com return 0, driver com writel/of_iomap, ilegivel exit 2.
Roda: python3 -B -m unittest tests.test_lvts_dts_exact
"""
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve()
ROOT = pathlib.Path(os.environ.get("RODIN73_ROOT", HERE.parents[1]))
DTS = (ROOT / "arch/arm64/boot/dts/mediatek/mt6899.dtsi").read_text()
GATE = (HERE.parents[1] /
        "drivers/thermal/mt6899-lvts-gate.h").read_text()
DRIVER = ((ROOT / "drivers/thermal/mt6899-lvts.c").read_text() + "\n" +
          (ROOT / "drivers/thermal/mt6899-lvts.h").read_text())
CHECKER = HERE.parents[1] / "scripts/check-lvts-dts-exact.py"

spec = importlib.util.spec_from_file_location("lvts_exact", CHECKER)
CHK = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CHK)


def mut_dts(old, new):
    assert old in DTS, old
    return CHK.check_dts(DTS.replace(old, new, 1))


class TestLvtsDtsExact(unittest.TestCase):
    def test_positivo_real(self):
        self.assertEqual(CHK.check_dts(DTS), [])
        self.assertEqual(CHK.check_gate(GATE), [])
        self.assertEqual(CHK.check_driver(DRIVER), [])

    def test_positivo_cli(self):
        r = subprocess.run(
            [sys.executable, "-B", str(CHECKER),
             "--dts", str(ROOT /
                          "arch/arm64/boot/dts/mediatek/mt6899.dtsi"),
             "--gate", str(HERE.parents[1] /
                           "drivers/thermal/mt6899-lvts-gate.h")],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('"authorizes_flip": false', r.stdout)

    def test_negativo_reg_e_spi(self):
        self.assertTrue(mut_dts("0x10316000", "0x10317000"))
        self.assertTrue(mut_dts("GIC_SPI 656", "GIC_SPI 657"))
        self.assertTrue(mut_dts("#thermal-sensor-cells = <1>",
                                "#thermal-sensor-cells = <0>"))

    def test_negativo_status_e_provider(self):
        node = DTS.split("lvts: thermal-sensor@10315000", 1)
        bad = node[0] + "lvts: thermal-sensor@10315000" + \
            node[1].replace('status = "disabled"',
                            'status = "okay"', 1)
        self.assertTrue(CHK.check_dts(bad))
        # Provider nao provado: erro, nao warning (furo antigo).
        bad = node[0] + "lvts: thermal-sensor@10315000" + \
            node[1].replace('status = "disabled";',
                            'clocks = <&topckgen 1>;\n'
                            '\t\t\tstatus = "disabled";', 1)
        errs = CHK.check_dts(bad)
        self.assertTrue(any("PROP_NAO_PROVADA" in e for e in errs), errs)

    def test_negativo_canal_e_cooling(self):
        self.assertTrue(mut_dts("thermal-sensors = <&lvts 28>",
                                "thermal-sensors = <&lvts 29>"))
        self.assertTrue(CHK.check_dts(
            DTS + "\nzone { cooling-maps { }; };\n"))

    def test_negativo_gate_e_driver(self):
        self.assertTrue(CHK.check_gate(
            GATE.replace("return -ENODEV;", "return 0;", 1)))
        self.assertTrue(CHK.check_gate(
            GATE.replace("MT6899_LVTS_GATE_NUM_CHANNELS 29U",
                         "MT6899_LVTS_GATE_NUM_CHANNELS 28U", 1)))
        self.assertTrue(CHK.check_driver(DRIVER + "\nwritel(1, p);\n"))
        self.assertTrue(CHK.check_driver(DRIVER + "\nof_iomap(np, 0);\n"))
        self.assertTrue(CHK.check_driver(
            DRIVER.replace(".cooling_allowed = false",
                           ".cooling_allowed = true", 1)))

    def test_negativo_override_e_status_duplicado(self):
        # &lvts fora do no habilita sem tocar o corpo conferido.
        self.assertTrue(CHK.check_dts(
            DTS + '\n&lvts {\n\tstatus = "okay";'
                  '\n\tclocks = <&topckgen 1>;\n};\n'))
        self.assertTrue(CHK.check_dts(
            DTS + "\n&lvts { /delete-property/ status; };\n"))
        node = DTS.split("lvts: thermal-sensor@10315000", 1)
        bad = node[0] + "lvts: thermal-sensor@10315000" + \
            node[1].replace('status = "disabled";',
                            'status = "disabled";\n'
                            '\t\t\tstatus = "okay";', 1)
        self.assertTrue(CHK.check_dts(bad))

    def test_negativo_gate_retorno_sucesso_disfarcado(self):
        for expr in ("(0)", "0x0", "!1"):
            bad = GATE.replace("return -ENODEV;",
                               f"return {expr};", 1)
            self.assertNotEqual(bad, GATE)
            self.assertTrue(CHK.check_gate(bad), expr)
        # "/*" em string nao abre comentario p/ esconder sucesso.
        bad = GATE.replace(
            "return -ENODEV;",
            'const char *a = "/*"; return 0;'
            ' const char *b = "*/"; return -ENODEV;', 1)
        self.assertTrue(CHK.check_gate(bad))

    def test_negativo_driver_gate_true_extra(self):
        self.assertTrue(CHK.check_driver(
            DRIVER + "\nstruct s {int hw_validated;} y ="
                     " { .hw_validated = true };\n"))

    def test_negativo_cli_rc1(self):
        # CLI negativo de verdade (antes so ilegivel rc=2):
        # mutante em arquivo tem que sair rc=1, nao so em memoria.
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            dts, gate = td / "x.dtsi", td / "gate.h"
            gate.write_text(GATE)
            dts.write_text(DTS + '\n&lvts { status = "okay"; };\n')
            r = subprocess.run(
                [sys.executable, "-B", str(CHECKER),
                 "--dts", str(dts), "--gate", str(gate)],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("DTS_LVTS_OVERRIDE", r.stdout)
            dts.write_text(DTS)
            gate.write_text(GATE.replace("return -ENODEV;",
                                         "return (0);", 1))
            r = subprocess.run(
                [sys.executable, "-B", str(CHECKER),
                 "--dts", str(dts), "--gate", str(gate)],
                capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("GATE_RETORNO_NAO_RECUSA", r.stdout)

    def test_negativo_ilegivel_exit2(self):
        r = subprocess.run(
            [sys.executable, "-B", str(CHECKER), "--dts", "/nonexistent",
             "--gate", "/nonexistent"],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 2)
        self.assertIn('"authorizes_flip": false', r.stdout)


if __name__ == "__main__":
    unittest.main()
