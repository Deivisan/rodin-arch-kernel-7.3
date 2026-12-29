#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Testes negativos LVTS efuse/canal (rodin 7.3, NAO-FLASHABLE).

Positivo: staging + mt6899.dtsi da base (somente leitura) PASS.
Negativos: cada mutacao isolada tem que reprovar (rc=1) com o
codigo esperado -- canal 29/duplicado/hex/celula extra, zona
extra/renomeada, trip/polling alterados, cooling inventado,
status okay direto e via overlay, efuse parcial/exato/sem
cells, gate true, tabela efuse reordenada, binding aberto.
Host C compilado e executado (gates sem caminho de sucesso).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

STAGING = Path(__file__).resolve().parent.parent
# default = raiz do repo (CI/runner); RODIN73_BASE so p/ staging externo
BASE = Path(os.environ.get("RODIN73_BASE", STAGING))
DTSI = BASE / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
CHECKER = STAGING / "scripts/check-lvts-efuse-canal.py"
EFUSE_NAMES = ", ".join(f'"lvts_e_data{i}"' for i in range(1, 10))


def run(staging, dts_files):
    cmd = [sys.executable, str(CHECKER), "--staging", str(staging)]
    for d in dts_files:
        cmd += ["--dts", str(d)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.returncode, json.loads(p.stdout)


class LvtsEfuseCanal(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lvts04-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.stage = self.tmp / "staging"
        shutil.copytree(STAGING, self.stage,
                        ignore=shutil.ignore_patterns("*.patch",
                                                      "README.md"))
        self.dts = self.tmp / "mt6899.dtsi"
        self.orig = DTSI.read_text(encoding="utf-8")
        self.dts.write_text(self.orig, encoding="utf-8")

    def mutate_dts(self, old, new, count=1):
        assert old in self.orig, old
        self.dts.write_text(self.orig.replace(old, new, count),
                            encoding="utf-8")

    def expect_fail(self, code, extra_dts=()):
        rc, out = run(self.stage, [self.dts, *extra_dts])
        self.assertEqual(rc, 1, out)
        self.assertFalse(out["ok"])
        self.assertFalse(out["authorizes_flip"])
        self.assertTrue(any(code in e for e in out["errors"]),
                        f"{code} not in {out['errors']}")

    def test_positivo_29_zonas_inertes(self):
        rc, out = run(self.stage, [self.dts])
        self.assertEqual(rc, 0, out)
        self.assertEqual(out["zones"], 29)
        self.assertEqual(out["channels"], "0..28")
        self.assertEqual(out["cooling_maps"], 0)
        self.assertEqual(out["efuse_cells_described"], 0)
        self.assertFalse(out["authorizes_flip"])
        self.assertFalse(out["flashable"])
        self.assertEqual(out["hw"], 0)

    def test_canal_29(self):
        self.mutate_dts("thermal-sensors = <&lvts 28>;",
                        "thermal-sensors = <&lvts 29>;")
        self.expect_fail("DTS_ZONA_SENSOR:gpu2")

    def test_canal_duplicado(self):
        self.mutate_dts("thermal-sensors = <&lvts 28>;",
                        "thermal-sensors = <&lvts 27>;")
        self.expect_fail("DTS_ZONA_SENSOR:gpu2")

    def test_canal_hex(self):
        self.mutate_dts("thermal-sensors = <&lvts 28>;",
                        "thermal-sensors = <&lvts 0x1c>;")
        self.expect_fail("DTS_ZONA_SENSOR:gpu2")

    def test_canal_celula_extra(self):
        self.mutate_dts("thermal-sensors = <&lvts 28>;",
                        "thermal-sensors = <&lvts 28 0>;")
        self.expect_fail("DTS_ZONA_SENSOR:gpu2")

    def test_zona_renomeada(self):
        self.mutate_dts("\t\tgpu2 {", "\t\tgpuX {")
        self.expect_fail("DTS_ZONAS_NOMES_ORDEM")

    def test_trip_e_polling(self):
        self.mutate_dts("temperature = <119000>;",
                        "temperature = <85000>;")
        self.expect_fail("DTS_ZONA_TRIP_TEMP:soc-max")
        self.mutate_dts("polling-delay = <0>;",
                        "polling-delay = <1000>;")
        self.expect_fail("DTS_ZONA_POLLING:soc-max")

    def test_trip_polling_duplicados(self):
        # A second, wrong prop after the good one must fail:
        # first-match search used to pass all of these.
        cases = [
            ("temperature = <119000>;",
             "temperature = <119000>;\n\t\t\t\ttemperature = <20000>;",
             "DTS_ZONA_TRIP_TEMP:soc-max"),
            ("hysteresis = <2000>;",
             "hysteresis = <2000>;\n\t\t\t\thysteresis = <0>;",
             "DTS_ZONA_TRIP_HYST:soc-max"),
            ('type = "critical";',
             'type = "critical";\n\t\t\t\ttype = "passive";',
             "DTS_ZONA_TRIP_TIPO:soc-max"),
            ("polling-delay = <0>;",
             "polling-delay = <0>;\n\t\t\tpolling-delay = <1000>;",
             "DTS_ZONA_POLLING:soc-max"),
            ("polling-delay-passive = <0>;",
             "polling-delay-passive = <0>;\n"
             "\t\t\tpolling-delay-passive = <1000>;",
             "DTS_ZONA_POLLING:soc-max"),
        ]
        for old, new, code in cases:
            self.mutate_dts(old, new)
            self.expect_fail(code)

    def test_cooling_inventado(self):
        self.mutate_dts("\t\tgpu2 {",
                        "\t\tgpu2 {\n\t\t\tcooling-maps { };")
        self.expect_fail("DTS_COOLING_INVENTADO")

    def test_status_okay_direto(self):
        # Primeira ocorrencia apos o no lvts: ancora no bloco.
        self.mutate_dts('thermal-sensor@10315000 {',
                        'thermal-sensor@10315000 {\n'
                        '\t\t\tstatus = "okay";')
        self.expect_fail("DTS_LVTS_NAO_DISABLED")

    def test_overlay_okay(self):
        over = self.tmp / "rodin.dts"
        over.write_text('&lvts {\n\tstatus = "okay";\n};\n',
                        encoding="utf-8")
        self.expect_fail("DTS_OVERLAY_LVTS_OKAY", [over])

    def test_overlay_efuse(self):
        over = self.tmp / "rodin.dts"
        over.write_text(
            f'&lvts {{\n\tnvmem-cell-names = {EFUSE_NAMES};\n}};\n',
            encoding="utf-8")
        self.expect_fail("DTS_OVERLAY_LVTS_PROP_SEM_PROVA", [over])

    def test_efuse_exato_sem_prova_reprova(self):
        self.mutate_dts(
            '#thermal-sensor-cells = <1>;',
            '#thermal-sensor-cells = <1>;\n'
            f'\t\t\tnvmem-cell-names = {EFUSE_NAMES};')
        self.expect_fail("DTS_LVTS_PROP_SEM_PROVA:nvmem-cell-names")

    def test_efuse_parcial(self):
        self.mutate_dts(
            '#thermal-sensor-cells = <1>;',
            '#thermal-sensor-cells = <1>;\n'
            '\t\t\tnvmem-cell-names = "lvts_e_data1";')
        self.expect_fail("DTS_LVTS_PROP_SEM_PROVA:nvmem-cell-names")

    def test_gate_true(self):
        h = self.stage / "drivers/thermal/mt6899-lvts.h"
        h.write_text(h.read_text().replace(
            ".calibration_described = false",
            ".calibration_described = true"))
        self.expect_fail("GATE_NAO_FALSE:calibration_described")

    def test_define_gate_prefixo(self):
        # Prefixo nao e valor: 29U<<1=58, 9U+1=10, falsehood
        # e duplicados casavam a regex sem ancora.
        h = self.stage / "drivers/thermal/mt6899-lvts.h"
        orig = h.read_text()
        cases = [
            ("#define MT6899_LVTS_NUM_CHANNELS 29U",
             "#define MT6899_LVTS_NUM_CHANNELS 29U<<1",
             "NUM_CHANNELS_DEFINE!=29"),
            ("#define MT6899_LVTS_NUM_EFUSE_CELLS 9U",
             "#define MT6899_LVTS_NUM_EFUSE_CELLS 9U+1",
             "NUM_EFUSE_DEFINE!=9"),
            (".hw_validated = false",
             ".hw_validated = falsehood",
             "GATE_NAO_FALSE:hw_validated"),
            (".hw_validated = false,",
             ".hw_validated = false,\n\t.hw_validated = true,",
             "GATE_NAO_FALSE:hw_validated"),
        ]
        for old, new, code in cases:
            assert old in orig, old
            h.write_text(orig.replace(old, new, 1))
            self.expect_fail(code)
        h.write_text(orig + "\n#define MT6899_LVTS_NUM_CHANNELS 58U\n")
        self.expect_fail("NUM_CHANNELS_DEFINE!=29")

    def test_tabela_efuse_reordenada(self):
        h = self.stage / "drivers/thermal/mt6899-lvts.h"
        h.write_text(h.read_text().replace(
            '"lvts_e_data1", "lvts_e_data2"',
            '"lvts_e_data2", "lvts_e_data1"'))
        self.expect_fail("TABELA_EFUSE")

    def test_acesso_hw(self):
        c = self.stage / "drivers/thermal/mt6899-lvts.c"
        c.write_text(c.read_text() + "\n/* x */ void *p = ioremap;\n")
        self.expect_fail("ACESSO_PROIBIDO:ioremap")

    def test_binding_aberto(self):
        y = (self.stage / "Documentation/devicetree/bindings"
             "/thermal/mediatek,mt6899-lvts.yaml")
        y.write_text(y.read_text().replace(
            "unevaluatedProperties: false",
            "unevaluatedProperties: true"))
        self.expect_fail("BINDING_ADDITIONAL_PROPERTIES_NAO_FALSE")

    def test_binding_denylist_mutantes(self):
        # Denylist exata: abrir/remover/duplicar prop fechada
        # reprova; "prop: false" e proibicao, nao abertura.
        y = (self.stage / "Documentation/devicetree/bindings"
             "/thermal/mediatek,mt6899-lvts.yaml")
        orig = y.read_text()
        cases = [
            ("abrir clocks", "  clocks: false\n",
             "  clocks:\n    maxItems: 1\n",
             "BINDING_PROP_NAO_PROVADA:clocks:"),
            ("abrir cooling-maps", "  cooling-maps: false\n",
             "  cooling-maps:\n    maxItems: 1\n",
             "BINDING_PROP_NAO_PROVADA:cooling-maps:"),
            ("remover nvmem-cells", "  nvmem-cells: false\n", "",
             "BINDING_DENYLIST:nvmem-cells:x0"),
            ("duplicar clocks false", "  clocks: false\n",
             "  clocks: false\n  clocks: false\n",
             "BINDING_DENYLIST:clocks:x2"),
            ("duplicar clocks schema", "  clocks: false\n",
             "  clocks: false\n  clocks:\n    maxItems: 1\n",
             "BINDING_PROP_NAO_PROVADA:clocks:"),
        ]
        for name, old, new, code in cases:
            assert old in orig, name
            y.write_text(orig.replace(old, new, 1))
            with self.subTest(mutante=name):
                self.expect_fail(code)
        y.write_text(orig)

    def test_host_c_gates(self):
        exe = self.tmp / "host_test"
        p = subprocess.run(
            ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
             str(STAGING / "tests/host_test_lvts_efuse_canal.c"),
             "-o", str(exe)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        p = subprocess.run([str(exe)], capture_output=True,
                           text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("PASS host_test", p.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
