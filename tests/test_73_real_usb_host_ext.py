#!/usr/bin/env python3
"""USB host estrangeiro residual (lane1858): fail-closed.

Rodin (MT6899) USB host e mtk-xhci + MTU3/xsphy; nao ha no
EHCI/OHCI/ISP1760 nem xHCI PCI Renesas no DTS. Esses drivers
vinham =y/=m do seed GKI e o checker so gateava DWC2/3, alem de
nunca ser chamado pelo mini-build. Negativos: cada estrangeiro
ligado em defconfig/fragmento/outro config, duplicado last-wins
e pin falso em comentario tem que FAIL. NAO-FLASHABLE, HW=0.
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FRAG = ROOT / "arch/arm64/configs/rodin-73-usb.config"
DEFC = ROOT / "arch/arm64/configs/rodin_defconfig"
SEED = ROOT / "arch/arm64/configs/seed-off.config"
CHECKER = ROOT / "scripts/check-rodin-usb-disabled.py"
MINI = ROOT / "scripts/ci/mini-build.sh"
FOREIGN = ("CONFIG_USB_XHCI_PCI_RENESAS", "CONFIG_USB_EHCI_HCD",
           "CONFIG_USB_EHCI_HCD_PLATFORM", "CONFIG_USB_OHCI_HCD",
           "CONFIG_USB_OHCI_HCD_PLATFORM", "CONFIG_USB_ISP1760")


def run(frag=None, defc=None, configs=None):
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        args = []
        for flag, text, src in (("--fragment", frag, FRAG),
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


class UsbHostExt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frag = FRAG.read_text()
        cls.defc = DEFC.read_text()
        cls.seed = SEED.read_text()

    def assertFails(self, r, needle):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(needle, r.stdout)

    def test_positive_e_wiring(self):
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("foreign-host off", r.stdout)
        # Checker orfao nao gateia nada: mini-build tem que chamar.
        self.assertEqual(
            MINI.read_text().count("check-rodin-usb-disabled.py"), 1)

    def test_pins_off_nos_tres_espelhos(self):
        for sym in FOREIGN:
            pin = f"# {sym} is not set"
            for name, text in (("frag", self.frag),
                               ("defc", self.defc),
                               ("seed", self.seed)):
                self.assertEqual(text.count(pin), 1, f"{name} {sym}")
                self.assertNotIn(f"{sym}=", text, f"{name} {sym}")

    def test_estrangeiro_ligado_defconfig_fails(self):
        for sym in FOREIGN:
            mut = self.defc.replace(f"# {sym} is not set",
                                    f"{sym}=y", 1)
            self.assertFails(run(defc=mut), sym)

    def test_estrangeiro_ligado_fragmento_fails(self):
        for sym in FOREIGN:
            mut = self.frag.replace(f"# {sym} is not set",
                                    f"{sym}=m", 1)
            self.assertFails(run(frag=mut), sym)

    def test_estrangeiro_ligado_outro_config_fails(self):
        for sym in FOREIGN:
            r = run(configs={"seed-off.config": f"{sym}=y\n"})
            self.assertFails(r, sym)

    def test_duplicado_last_wins_fails(self):
        mut = self.defc + "\nCONFIG_USB_EHCI_HCD=y\n"
        self.assertFails(run(defc=mut), "duplicate")

    def test_pin_falso_em_comentario_fails(self):
        mut = self.defc.replace(
            "# CONFIG_USB_OHCI_HCD is not set",
            "# CONFIG_USB_OHCI_HCD is not set (comentario)", 1)
        self.assertFails(run(defc=mut), "CONFIG_USB_OHCI_HCD")

    def test_ausente_fails(self):
        mut = self.frag.replace(
            "# CONFIG_USB_ISP1760 is not set\n", "", 1)
        self.assertFails(run(frag=mut), "CONFIG_USB_ISP1760")


if __name__ == "__main__":
    unittest.main()
