#!/usr/bin/env python3
"""Unit-address / reg consistency for the reachable mt6899-rodin DTS.

Pins the final node names/paths fixed for dtc simple_bus_reg and
unique_unit_address warnings, and the fail-closed contract: no
status flip here (uart0 stays the only "okay", in the board file).
NAO-FLASHABLE, HW=0.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DTS = ROOT / "arch/arm64/boot/dts/mediatek"


def read(name):
    return (DTS / name).read_text()


class UnitAddress(unittest.TestCase):
    def test_reg_vs_unit_renames(self):
        # unit address == first reg window; reg order untouched
        self.assertIn("apu_top_3: apu-top-3@1c000000 {", read("mt6899-apu.dtsi"))
        self.assertNotIn("apu-top-3@190f0000 {", read("mt6899-apu.dtsi"))
        usb = read("mt6899-usb.dtsi")
        self.assertIn("u3phy: usb-phy0@11c93000", usb)
        self.assertIn("u3port0: usb3-phy0@11c93400", usb)
        self.assertIn("u2port0: usb2-phy0@11c90000", usb)

    def test_no_reg_nodes_nested_not_simple_bus(self):
        self.assertIn("\tconnfem: connfem {", read("mt6899-connsys.dtsi"))
        self.assertIn("\tpcie_eint: pcie-eint {", read("mt6899-pcie.dtsi"))

    def test_duplicate_unit_aliases_nested_labels_kept(self):
        self.assertIn("\twifi: wifi@18000000 {", read("mt6899-connsys.dtsi"))
        self.assertIn("afe_clk: syscon@11050000 {", read("mt6899.dtsi"))
        gpio = read("mt6899-gpio-eint.dtsi")
        self.assertIn("&pio {", gpio)
        self.assertIn("gpio: gpio@10005000 {", gpio)

    def test_mt6363_include_after_root(self):
        dtsi = read("mt6899.dtsi")
        self.assertGreater(dtsi.rindex('#include "mt6899-mt6363.dtsi"'),
                           dtsi.rindex("\n};"))

    def test_no_okay_flip_in_touched_fragments(self):
        for name in ("mt6899.dtsi", "mt6899-apu.dtsi", "mt6899-usb.dtsi",
                     "mt6899-connsys.dtsi", "mt6899-pcie.dtsi",
                     "mt6899-gpio-eint.dtsi"):
            # anchored: a comment in mt6899.dtsi quotes vendor okay
            self.assertIsNone(
                re.search(r'^\s*status = "okay";', read(name), re.M), name)

    def test_final_paths_in_checkers(self):
        # orch1 replaced the hardcoded fdtget path list with total
        # status coverage over every DTB node; the renamed/nested
        # paths above are covered by enumeration, not by listing.
        # Assert that contract instead of reintroducing the list,
        # and that no stale pre-rename path survives in the script.
        build = (ROOT / "scripts/build-rodin-dtb.sh").read_text()
        self.assertIn("check-rodin-status-coverage.py", build)
        self.assertIn("TOTAL status coverage", build)
        for stale in ("/soc/wifi@18000000", "/soc/connfem ",
                      "/soc/gpio@10005000", "/soc/syscon@11050000",
                      "/soc/apu-top-3@190f0000", "/soc/usb-phy0@11c90000"):
            self.assertNotIn(stale, build)
        apu = (ROOT / "scripts/check-rodin-apu-iommu-power-disabled.sh"
               ).read_text()
        self.assertIn("/soc/apu-top-3@1c000000", apu)


if __name__ == "__main__":
    unittest.main()
