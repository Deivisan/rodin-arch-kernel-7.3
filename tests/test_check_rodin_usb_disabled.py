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


def run(dtsi=None, board=None, frag=None, defc=None,
        configs=None, dtsdir=None):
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
        if configs is not None:
            cdir = td / "configs"
            cdir.mkdir()
            for name, text in configs.items():
                (cdir / name).write_text(text)
            args += ["--configs-dir", str(cdir)]
        if dtsdir is not None:
            ddir = td / "dts"
            ddir.mkdir()
            for name, text in dtsdir.items():
                (ddir / name).write_text(text)
            args += ["--dts-dir", str(ddir)]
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
            'compatible = "mediatek,mt6899-xsphy", "mediatek,xsphy";',
            'compatible = "mediatek,mt6899-xsphy", "mediatek,xsphy";', 1)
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
            "xs-phy@11c93000", "xs-phy@11c90000")), "unit-address")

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

    # --- lane27: bypasses that passed the old checker ---
    def test_board_second_block_okay_fails(self):
        self.assertFails(run(board=self.board +
                             '\n&ssusb { status = "okay"; };\n'),
                         "&ssusb")

    def test_board_delete_property_fails(self):
        self.assertFails(run(board=self.board +
                             "\n&ssusb { /delete-property/ "
                             "status; };\n"), "&ssusb")

    def test_board_delete_node_fails(self):
        self.assertFails(run(board=self.board +
                             "\n/delete-node/ &ssusb;\n"),
                         "&ssusb")

    def test_status_no_spaces_dup_okay_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            'status = "disabled";',
            'status = "disabled"; status="okay";', 1)), "ssusb")

    def test_comment_string_cannot_hide_okay(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            'status = "disabled";',
            'status = "disabled"; x = "/*"; '
            'status = "okay"; y = "*/";', 1)))

    def test_superspeed_with_decoy_fails(self):
        mut = self.dtsi.replace('"high-speed"', '"super-speed"')
        mut = mut.replace('compatible = "mediatek,mtk-xhci";',
                          'compatible = "mediatek,mtk-xhci"; '
                          'maximum-speed = "high-speed";')
        self.assertFails(run(dtsi=mut), "maximum-speed")

    def test_dr_mode_host_with_decoy_fails(self):
        mut = self.dtsi.replace('dr_mode = "otg";',
                                'dr_mode = "host";')
        mut = mut.replace('compatible = "mediatek,mtk-xhci";',
                          'compatible = "mediatek,mtk-xhci"; '
                          'dr_mode = "otg";')
        self.assertFails(run(dtsi=mut), "dr_mode")

    def test_reg_size_drift_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            "0x11201000 0 0x2e00", "0x11201000 0 0x99900")),
            "reg")

    def test_ippc_reg_drift_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            "0x11203e00 0 0x0100", "0x11209000 0 0x0100")),
            "reg")

    def test_reg_names_swap_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            'reg-names = "mac", "ippc";',
            'reg-names = "ippc", "mac";')), "reg-names")

    def test_include_only_in_comment_fails(self):
        self.assertFails(run(board=self.board.replace(
            '#include "mt6899-usb.dtsi"',
            '/* #include "mt6899-usb.dtsi" */')), "include")

    def test_dwc3_host_gadget_config_fails(self):
        self.assertFails(run(frag=self.frag +
                             "CONFIG_USB_DWC3_HOST=y\n"
                             "CONFIG_USB_DWC3_GADGET=y\n"),
                         "CONFIG_USB_DWC3_HOST")

    def test_duplicate_config_symbol_fails(self):
        self.assertFails(run(frag=self.frag.replace(
            "# CONFIG_USB_DWC3 is not set",
            "CONFIG_USB_DWC3=y\n"
            "# CONFIG_USB_DWC3 is not set")), "duplicate")

    def test_extra_child_node_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            "usb_host:", 'gadget { status="okay"; }; usb_host:')),
            "children")

    def test_vbus_supply_provider_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            'dr_mode = "otg";',
            'dr_mode = "otg"; vbus-supply = <&x>;')),
            "props")

    def test_phy_cells_drift_fails(self):
        self.assertFails(run(dtsi=self.dtsi.replace(
            "#phy-cells = <1>;", "#phy-cells = <0>;", 1)),
            "#phy-cells")

    def test_gadget_configfs_fora_do_espelho_fails(self):
        # lane1797: remover do fragmento quebra o mirror exato.
        self.assertFails(run(frag=self.frag.replace(
            "CONFIG_USB_CONFIGFS_F_HID=y\n", "")), "CONFIG_USB_CONFIGFS_F_HID")

    def test_gadget_funcao_nova_outro_config_fails(self):
        self.assertFails(run(configs={
            "rodin-73-usb.config": self.frag,
            "rodin_defconfig": self.defc,
            "extra.config": "CONFIG_USB_CONFIGFS_F_PRINTER=y\n"
                            "CONFIG_USB_G_ETHER=y\n"}),
            "fora da superficie exata")

    def test_configfs_diverge_outro_config_fails(self):
        self.assertFails(run(configs={
            "rodin-73-usb.config": self.frag,
            "rodin_defconfig": self.defc,
            "extra.config": "CONFIG_USB_CONFIGFS_F_HID=m\n"}), "mirror")

    def test_gadget_duplicado_defconfig_fails(self):
        self.assertFails(run(defc=self.defc +
                             "CONFIG_USB_GADGET=y\n"), "duplicate")

    def test_roles_typec_diverge_fragmento_fails(self):
        self.assertFails(run(frag=self.frag.replace(
            "# CONFIG_TYPEC_UCSI is not set", "CONFIG_TYPEC_UCSI=m")),
            "CONFIG_TYPEC_UCSI")

    def test_dwc3_in_other_config_fails(self):
        self.assertFails(run(configs={
            "rodin-73-usb.config": self.frag,
            "rodin_defconfig": self.defc,
            "rodin-73-power-failclosed.config":
                "CONFIG_USB_DWC3=y\n"}), "DWC3")

    # --- lane1810: HID/input-USB era default y omitido; off passava ---
    def test_usb_hid_off_defconfig_fails(self):
        self.assertFails(run(defc=self.defc.replace(
            "CONFIG_USB_HID=y", "# CONFIG_USB_HID is not set")),
            "CONFIG_USB_HID")

    def test_hid_generic_missing_fragment_fails(self):
        self.assertFails(run(frag=self.frag.replace(
            "CONFIG_HID_GENERIC=y\n", "")), "CONFIG_HID_GENERIC")

    def test_hid_core_module_defconfig_fails(self):
        # =m: HID_* especializados =y nao podem depender de core =m;
        # espelho exige =y exato, nao "ligado de algum jeito".
        self.assertFails(run(defc=self.defc.replace(
            "CONFIG_HID=y", "CONFIG_HID=m")), "CONFIG_HID")

    def test_input_off_fragment_fails(self):
        self.assertFails(run(frag=self.frag.replace(
            "CONFIG_INPUT=y", "# CONFIG_INPUT is not set")),
            "CONFIG_INPUT")

    def test_hid_duplicate_symbol_fails(self):
        self.assertFails(run(defc=self.defc +
                             "CONFIG_USB_HID=m\n"), "duplicate")

    def test_hid_diverges_other_config_fails(self):
        self.assertFails(run(configs={
            "rodin-73-usb.config": self.frag,
            "rodin_defconfig": self.defc,
            "extra.config": "# CONFIG_USB_HID is not set\n"}),
            "CONFIG_USB_HID")

    def test_mirror_symbol_diverges_other_config_fails(self):
        self.assertFails(run(configs={
            "rodin-73-usb.config": self.frag,
            "rodin_defconfig": self.defc,
            "extra.config": "CONFIG_USB_MTU3=m\n"}), "mirror")

    # --- lane 07-usb-gadget: cadeia configfs adb/mtp pinada ---
    def test_configfs_fs_off_defconfig_fails(self):
        self.assertFails(run(defc=self.defc.replace(
            "CONFIG_CONFIGFS_FS=y", "# CONFIG_CONFIGFS_FS is not set")),
            "CONFIG_CONFIGFS_FS")

    def test_libcomposite_missing_fragment_fails(self):
        self.assertFails(run(frag=self.frag.replace(
            "CONFIG_USB_LIBCOMPOSITE=y\n", "")),
            "CONFIG_USB_LIBCOMPOSITE")

    def test_f_fs_module_outro_config_fails(self):
        # =m: FunctionFS core nao pode ser modulo com CONFIGFS_F_FS=y
        # (adb/MTP mortos); divergencia em qualquer .config = FAIL.
        self.assertFails(run(configs={
            "rodin-73-usb.config": self.frag,
            "rodin_defconfig": self.defc,
            "extra.config": "CONFIG_USB_F_FS=m\n"}), "CONFIG_USB_F_FS")

    # --- lane1756: override em dtsi irmao incluido depois do usb ---
    def test_sibling_dtsi_label_override_fails(self):
        self.assertFails(run(dtsdir={
            "mt6899-pinmux.dtsi":
                '&ssusb { phys = <&u2port0 0>; };\n'}),
            "mt6899-pinmux.dtsi")

    def test_sibling_dtsi_flip_okay_fails(self):
        self.assertFails(run(dtsdir={
            "mt6899-sensors.dtsi":
                '&u3phy { status = "okay"; };\n'}), "&u3phy")

    def test_sibling_dtsi_clean_passes(self):
        r = run(dtsdir={"mt6899-pinmux.dtsi":
                        "/* &ssusb so em comentario */\n"})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
