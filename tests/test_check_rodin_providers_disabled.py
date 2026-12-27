#!/usr/bin/env python3
"""Transversal providers-disabled checker (lane F8): base passes,
every flip mutation fails.  NAO-FLASHABLE, HW=0.

Mutations run on a temp copy of the real mt6899 DTS set: explicit
flip to "okay", flip by omission (status deleted), board &label
override flip, regulator ancestor flip, duplicate status
(last-wins), /delete-property/ hiding, shape-fixture include,
new implicit provider, allowlist abuse, and surface deletion.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DTS = ROOT / "arch/arm64/boot/dts/mediatek"
CHECKER = ROOT / "scripts/check-rodin-providers-disabled.py"


def run(mutate=None):
    with tempfile.TemporaryDirectory() as td:
        dst = pathlib.Path(td) / "mediatek"
        shutil.copytree(DTS, dst)
        if mutate:
            mutate(dst)
        return subprocess.run(
            [sys.executable, str(CHECKER), "--dts-dir", str(dst)],
            capture_output=True, text=True)


def edit(dst, name, old, new, count=1):
    path = dst / name
    text = path.read_text()
    assert old in text, f"{name}: anchor missing: {old!r}"
    path.write_text(text.replace(old, new, count))


class ProvidersDisabled(unittest.TestCase):
    def assertFails(self, mutate, needle):
        proc = run(mutate)
        self.assertNotEqual(proc.returncode, 0, proc.stdout)
        self.assertIn(needle, proc.stderr)

    def test_base_real_tree_passes(self):
        proc = run()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("providers-disabled OK", proc.stdout)

    def test_flip_clock_provider_to_okay(self):
        # topckgen: first disabled in mt6899-clocks.dtsi
        self.assertFails(
            lambda d: edit(d, "mt6899-clocks.dtsi",
                           'status = "disabled";',
                           'status = "okay";'),
            "status flip")

    def test_flip_by_omission_status_deleted(self):
        self.assertFails(
            lambda d: edit(d, "mt6899-clocks.dtsi",
                           '\t\t\tstatus = "disabled";\n', ""),
            "not disabled")

    def test_board_label_override_flip(self):
        self.assertFails(
            lambda d: edit(d, "mt6899-rodin.dts", "&uart1 {",
                           '&topckgen_clk {\n\tstatus = "okay";\n};\n\n'
                           "&uart1 {"),
            "status flip")

    def test_regulator_ancestor_flip(self):
        # mt6363 main-pmic disabled covers its regulator children;
        # flipping the ancestor must expose them all.
        self.assertFails(
            lambda d: edit(d, "mt6899-mt6363.dtsi",
                           'status = "disabled";',
                           'status = "okay";'),
            "status flip")

    def test_duplicate_status_last_wins(self):
        self.assertFails(
            lambda d: edit(d, "mt6899-clocks.dtsi",
                           'status = "disabled";',
                           'status = "disabled";\n'
                           '\t\t\tstatus = "disabled";'),
            "duplicate status")

    def test_delete_property_hiding(self):
        self.assertFails(
            lambda d: edit(d, "mt6899-rodin.dts", "&uart1 {",
                           "&topckgen_clk {\n"
                           "\t/delete-property/ status;\n};\n\n"
                           "&uart1 {"),
            "status hiding")

    def test_shape_fixture_include(self):
        self.assertFails(
            lambda d: edit(d, "mt6899-rodin.dts",
                           '#include "mt6899.dtsi"',
                           '#include "mt6899.dtsi"\n#include '
                           '"mt6899-rodin-display-ports-shape.dts"'),
            "shape fixture")

    def test_new_implicit_provider(self):
        self.assertFails(
            lambda d: edit(d, "mt6899-rodin.dts", "&uart0 {",
                           "fake_clk: clock-controller@dead0000 {\n"
                           '\tcompatible = "mediatek,fake";\n'
                           "\t#clock-cells = <1>;\n};\n\n&uart0 {"),
            "not disabled")

    def test_allowlist_abuse_explicit_status(self):
        self.assertFails(
            lambda d: edit(d, "mt6899.dtsi", "clk26m: clk26m {",
                           'clk26m: clk26m {\n\t\tstatus = "okay";'),
            "status flip")

    def test_second_okay_anywhere(self):
        self.assertFails(
            lambda d: edit(d, "mt6899-rodin.dts",
                           '&uart1 {\n\tstatus = "disabled";',
                           '&uart1 {\n\tstatus = "okay";'),
            "status flip")

    # lane07 caca2: bypasses que o gate antigo nao via
    def test_spaced_include_shape(self):
        self.assertFails(
            lambda d: edit(d, "mt6899-rodin.dts",
                           '#include "mt6899.dtsi"',
                           '#include "mt6899.dtsi"\n# include '
                           '"mt6899-rodin-display-ports-shape.dts"'),
            "shape fixture")

    def test_slash_include_bypass(self):
        self.assertFails(
            lambda d: edit(d, "mt6899-rodin.dts", "&uart0 {",
                           '/include/ "mt6899-rodin-panel-o10-'
                           'shape.dts"\n&uart0 {'),
            "/include/ bypass")

    def test_implicit_compatible_non_provider(self):
        self.assertFails(
            lambda d: edit(d, "mt6899-rodin.dts", "&uart0 {",
                           "fake: fake@dead0000 {\n"
                           '\tcompatible = "mediatek,fake";\n'
                           "\treg = <0 0xdead0000 0 0x100>;\n"
                           "};\n\n&uart0 {"),
            "implicit okay")

    def test_simple_bus_smuggling(self):
        self.assertFails(
            lambda d: edit(d, "mt6899-rodin.dts", "&uart0 {",
                           "fake: fake@dead0000 {\n"
                           '\tcompatible = "simple-bus", '
                           '"mediatek,fake";\n'
                           "\treg = <0 0xdead0000 0 0x100>;\n"
                           "};\n\n&uart0 {"),
            "implicit okay")

    def test_armed_prop_on_disabled(self):
        self.assertFails(
            lambda d: edit(d, "mt6899-rodin.dts", "&uart1 {",
                           "&uart1 {\n\twakeup-source;"),
            "armed prop")

    def test_overlay_other_name(self):
        def mutate(d):
            (d / "rodin-overlay.dtso").write_text(
                "/dts-v1/;\n/plugin/;\n&uart1 {\n"
                '\tstatus = "okay";\n};\n')
        self.assertFails(mutate, "status flip")

    def test_surface_deletion_not_green(self):
        def mutate(d):
            (d / "mt6899-clocks.dtsi").unlink()
            (d / "mt6899-mt6363.dtsi").unlink()
        self.assertFails(mutate, "providers")


if __name__ == "__main__":
    unittest.main()
