#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for scripts/check-mt6899-dtsi-includes.py (fail-closed).

NAO-FLASHABLE: source-text audit only, no DTB is built or flashed.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-mt6899-dtsi-includes.py"
DTSDIR = ROOT / "arch/arm64/boot/dts/mediatek"


def run_checker(dtsdir):
    return subprocess.run(
        [sys.executable, str(CHECKER), str(dtsdir)],
        capture_output=True, text=True, timeout=30)


class DtsiIncludesTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="dtsi-includes-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for src in list(DTSDIR.glob("*.dts")) + list(DTSDIR.glob("*.dtsi")):
            shutil.copy(src, self.tmp / src.name)

    def test_real_tree_passes(self):
        r = run_checker(DTSDIR)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("0 orphans", r.stdout)

    def test_copy_passes(self):
        r = run_checker(self.tmp)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_orphan_fragment_fails(self):
        (self.tmp / "mt6899-orphan.dtsi").write_text(
            'orphan: orphan@0 { status = "disabled"; };\n')
        r = run_checker(self.tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("orphan fragment", r.stderr)

    def test_duplicate_include_fails(self):
        rodin = self.tmp / "mt6899-rodin.dts"
        rodin.write_text(rodin.read_text()
                         + '\n#include "mt6899-usb.dtsi"\n')
        r = run_checker(self.tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("duplicate include", r.stderr)

    def test_missing_include_fails(self):
        rodin = self.tmp / "mt6899-rodin.dts"
        rodin.write_text(rodin.read_text()
                         + '\n#include "mt6899-nope.dtsi"\n')
        r = run_checker(self.tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("does not resolve", r.stderr)

    def test_duplicate_label_fails(self):
        # Re-adding the removed apu-iommu copy must be caught.
        usb = self.tmp / "mt6899-usb.dtsi"
        usb.write_text(usb.read_text()
                       + '\napu_iommu0: iommu@19010000 {\n'
                         '\tstatus = "disabled";\n};\n')
        r = run_checker(self.tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("duplicate label apu_iommu0", r.stderr)

    def test_extra_okay_fails(self):
        usb = self.tmp / "mt6899-usb.dtsi"
        usb.write_text(usb.read_text()
                       + '\nextra: extra@0 { status = "okay"; };\n')
        r = run_checker(self.tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('status="okay"', r.stderr)

    def test_missing_dir_fails_closed(self):
        r = run_checker(self.tmp / "no-such-dir")
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
