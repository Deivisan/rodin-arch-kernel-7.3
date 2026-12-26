#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for check-rodin-mt6368-irq.py (fail-closed, NAO-FLASHABLE).

Adapted at integration: lane 11 landed the complete SPMI 3-cell
migration on main (033dbd7), so positives lock mt6368 <5 0 4> +
mt6363 <4 0 4> under the &spmi 3-cell parent, all disabled.
Negatives mutate a throwaway copy of the mediatek DTS dir: the
vendor 1-cell form returning, either half of the migration
reverted alone, okay/always-on/consumer flips must be rejected.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKER = HERE.parent / "scripts" / "check-rodin-mt6368-irq.py"
MEDIATEK = (HERE.parent / "arch" / "arm64" / "boot" / "dts"
            / "mediatek")


def run(dtsdir=None):
    cmd = [sys.executable, "-B", str(CHECKER)] + \
        ([str(dtsdir)] if dtsdir else [])
    return subprocess.run(cmd, capture_output=True, text=True,
                          timeout=60)


class Mt6368IrqTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lane13-mt6368-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.dir = self.tmp / "mediatek"
        self.dir.mkdir()
        for f in MEDIATEK.iterdir():
            if f.suffix in (".dts", ".dtsi"):
                shutil.copy2(f, self.dir / f.name)

    def mutate(self, name, old, new):
        p = self.dir / name
        text = p.read_text()
        self.assertIn(old, text, f"{old!r} not in {name}")
        p.write_text(text.replace(old, new, 1))

    def assertRejected(self, needle):
        r = run(self.dir)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn(needle, r.stdout)

    def test_real_tree_passes(self):
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS mt6368-irq:", r.stdout)

    def test_copy_passes(self):
        self.assertEqual(run(self.dir).returncode, 0)

    def test_vendor_1cell_fails(self):
        self.mutate("mt6899.dtsi", "interrupts = <5 0 4>;",
                    "interrupts = <5>;")
        self.assertRejected("1-cell interrupts = <5>")

    def test_spmi_parent_removed_alone_fails(self):
        # <5 0 4> without &spmi controller misreads as GIC.
        self.mutate("mt6899.dtsi",
                    "interrupt-controller;\n\t\t\t"
                    "#interrupt-cells = <3>;",
                    "#interrupt-cells = <3>;")
        self.assertRejected("spmi must be interrupt-controller")

    def test_spmi_cells_change_fails(self):
        self.mutate("mt6899.dtsi",
                    "interrupt-controller;\n\t\t\t"
                    "#interrupt-cells = <3>;",
                    "interrupt-controller;\n\t\t\t"
                    "#interrupt-cells = <1>;")
        self.assertRejected("#interrupt-cells = <3>")

    def test_mt6368_specifier_removed_fails(self):
        self.mutate("mt6899.dtsi",
                    "interrupt-parent = <&spmi>;\n\t\t\t\t"
                    "interrupts = <5 0 4>;", "")
        self.assertRejected("mt6368 header missing")

    def test_sibling_1cell_fails(self):
        self.mutate("mt6899-mt6363.dtsi", "interrupts = <4 0 4>;",
                    "interrupts = <4>;")
        self.assertRejected("1-cell interrupts = <4>")

    def test_mt6368_okay_fails(self):
        self.mutate("mt6899-rodin.dts",
                    '&mt6368 {\n\tstatus = "disabled";',
                    '&mt6368 {\n\tstatus = "okay";')
        self.assertRejected("board &mt6368 override")

    def test_always_on_fails(self):
        self.mutate("mt6899.dtsi",
                    'regulator-name = "mt6368_vusb";',
                    'regulator-name = "mt6368_vusb";\n'
                    "\t\t\t\t\tregulator-always-on;")
        self.assertRejected("regulator-always-on")

    def test_irq_consumer_fails(self):
        self.mutate("mt6899-rodin.dts", "&mt6368 {",
                    "&mt6368 {\n\tinterrupt-parent = <&mt6368>;")
        self.assertRejected("no consumer may route")


if __name__ == "__main__":
    unittest.main()
