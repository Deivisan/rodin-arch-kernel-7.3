#!/usr/bin/env python3
"""Lane1833: USB serial/ACM estrangeiros off fail-closed.

CP210x/FTDI/OPTION/ACM nao tem hardware provado no rodin e o
host USB segue disabled (HW=0): familia inteira pinada off no
defconfig, no fragmento e no espelho seed-off, gateada pelo
checker (chamado no mini-build) e no .config resolvido.
NAO-FLASHABLE, HW=0.
"""
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
FRAG = CFG / "rodin-73-usb.config"
DEFC = CFG / "rodin_defconfig"
SEED = CFG / "seed-off.config"
CHECKER = ROOT / "scripts/check-rodin-usb-disabled.py"
MINI = ROOT / "scripts/ci/mini-build.sh"
PINS = ("CONFIG_USB_ACM", "CONFIG_USB_SERIAL",
        "CONFIG_USB_SERIAL_CP210X", "CONFIG_USB_SERIAL_FTDI_SIO",
        "CONFIG_USB_SERIAL_OPTION")
FAMILY_ON = re.compile(
    r"^CONFIG_USB_(?:SERIAL(?:_\w+)?|ACM)=[ym]$", re.M)


def run(frag=None, defc=None, configs=None):
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        args = []
        for flag, text, name in (("--fragment", frag, "f.config"),
                                ("--defconfig", defc, "d.config")):
            if text is not None:
                p = td / name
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


class UsbSerialEstrangeiro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frag = FRAG.read_text()
        cls.defc = DEFC.read_text()

    def assertFails(self, r):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FAIL", r.stdout)

    def test_pins_e_familia_off_em_todo_config(self):
        for path in (FRAG, DEFC, SEED):
            lines = path.read_text().splitlines()
            for sym in PINS:
                self.assertIn(f"# {sym} is not set", lines, path.name)
        for p in sorted(CFG.glob("*.config")) + [DEFC]:
            self.assertIsNone(FAMILY_ON.search(p.read_text()), p.name)

    def test_checker_positivo_e_chamado_no_mini_build(self):
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("USB serial/ACM estrangeiros off", r.stdout)
        mini = MINI.read_text()
        self.assertIn("check-rodin-usb-disabled.py", mini)
        self.assertIn("CONFIG_USB_(SERIAL", mini)

    def test_flip_defconfig_fails(self):
        self.assertFails(run(defc=self.defc.replace(
            "# CONFIG_USB_SERIAL is not set", "CONFIG_USB_SERIAL=m")))

    def test_pin_apagado_ou_comentario_fails(self):
        self.assertFails(run(frag=self.frag.replace(
            "# CONFIG_USB_ACM is not set\n", "")))
        self.assertFails(run(frag=self.frag.replace(
            "# CONFIG_USB_ACM is not set",
            "# CONFIG_USB_ACM is not set (so comentario)")))

    def test_familia_em_outro_fragmento_fails(self):
        self.assertFails(run(configs={
            "extra.config": "CONFIG_USB_SERIAL_PL2303=m\n"}))

    def test_duplicado_last_wins_fails(self):
        self.assertFails(run(frag=self.frag +
                             "# CONFIG_USB_SERIAL is not set\n"))


if __name__ == "__main__":
    unittest.main()
