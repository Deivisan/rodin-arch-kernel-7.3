#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Mutantes do guard power/reset/PHY (rodin 7.3, HW=0)."""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "guard", ROOT / "scripts/check-rodin-power-reset-phy.py")
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

BASE = """
/ {
	soc {
		hfrpsys: power-controller@1163e000 {
			compatible = "mediatek,mt6899-hfrp-power-controller";
			reg = <0 0x1163e000 0 0x1000>;
			#power-domain-cells = <1>;
			status = "disabled";
			power-domain@15 { reg = <21>; status = "disabled"; };
		};
		ufsphy: ufsphy@112a0000 {
			compatible = "mediatek,mt6899-ufsphy";
			reg = <0 0x112a0000 0 0x10000>;
			#phy-cells = <0>;
			status = "disabled";
		};
		consumer: dev@0 {
			power-domains = <&hfrpsys 21>;
			phys = <&ufsphy>;
			status = "disabled";
		};
	};
};
"""


def errs(text):
    return guard.check_dts({"x.dtsi": text})[0]


class PowerResetPhy(unittest.TestCase):
    def test_base_passa(self):
        self.assertEqual(errs(BASE), [])

    def test_consumidor_okay_provider_disabled_reprova(self):
        t = BASE.replace('phys = <&ufsphy>;\n\t\t\tstatus = "disabled";',
                         'phys = <&ufsphy>;\n\t\t\tstatus = "okay";')
        self.assertTrue(any("consumidor okay" in e for e in errs(t)))

    def test_provider_sem_status_reprova(self):
        t = BASE.replace('#phy-cells = <0>;\n\t\t\tstatus = "disabled";',
                         '#phy-cells = <0>;')
        self.assertTrue(any("fail-open" in e for e in errs(t)))

    def test_id_buraco_hwv_reprova(self):
        # 18 = DIS1_SHUTDOWN (HWV): macro existe, filho reg nao.
        t = BASE.replace("<&hfrpsys 21>", "<&hfrpsys 18>")
        self.assertTrue(any("sem filho reg" in e for e in errs(t)))

    def test_aridade_phy_reprova(self):
        t = BASE.replace("phys = <&ufsphy>;", "phys = <&ufsphy 1>;")
        self.assertTrue(any("aridade" in e for e in errs(t)))

    def test_ref_orfa_reprova(self):
        t = BASE.replace("phys = <&ufsphy>;", "phys = <&nada>;")
        self.assertTrue(any("inexistente" in e for e in errs(t)))

    def test_reset_sem_inventario_reprova(self):
        t = BASE.replace("phys = <&ufsphy>;",
                         "phys = <&ufsphy>;\n\t\t\tresets = <&hfrpsys 0>;")
        self.assertTrue(any("resets=" in e for e in errs(t)))

    def test_cells_divergente_inventario_reprova(self):
        t = BASE.replace("#power-domain-cells = <1>;",
                         "#power-domain-cells = <2>;")
        self.assertTrue(any("inventario" in e for e in errs(t)))


if __name__ == "__main__":
    unittest.main()
