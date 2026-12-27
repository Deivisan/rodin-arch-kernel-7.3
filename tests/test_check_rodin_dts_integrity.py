#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutation tests for scripts/check-rodin-dts-integrity.py.

Each test copies the mediatek DTS dir to a temp dir, applies one
mutation, and requires the checker to FAIL (or PASS unmutated).
NAO-FLASHABLE: text only, no dtc/hardware.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-dts-integrity.py"
DTS_DIR = ROOT / "arch/arm64/boot/dts/mediatek"


def run(dts_dir):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--dts-dir", str(dts_dir)],
        capture_output=True, text=True, timeout=60)


class DtsIntegrity(unittest.TestCase):
    def setUp(self):
        if not (DTS_DIR / "mt6899-rodin.dts").is_file():
            self.skipTest(f"base DTS not present at {DTS_DIR}")
        self.tmp = Path(tempfile.mkdtemp(prefix="rodin-dts-integrity-"))
        self.dts = self.tmp / "mediatek"
        shutil.copytree(DTS_DIR, self.dts)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def mutate(self, fname, old, new, count=1):
        p = self.dts / fname
        text = p.read_text()
        self.assertIn(old, text, f"mutation anchor missing in {fname}")
        p.write_text(text.replace(old, new, count))

    def assertFails(self, needle):
        r = run(self.dts)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(needle, r.stdout)

    def test_base_passes_one_okay_uart0(self):
        r = run(self.dts)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("okay=['uart0']", r.stdout)
        self.assertIn("orphans=0", r.stdout)

    def test_second_okay_fails(self):
        self.mutate("mt6899-rodin.dts",
                    '&uart1 {\n\tstatus = "disabled";',
                    '&uart1 {\n\tstatus = "okay";')
        self.assertFails('status="okay"')

    def test_uart0_disabled_fails(self):
        self.mutate("mt6899-rodin.dts",
                    '&uart0 {\n\tstatus = "okay";',
                    '&uart0 {\n\tstatus = "disabled";')
        self.assertFails("okay")

    def test_orphan_dtsi_fails(self):
        (self.dts / "mt6899-orphan-lane05.dtsi").write_text(
            "/* not included anywhere */\n")
        self.assertFails("orphan")

    def test_duplicate_label_fails(self):
        self.mutate("mt6899-rodin.dts", "&uart1 {",
                    "/ {\n\tsoc {\n\t\tuart0: serial@dead0000 {\n"
                    "\t\t\tstatus = \"disabled\";\n\t\t};\n\t};\n};\n"
                    "&uart1 {")
        self.assertFails("duplicate labels")

    def test_undefined_phandle_fails(self):
        self.mutate("mt6899-rodin.dts", "&uart1 {",
                    "&uart1 {\n\tlane05-probe = <&no_such_label_lane05>;")
        self.assertFails("undefined phandle")

    def test_gpio143_second_pinmux_claim_fails(self):
        self.mutate("mt6899-pinmux.dtsi", "i2c5_pins: i2c5-pins {",
                    "pcie0_pins: pcie0-pins {\n"
                    "\t\tpinmux = <PINMUX_GPIO143__FUNC_GPIO143>;\n"
                    "\t};\n\n\ti2c5_pins: i2c5-pins {")
        self.assertFails("GPIO143")

    def test_gpio144_consumer_fails(self):
        self.mutate("mt6899-rodin.dts", "&uart1 {",
                    "&uart1 {\n\treset-gpios = <&pio 144 0>;")
        self.assertFails("GPIO143/144")

    def test_pinctrl0_consumer_fails(self):
        self.mutate("mt6899-rodin.dts", "&uart1 {",
                    "&uart1 {\n\tpinctrl-0 = <&i2c3_pins>;")
        self.assertFails("pinctrl-0")

    def test_window_10005000_gpio_okay_fails(self):
        self.mutate("mt6899-rodin.dts",
                    '&gpio {\n\tstatus = "disabled";',
                    '&gpio {\n\tstatus = "okay";')
        self.assertFails("0x10005000")

    def test_window_10005000_new_claimant_fails(self):
        self.mutate("mt6899-rodin.dts", "&uart1 {",
                    "/ {\n\tsoc {\n\t\tlane05: syscon@10005400 {\n"
                    "\t\t\tcompatible = \"syscon\";\n"
                    "\t\t\treg = <0 0x10005400 0 0x100>;\n"
                    "\t\t\tstatus = \"disabled\";\n\t\t};\n\t};\n};\n"
                    "&uart1 {")
        self.assertFails("0x10005000 window claimants")

    def test_implicit_okay_compatible_fails(self):
        # Drop BOTH dsi0 status assignments: the definition in
        # /soc and the redundant &dsi0 mirror at the end of the
        # board file (noite-0712 lane10).  Dropping only the
        # definition leaves the mirror disabling it, so the
        # effective tree is still disabled and the checker is
        # right to pass -- that incomplete mutant is what made
        # this test fail on 772fddd (testes-b 52100747484).
        # With both gone there is no disabled ancestor, so DT
        # semantics would enable dsi0: implicit okay must fail.
        self.mutate("mt6899-rodin.dts",
                    '\t\t\t#size-cells = <0>;\n\t\t\tstatus = "disabled";',
                    "\t\t\t#size-cells = <0>;")
        self.mutate("mt6899-rodin.dts",
                    '&dsi0 {\n\tstatus = "disabled";\n};',
                    "&dsi0 {\n};")
        self.assertFails("implicit okay")

    def test_implicit_okay_new_compatible_node_fails(self):
        # A brand-new compatible node with no status at all (and
        # no mirror/ancestor to mask it) is implicit okay in DT
        # semantics: the checker must fail it, allowlist aside.
        self.mutate("mt6899-rodin.dts", "&uart1 {",
                    "/ {\n\tsoc {\n\t\tlaneprobe: probe@dead1000 {\n"
                    "\t\t\tcompatible = \"rodin,lane-probe\";\n"
                    "\t\t\treg = <0 0xdead1000 0 0x100>;\n"
                    "\t\t};\n\t};\n};\n"
                    "&uart1 {")
        self.assertFails("implicit okay")

    def _move_camera_outside(self):
        victim = self.dts / "mt6899-camera.dtsi"
        outside = self.tmp / "outside-camera.dtsi"
        outside.write_bytes(victim.read_bytes())
        victim.unlink()
        return victim, outside

    def test_symlink_include_outside_dts_dir_fails(self):
        # Fragment replaced by a symlink to a copy outside the
        # tree: content is identical, but the file in the tree is
        # gone -- is_file() following the link must not mask it.
        victim, outside = self._move_camera_outside()
        victim.symlink_to(outside.resolve())
        self.assertFails("include fora do dts-dir")

    def test_dotdot_include_outside_dts_dir_fails(self):
        self._move_camera_outside()
        self.mutate("mt6899-rodin.dts",
                    '#include "mt6899-camera.dtsi"',
                    '#include "../outside-camera.dtsi"')
        self.assertFails("include fora do dts-dir")


if __name__ == "__main__":
    unittest.main(verbosity=2)
