#!/usr/bin/env python3
"""Onda2/3 USB MTU3/xhci: duplicata last-wins + TYPEC_* family.

Rodin USB e MTU3+mtk-xhci+xsphy, NAO DWC3; nos disabled,
NAO-FLASHABLE, HW=0. Mutacoes que passavam (ou crashavam) no
checker em 92db9afa: prop duplicada no no, duplicata de
simbolo fora de CONFIG (NameError DWC_SYM), provider Type-C
estrangeiro ligado, SIDEBAND fora do mirror.
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DTSI = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi"
FRAG = ROOT / "arch/arm64/configs/rodin-73-usb.config"
DEFC = ROOT / "arch/arm64/configs/rodin_defconfig"
CHECKER = ROOT / "scripts/check-rodin-usb-disabled.py"


def run(dtsi=None, frag=None, defc=None, configs=None):
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        args = []
        for flag, text, src in (("--dtsi", dtsi, DTSI),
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
        return subprocess.run([sys.executable, str(CHECKER), *args],
                              capture_output=True, text=True, timeout=30)


class UsbMtu3Onda23(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dtsi = DTSI.read_text()
        cls.frag = FRAG.read_text()
        cls.defc = DEFC.read_text()

    def assertFails(self, r, needle=""):
        # FAIL nomeado rc=1, nunca traceback (NameError antigo).
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr)
        if needle:
            self.assertIn(needle, r.stdout)

    def test_positive_disabled(self):
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("5/5 nodes disabled", r.stdout)

    def test_dup_reg_last_wins_fails(self):
        mut = self.dtsi.replace(
            'reg-names = "mac", "ippc";',
            'reg-names = "mac", "ippc";\n'
            '\t\t\treg = <0 0xdead0000 0 0x1000>;', 1)
        self.assertFails(run(dtsi=mut), "duplicate prop reg")

    def test_dup_compatible_dwc3_fails(self):
        mut = self.dtsi.replace(
            'compatible = "mediatek,mtk-xhci";',
            'compatible = "mediatek,mtk-xhci";\n'
            '\t\t\t\tcompatible = "snps,dwc3";', 1)
        self.assertFails(run(dtsi=mut), "duplicate prop compatible")

    def test_dup_unknown_config_no_traceback(self):
        mut = self.frag + "CONFIG_USB_GADGET_FOO=y\n" \
            "CONFIG_USB_GADGET_FOO=m\n"
        self.assertFails(run(frag=mut), "duplicate")

    def test_typec_provider_fragment_fails(self):
        mut = self.frag.replace("# CONFIG_TYPEC_FUSB302 is not set",
                                "CONFIG_TYPEC_FUSB302=y")
        self.assertFails(run(frag=mut), "CONFIG_TYPEC_FUSB302")

    def test_typec_mux_outro_config_fails(self):
        self.assertFails(run(configs={
            "rodin-73-usb.config": self.frag,
            "rodin_defconfig": self.defc,
            "outro.config": "CONFIG_TYPEC_MUX_PS883X=y\n"}),
            "CONFIG_TYPEC_MUX_PS883X")

    def test_sideband_mirror_break_fails(self):
        mut = self.frag.replace("CONFIG_USB_XHCI_SIDEBAND=y\n", "")
        self.assertFails(run(frag=mut), "CONFIG_USB_XHCI_SIDEBAND")


if __name__ == "__main__":
    unittest.main()
