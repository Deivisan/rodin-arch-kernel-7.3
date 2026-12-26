#!/usr/bin/env python3
"""USB MTU3/xhci/xsphy checker: positive + fail-closed negatives.

Rodin USB is MTU3 + mtk-xhci + xsphy/tphy, NOT DWC3.  Negatives
cover DWC3 (compatible and CONFIG), flip to "okay" without
phys/clocks/power-domain/supply/role-switch providers, invented
provider references, config mirror breaks and board-override loss.
NAO-FLASHABLE, HW=0.
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DTSI = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi"
BOARD = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
FRAG = ROOT / "arch/arm64/configs/rodin-73-usb.config"
DEFC = ROOT / "arch/arm64/configs/rodin_defconfig"
CHECKER = ROOT / "scripts/check-rodin-usb-disabled.py"


def run(dtsi=None, board=None, frag=None, defc=None):
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        args = []
        for flag, text, src in (("--dtsi", dtsi, DTSI),
                                ("--board", board, BOARD),
                                ("--fragment", frag, FRAG),
                                ("--defconfig", defc, DEFC)):
            if text is not None:
                p = td / src.name
                p.write_text(text)
                args += [flag, str(p)]
        return subprocess.run([sys.executable, str(CHECKER), *args],
                              capture_output=True, text=True, timeout=30)


class UsbDisabled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dtsi = DTSI.read_text()
        cls.board = BOARD.read_text()
        cls.frag = FRAG.read_text()
        cls.defc = DEFC.read_text()

    def assertFails(self, r, needle=""):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        if needle:
            self.assertIn(needle, r.stdout)

    def test_positive(self):
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("5/5 nodes disabled", r.stdout)
        self.assertIn("DWC3/DWC2 off", r.stdout)

    def test_flip_ssusb_okay_sem_phy_clocks_fails(self):
        r = run(dtsi=self.dtsi.replace('status = "disabled";',
                                       'status = "okay";', 1))
        self.assertFails(r, "flip okay sem provider")
        self.assertIn("phys", r.stdout)
        self.assertIn("clocks", r.stdout)

    def test_flip_xhci_okay_fails(self):
        # 2nd status in file is xhci0's
        parts = self.dtsi.split('status = "disabled";')
        mut = 'status = "disabled";'.join(parts[:2]) + \
            'status = "okay";' + 'status = "disabled";'.join(parts[2:])
        self.assertFails(run(dtsi=mut), "usb_host")

    def test_flip_u3phy_okay_fails(self):
        mut = self.dtsi.replace(
            'compatible = "mediatek,xsphy";',
            'compatible = "mediatek,xsphy";', 1)
        parts = mut.split('status = "disabled";')
        mut = 'status = "disabled";'.join(parts[:3]) + \
            'status = "okay";' + 'status = "disabled";'.join(parts[3:])
        self.assertFails(run(dtsi=mut), "u3phy")

    def test_status_missing_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            '\t\t\tstatus = "disabled";\n', "", 1)))

    def test_dwc3_compatible_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            '"mediatek,mt6899-mtu3", "mediatek,mtu3"',
            '"mediatek,mt6899-dwc3", "snps,dwc3"')), "DWC3")

    def test_dwc3_config_fragment_fails(self):
        self.assertFails(run(frag=self.frag.replace(
            "# CONFIG_USB_DWC3 is not set", "CONFIG_USB_DWC3=y")),
            "CONFIG_USB_DWC3")

    def test_dwc3_config_defconfig_fails(self):
        self.assertFails(run(defc=self.defc.replace(
            "# CONFIG_USB_DWC3 is not set", "CONFIG_USB_DWC3=m", 1)),
            "CONFIG_USB_DWC3")

    def test_xhci_mtk_missing_defconfig_fails(self):
        self.assertFails(run(defc=self.defc.replace(
            "CONFIG_USB_XHCI_MTK=m\n", "")), "CONFIG_USB_XHCI_MTK")

    def test_mirror_break_fails(self):
        self.assertFails(run(frag=self.frag.replace(
            "CONFIG_USB_MTU3=y", "CONFIG_USB_MTU3=m")), "mirror")

    def test_invented_phy_provider_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            'dr_mode = "otg";',
            'dr_mode = "otg";\n\t\t\tphys = <&u2port0 0>;')),
            "provider")

    def test_invented_clocks_provider_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            'dr_mode = "otg";',
            'dr_mode = "otg";\n\t\t\tclocks = <&topckgen 1>;')),
            "provider")

    def test_unit_address_drift_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            "usb-phy0@11c93000", "usb-phy0@11c90000")), "unit-address")

    def test_superspeed_claim_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            '"high-speed"', '"super-speed"')), "maximum-speed")

    def test_board_override_removed_fails(self):
        self.assertFails(run(board=self.board.replace(
            '&ssusb {\n\tstatus = "disabled";\n};\n', "")),
            "&ssusb")

    def test_board_flip_okay_fails(self):
        self.assertFails(run(board=self.board.replace(
            '&u3phy {\n\tstatus = "disabled";',
            '&u3phy {\n\tstatus = "okay";')), "&u3phy")


if __name__ == "__main__":
    unittest.main()
