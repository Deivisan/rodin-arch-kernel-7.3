#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes anti-decoy dos gates charger: flip real reprova mesmo com
decoy em comentario; decoy em comentario sozinho nao reprova."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECK = "scripts/check-rodin-charger-gates-anti-decoy.py"
FILES = [
    "arch/arm64/boot/dts/mediatek/mt6899-rodin-charger-onda5.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi",
    "drivers/power/supply/mt6363-charger-rodin.c",
    "drivers/mfd/mt6375-rodin.c",
    "drivers/mfd/mt6375-rodin.h",
    CHECK,
]
ONDA5, CHARGER, MT6363, DRV6363, DRV6375, HDR6375 = FILES[:6]


class T(unittest.TestCase):
    def run_tree(self, mutate=None):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            for f in FILES:
                (td / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / f, td / f)
            if mutate:
                mutate(td)
            return subprocess.run(
                [sys.executable, str(td / CHECK), str(td)],
                capture_output=True, text=True)

    def mut(self, path, old, new, count=1):
        def go(td):
            p = td / path
            s = p.read_text()
            self.assertIn(old, s)
            p.write_text(s.replace(old, new, count))
        r = self.run_tree(go)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_limpo_passa(self):
        r = subprocess.run([sys.executable, str(ROOT / CHECK), str(ROOT)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_decoy_so_em_comentario_passa(self):
        def go(td):
            p = td / ONDA5
            p.write_text(p.read_text() +
                         '\n/* status = "okay"; rodin,charge-enable = <1>;'
                         ' .limits_validated = 1 */\n')
        r = self.run_tree(go)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_gate_um(self):
        self.mut(ONDA5, "rodin,charge-enable = <0>;",
                 "rodin,charge-enable = <1>;")

    def test_gate_um_com_decoy_zero_em_comentario(self):
        self.mut(ONDA5, "rodin,charge-enable = <0>;",
                 "rodin,charge-enable = <1>; /* rodin,charge-enable = <0>; */")

    def test_gate_celula_extra(self):
        self.mut(ONDA5, "rodin,pd-enable = <0>;", "rodin,pd-enable = <0 1>;")

    def test_gate_removido(self):
        self.mut(ONDA5, "\t\trodin,prova-hw = <0>;\n", "")

    def test_status_okay_sem_espacos(self):
        self.mut(ONDA5, 'status = "disabled";', 'status="okay";')

    def test_status_duplicado_disabled_depois_okay(self):
        self.mut(ONDA5, 'status = "disabled";',
                 'status = "disabled"; status = "okay";')

    def test_delete_property(self):
        self.mut(ONDA5, 'status = "disabled";',
                 '/delete-property/ status; status = "disabled";')

    def test_mt6375_charger_okay_multilinha(self):
        self.mut(CHARGER,
                 'compatible = "mediatek,mt6375-chg";\n\t\t\tstatus = "disabled";',
                 'compatible = "mediatek,mt6375-chg";\n\t\t\tstatus =\n\t\t\t\t"okay";')

    def test_mt6375_status_removido_decoy_comentario(self):
        self.mut(CHARGER,
                 'reg = <0x34>;\n\t\tstatus = "disabled";',
                 'reg = <0x34>; /* status = "disabled"; */')

    def test_mt6375_compatible_fallback(self):
        self.mut(CHARGER, 'compatible = "mediatek,mt6375-chg";',
                 'compatible = "mediatek,mt6375-chg", "mediatek,mt6375";')

    def test_flip_barramento_i2c5(self):
        self.mut(CHARGER, "&i2c5 {", '&i2c5 {\n\tstatus = "okay";')

    def test_gate_fora_da_onda5(self):
        self.mut(CHARGER, 'compatible = "mediatek,mt6375-chg";',
                 'compatible = "mediatek,mt6375-chg";\n\t\t\trodin,charge-enable = <1>;')

    def test_mt6363_main_okay(self):
        self.mut(MT6363, 'status = "disabled";', 'status="okay";')

    def test_rail_always_on(self):
        self.mut(MT6363, "regulator-allow-set-load;",
                 "regulator-allow-set-load;\n\t\t\t\tregulator-always-on;")

    def test_limits_um_com_decoy_zero(self):
        self.mut(DRV6363, ".limits_validated = 0,",
                 ".limits_validated = 1, /* .limits_validated = 0 */")

    def test_set_property(self):
        self.mut(DRV6363, ".get_property = mt6363_charger_get_property,",
                 ".get_property = mt6363_charger_get_property,\n"
                 "\t.set_property = mt6363_charger_get_property,")

    def test_probe_gate_return_zero_com_decoy(self):
        self.mut(HDR6375,
                 "mt6375_rodin_probe_gate(void)\n{\n\treturn -MT6375_RODIN_ENODEV;",
                 "mt6375_rodin_probe_gate(void)\n{\n\treturn 0;"
                 " /* return -MT6375_RODIN_ENODEV; */")

    def test_validate_filho_faltando_return_zero(self):
        self.mut(HDR6375,
                 "if (!c->has_charger_child || !c->has_gauge_child)\n"
                 "\t\treturn -MT6375_RODIN_ENODEV;",
                 "if (!c->has_charger_child || !c->has_gauge_child)\n"
                 "\t\treturn 0;")

    def test_mt6375_probe_return_zero(self):
        self.mut(DRV6375, "return dev_err_probe(dev, mt6375_rodin_probe_gate(),",
                 "return 0; return dev_err_probe(dev, mt6375_rodin_probe_gate(),")


if __name__ == "__main__":
    unittest.main()
