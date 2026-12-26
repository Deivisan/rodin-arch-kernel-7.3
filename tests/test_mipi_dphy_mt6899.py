# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checks for the MT6899 MIPI TX D-PHY skeleton.

Parses the authored sources (no kernel build needed) and proves
the safety contract: vendor bases/size, D-PHY not C-PHY, probe
refuses, no register writes, DTS instances disabled, config off.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
C = (ROOT / "drivers/phy/mediatek/phy-mtk-mipi-dphy-mt6899.c").read_text()
H = (ROOT / "drivers/phy/mediatek/phy-mtk-mipi-dphy-mt6899.h").read_text()
DTSI = (ROOT / "arch/arm64/boot/dts/mediatek/mt6899-mipi-dphy.dtsi").read_text()
CFG = (ROOT / "arch/arm64/configs/rodin-73-display-touch.config").read_text()


class TestMipiDphyMt6899(unittest.TestCase):
    def test_vendor_bases_and_size(self):
        self.assertIn("0x11e90000", H)
        self.assertIn("0x11ea0000", H)
        self.assertIn("MT6899_MIPI_TX_REG_SIZE\t\t0x1000", H)

    def test_dphy_not_cphy(self):
        self.assertIn(".cphy = false", C)
        self.assertIn("MT6899_MIPI_TX_DPHY", C)
        self.assertNotIn("mt6899-mipi-tx-cphy", C + DTSI)

    def test_probe_refuses(self):
        self.assertIn("refusing to drive hardware", C)
        self.assertGreaterEqual(C.count("return -ENODEV"), 3)

    def test_no_register_writes_or_clock_enable(self):
        for banned in ("writel", "writeb", "regmap_write",
                       "clk_prepare_enable", "clk_enable",
                       "devm_ioremap"):
            self.assertNotIn(banned, C)

    def test_dts_both_disabled_no_okay(self):
        self.assertEqual(DTSI.count('status = "disabled"'), 2)
        self.assertNotIn('status = "okay"', DTSI)
        self.assertIn("dispsys-sel-offset = <0x170 0x174>", DTSI)

    def test_config_symbol_off(self):
        self.assertIn("# CONFIG_PHY_MTK_MIPI_DPHY_MT6899 is not set", CFG)
        self.assertIsNone(re.search(r"^CONFIG_PHY_MTK_MIPI_DPHY_MT6899=",
                                    CFG, re.M))


if __name__ == "__main__":
    unittest.main()
