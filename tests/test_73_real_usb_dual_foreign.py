#!/usr/bin/env python3
"""Lane1866: dual-role estrangeiro CDNS/MUSB/CHIPIDEA fail-closed.

Rodin USB e MTU3+mtk-xhci; CDNS3/MUSB/CHIPIDEA ligados no
defconfig escapavam do checker DWC-only, que o mini-build nem
chamava. NAO-FLASHABLE, HW=0.
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
CHECKER = ROOT / "scripts/check-rodin-usb-disabled.py"
FRAG = CFG / "rodin-73-usb.config"
DEFC = CFG / "rodin_defconfig"
DTSI = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi"


def run(frag=None, defc=None, dtsi=None, configs=None):
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        args = []
        for flag, text, src in (("--fragment", frag, FRAG),
                                ("--defconfig", defc, DEFC),
                                ("--dtsi", dtsi, DTSI)):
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
                              capture_output=True, text=True,
                              timeout=30)


class UsbDualForeign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frag = FRAG.read_text()
        cls.defc = DEFC.read_text()
        cls.dtsi = DTSI.read_text()

    def assertFails(self, r, needle):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(needle, r.stdout)

    def test_positive_e_mini_build_chama_checker(self):
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("CDNS/MUSB/CHIPIDEA off", r.stdout)
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-usb-disabled.py", mini)

    def test_defconfig_cdns3_on_fails(self):
        mut = self.defc.replace("# CONFIG_USB_CDNS3 is not set",
                                "CONFIG_USB_CDNS3=m", 1)
        self.assertNotEqual(mut, self.defc)
        self.assertFails(run(defc=mut), "CONFIG_USB_CDNS3")

    def test_fragmento_sem_pin_musb_fails(self):
        mut = self.frag.replace("# CONFIG_USB_MUSB_HDRC is not set\n",
                                "", 1)
        self.assertNotEqual(mut, self.frag)
        self.assertFails(run(frag=mut), "CONFIG_USB_MUSB_HDRC absent")

    def test_outro_fragmento_chipidea_host_fails(self):
        r = run(configs={"x.config": "CONFIG_USB_CHIPIDEA_HOST=y\n"})
        self.assertFails(r, "CONFIG_USB_CHIPIDEA_HOST=y")

    def test_duplicado_last_wins_fails(self):
        mut = self.defc + "CONFIG_USB_CHIPIDEA=y\n"
        self.assertFails(run(defc=mut), "duplicate CONFIG_USB_CHIPIDEA")

    def test_token_cdns3_no_dtsi_fails(self):
        self.assertFails(run(dtsi=self.dtsi + "\ncdns3\n"),
                         "estrangeiro")


if __name__ == "__main__":
    unittest.main()
