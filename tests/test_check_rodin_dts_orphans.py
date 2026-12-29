#!/usr/bin/env python3
"""DTS orphan/include/label checker: positive + fail-closed negatives.

NAO-FLASHABLE, HW=0: include-graph hygiene only, no hardware claim.
"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve()
ROOT = HERE.parent.parent
DTSDIR = ROOT / "arch/arm64/boot/dts/mediatek"
CHECKER = ROOT / "scripts/check-rodin-dts-orphans.py"

ROOT_DTS = '/dts-v1/;\n#include "a.dtsi"\n/ { };\n'
A_DTSI = '/ {\n\tsoc {\n\t\tuart0: serial@11001000 { status = "disabled"; };\n\t};\n};\n'


def run(dtsdir):
    return subprocess.run(
        [sys.executable, str(CHECKER), str(dtsdir)],
        capture_output=True, text=True, timeout=30)


class RodinDtsOrphans(unittest.TestCase):
    def make_tree(self, files):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        d = pathlib.Path(td.name)
        for name, text in files.items():
            (d / name).write_text(text)
        return d

    def test_real_tree_passes(self):
        r = run(DTSDIR)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("orphans=0", r.stdout)
        self.assertIn("dup_includes=0", r.stdout)
        self.assertIn("dup_labels=0", r.stdout)

    def test_minimal_passes(self):
        d = self.make_tree({"mt6899-rodin.dts": ROOT_DTS, "a.dtsi": A_DTSI})
        r = run(d)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_orphan_fails_and_names_label_clash(self):
        # The apu-iommu-power shape: orphan redefining a live label.
        d = self.make_tree({
            "mt6899-rodin.dts": ROOT_DTS, "a.dtsi": A_DTSI,
            "orphan.dtsi": "uart0: serial@11001000 { };\n"})
        r = run(d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("orphan fragment not included: orphan.dtsi", r.stdout)
        self.assertIn("uart0", r.stdout)

    def test_duplicate_include_fails(self):
        d = self.make_tree({
            "mt6899-rodin.dts": ROOT_DTS + '#include "a.dtsi"\n',
            "a.dtsi": A_DTSI})
        r = run(d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("duplicate include: a.dtsi included 2x", r.stdout)

    def test_duplicate_label_fails(self):
        d = self.make_tree({
            "mt6899-rodin.dts": '/dts-v1/;\n#include "a.dtsi"\n'
                                '#include "b.dtsi"\n/ { };\n',
            "a.dtsi": A_DTSI,
            "b.dtsi": "uart0: serial@11002000 { };\n"})
        r = run(d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("duplicate label: uart0", r.stdout)

    def test_missing_include_fails(self):
        d = self.make_tree({
            "mt6899-rodin.dts": '/dts-v1/;\n#include "nope.dtsi"\n/ { };\n'})
        r = run(d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("missing include: nope.dtsi", r.stdout)

    def test_if0_include_does_not_count(self):
        # cpp drops the #if 0 region before dtc: parking the only
        # include there leaves orphan.dtsi unreachable, not included.
        d = self.make_tree({
            "mt6899-rodin.dts": ROOT_DTS + '#if 0\n'
                                '#include "orphan.dtsi"\n#endif\n',
            "a.dtsi": A_DTSI,
            "orphan.dtsi": "uart0: serial@11001000 { };\n"})
        r = run(d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("orphan fragment not included: orphan.dtsi", r.stdout)
        self.assertIn("orphans=1", r.stdout)

    def test_if0_nested_conditional_does_not_revive(self):
        d = self.make_tree({
            "mt6899-rodin.dts": ROOT_DTS + '#if 0\n#ifdef FOO\n'
                                '#include "orphan.dtsi"\n#endif\n#endif\n',
            "a.dtsi": A_DTSI,
            "orphan.dtsi": "/ { };\n"})
        r = run(d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("orphan fragment not included: orphan.dtsi", r.stdout)

    def test_if0_else_include_counts(self):
        # The #else branch of #if 0 is the live one: its include
        # counts and the dead branch's missing file is not chased.
        d = self.make_tree({
            "mt6899-rodin.dts": '/dts-v1/;\n#if 0\n'
                                '#include "nope.dtsi"\n#else\n'
                                '#include "a.dtsi"\n#endif\n/ { };\n',
            "a.dtsi": A_DTSI})
        r = run(d)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_commented_include_does_not_count(self):
        d = self.make_tree({
            "mt6899-rodin.dts": ROOT_DTS + '/* #include "a.dtsi" */\n'
                                '// #include "a.dtsi"\n',
            "a.dtsi": A_DTSI})
        r = run(d)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
