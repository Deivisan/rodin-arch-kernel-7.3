#!/usr/bin/env python3
"""Flip tests for scripts/check-rodin-tripleclaim-10005000.py.

NAO-FLASHABLE, HW=0: mutations hit a throwaway copy only.  Any flip of
gpio/pio/consys (defining file, rodin override, late appended override,
or deleted status) must be rejected; so must reg drift hiding the
overlap, a fourth claimant, or an ioremap path in a skeleton driver.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-tripleclaim-10005000.py"
DTS = "arch/arm64/boot/dts/mediatek"
FILES = [
    f"{DTS}/mt6899-gpio-eint.dtsi",
    f"{DTS}/mt6899.dtsi",
    f"{DTS}/mt6899-connsys.dtsi",
    f"{DTS}/mt6899-rodin.dts",
    "drivers/pinctrl/mediatek/pinctrl-mt6899.c",
    "drivers/pinctrl/mediatek/pinctrl-mt6899.h",
    "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c",
]
GPIO, SOC, CONNSYS, RODIN, PIN_C, PIN_H, CON_C = FILES


class TripleClaimChecker(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="tripleclaim-"))
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_checker(self, root=None):
        return subprocess.run(
            [sys.executable, str(CHECKER), str(root or self.tmp)],
            capture_output=True, text=True, timeout=30)

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        text = p.read_text()
        self.assertIn(old, text, f"{rel}: mutation anchor missing")
        p.write_text(text.replace(old, new, 1))

    def append(self, rel, text):
        p = self.tmp / rel
        p.write_text(p.read_text() + text)

    def assert_rejected(self, needle):
        r = self.run_checker()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(needle, r.stdout)

    def test_real_tree_passes(self):
        r = self.run_checker(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS triple-claim", r.stdout)

    def test_pristine_copy_passes(self):
        self.assertEqual(self.run_checker().returncode, 0)

    # -- flips in the defining file -----------------------------------
    def test_flip_gpio_dtsi_rejected(self):
        self.mutate(GPIO, 'reg = <0 0x10005000 0 0x1000>;\n\t\tstatus = "disabled";',
                    'reg = <0 0x10005000 0 0x1000>;\n\t\tstatus = "okay";')
        self.assert_rejected("gpio: status='okay'")

    def test_flip_pio_dtsi_rejected(self):
        self.mutate(SOC, '#interrupt-cells = <2>;\n\t\t\tstatus = "disabled";',
                    '#interrupt-cells = <2>;\n\t\t\tstatus = "okay";')
        self.assert_rejected("pio: status='okay'")

    def test_flip_consys_dtsi_rejected(self):
        self.mutate(CONNSYS, '#size-cells = <2>;\n\tstatus = "disabled";',
                    '#size-cells = <2>;\n\tstatus = "okay";')
        self.assert_rejected("consys: status='okay'")

    def test_deleted_gpio_status_rejected(self):
        # absent status means okay in DT: deletion is a flip
        self.mutate(GPIO, 'reg = <0 0x10005000 0 0x1000>;\n\t\tstatus = "disabled";',
                    'reg = <0 0x10005000 0 0x1000>;')
        self.assert_rejected("gpio: status=None")

    # -- flips via rodin overrides -------------------------------------
    def test_flip_rodin_overrides_rejected(self):
        orig = (self.tmp / RODIN).read_text()
        for label in ("gpio", "pio", "consys"):
            with self.subTest(label=label):
                (self.tmp / RODIN).write_text(orig)
                self.mutate(RODIN, f'&{label} {{\n\tstatus = "disabled";',
                            f'&{label} {{\n\tstatus = "okay";')
                self.assert_rejected(f"&{label} override")

    def test_late_appended_pio_flip_rejected(self):
        # a second, later override wins in DT: must not slip past the
        # first (disabled) one
        self.append(RODIN, '\n&pio {\n\tstatus = "okay";\n};\n')
        self.assert_rejected("&pio override")

    def test_removed_rodin_gpio_override_rejected(self):
        self.mutate(RODIN, '&gpio {\n\tstatus = "disabled";\n};\n', '')
        self.assert_rejected("no &gpio re-disable")

    # -- hiding the overlap / fourth claimant --------------------------
    def test_consys_reg_shrink_rejected(self):
        self.mutate(CONNSYS, "<0 0x10005000 0 0xa7c>", "<0 0x10005000 0 0x4>")
        self.assert_rejected("consys regs drift")

    def test_fourth_claimant_rejected(self):
        self.append(RODIN, '\n/ {\n\tsoc {\n\t\tsneaky: sneaky@10005000 {\n'
                           '\t\t\tcompatible = "mediatek,sneaky";\n'
                           '\t\t\treg = <0 0x10005000 0 0x100>;\n'
                           '\t\t\tstatus = "disabled";\n\t\t};\n\t};\n};\n')
        self.assert_rejected("4 overlapping reg tuples")

    # -- driver mapping path -------------------------------------------
    def test_pinctrl_ioremap_rejected(self):
        self.append(PIN_C, "\nstatic void *x(void *p) { return ioremap(0x10005000, 0x1000); }\n")
        self.assert_rejected("ioremap( present")

    def test_connsys_ioremap_rejected(self):
        self.append(CON_C, "\nstatic void *x(void *p) { return ioremap(0x10005000, 0xa7c); }\n")
        self.assert_rejected("ioremap( present")

    # -- comments are not flips -----------------------------------------
    def test_comment_mentioning_flip_passes(self):
        self.append(RODIN, '\n/* &pio { status = "okay"; }; never do this */\n')
        self.assertEqual(self.run_checker().returncode, 0)


if __name__ == "__main__":
    unittest.main()
