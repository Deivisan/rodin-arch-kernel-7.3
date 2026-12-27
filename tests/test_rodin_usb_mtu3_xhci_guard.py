#!/usr/bin/env python3
"""Lane 24: mutantes do guard MTU3/xhci role/VBUS/PHY.

Limpo PASS; mutante (a) gate removido, (a2) gate phy=true,
(b) DTS status okay e (c) MMIO antes do return tem de FAIL.
NAO-FLASHABLE, HW=0, sem flip no repo (mutacao so em temp).
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-usb-mtu3-xhci-guard.py"
FILES = [
    "drivers/usb/host/rodin-mt6899-usb.c",
    "drivers/usb/host/Kconfig",
    "drivers/usb/host/Makefile",
    "include/rodin/usb_role_gate.h",
    "arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi",
    "arch/arm64/configs/rodin-73-usb.config",
]
GATE = ("ret = rodin_usb_role_decide(enabled, false, false, "
        "false,\n\t\t\t\t    false, false);")


class Mtu3XhciGuard(unittest.TestCase):
    def run_checker(self, mutate=None):
        with tempfile.TemporaryDirectory() as td:
            tree = Path(td)
            for rel in FILES:
                dst = tree / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / rel, dst)
            if mutate:
                rel, old, new = mutate
                p = tree / rel
                text = p.read_text()
                self.assertIn(old, text)
                p.write_text(text.replace(old, new, 1))
            return subprocess.run(
                [sys.executable, str(CHECKER), "--repo", str(tree)],
                capture_output=True, text=True)

    def test_limpo_pass(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_mutante_a_gate_removido(self):
        r = self.run_checker((
            "drivers/usb/host/rodin-mt6899-usb.c", GATE,
            "ret = ret;"))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutante_a2_phy_assumida(self):
        r = self.run_checker((
            "drivers/usb/host/rodin-mt6899-usb.c",
            "rodin_usb_role_decide(enabled, false, false, false,",
            "rodin_usb_role_decide(enabled, false, true, false,"))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutante_b_dts_okay(self):
        r = self.run_checker((
            "arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi",
            'status = "disabled";', 'status = "okay";'))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutante_c_mmio_antes_return(self):
        r = self.run_checker((
            "drivers/usb/host/rodin-mt6899-usb.c",
            "\treturn ret;",
            "\twritel(1, NULL);\n\treturn ret;"))
        self.assertNotEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
