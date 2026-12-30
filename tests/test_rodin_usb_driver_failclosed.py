#!/usr/bin/env python3
"""Regressao lane05 noite-1050: checker USB driver fail-closed.

NAO-FLASHABLE, HW=0, sem flip. Quatro mutantes passavam no
checker por substring e ligavam o esqueleto MTU3/xhci/xsphy:
header decide `return (0);` (contagem -ENODEV mantida), probe
`return 0 ;`, Kconfig `default y` antes do `default n` e
Makefile `obj-y +=` (built-in furando o pin not-set, sem .ko).
Limpo tem de PASS e cada mutante tem de FAIL.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-usb-driver.py"
FILES = [
    "drivers/usb/host/rodin-mt6899-usb.c",
    "drivers/usb/host/Kconfig",
    "drivers/usb/host/Makefile",
    "include/rodin/failclosed_probe.h",
    "arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi",
    "arch/arm64/configs/rodin-73-usb.config",
]


class UsbDriverFailclosed(unittest.TestCase):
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

    def test_mutante_header_return_paren(self):
        r = self.run_checker((
            "include/rodin/failclosed_probe.h",
            "\t(void)has_phy;\n\treturn -ENODEV;",
            "\t(void)has_phy;\n\tif (0)\n\t\treturn -ENODEV;\n"
            "\treturn (0);"))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutante_probe_return_zero_espaco(self):
        r = self.run_checker((
            "drivers/usb/host/rodin-mt6899-usb.c",
            "\treturn ret;",
            "\t(void)ret;\n\treturn 0 ;"))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutante_kconfig_default_y_antes(self):
        r = self.run_checker((
            "drivers/usb/host/Kconfig",
            "\tdefault n",
            "\tdefault y\n\tdefault n"))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutante_makefile_obj_y(self):
        line = "obj-$(CONFIG_RODIN_MT6899_USB) += rodin-mt6899-usb.o"
        r = self.run_checker((
            "drivers/usb/host/Makefile",
            line,
            line + "\nobj-y += rodin-mt6899-usb.o"))
        self.assertNotEqual(r.returncode, 0, r.stdout)


    def test_mutante_foreign_forjado(self):
        r = self.run_checker((
            "drivers/usb/host/rodin-mt6899-usb.c",
            "foreign = !shape_ok;",
            "foreign = false;"))
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mutante_sem_allowlist_props(self):
        r = self.run_checker((
            "drivers/usb/host/rodin-mt6899-usb.c",
            "for_each_property_of_node(np, prop)",
            "for_each_child_of_node(np, prop)"))
        self.assertNotEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
