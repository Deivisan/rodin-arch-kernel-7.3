#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Negative tests for check-rodin-mt6363-rail-consumers.py.

NAO-FLASHABLE, HW=0.  The checker had no dedicated test file; these
mutants all passed it before the hardening that mirrors
check-rodin-mt6368-rail-consumers.py (every DTS file scanned, every
&mt6363 status checked, /delete-property/ status rejected).
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve().parent.parent
CHECK = HERE / "scripts/check-rodin-mt6363-rail-consumers.py"
MEDIATEK = "arch/arm64/boot/dts/mediatek"
DOC = "docs/power/mt6363-rail-consumers.md"


class Mt6363RailConsumers(unittest.TestCase):
    def run_checker(self, mutate=None):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            (root / MEDIATEK).mkdir(parents=True)
            (root / "docs/power").mkdir(parents=True)
            for f in (HERE / MEDIATEK).iterdir():
                if f.suffix in (".dts", ".dtsi", ".dtso"):
                    shutil.copy(f, root / MEDIATEK / f.name)
            shutil.copy(HERE / DOC, root / DOC)
            if mutate:
                mutate(root)
            r = subprocess.run(
                [sys.executable, str(CHECK), str(root)],
                capture_output=True, text=True, timeout=60)
            return r.returncode, r.stdout + r.stderr

    def append(self, rel, text):
        def mutate(root):
            p = root / rel
            p.write_text((p.read_text() if p.exists() else "") + text)
        return mutate

    def test_real_tree_passes(self):
        rc, out = self.run_checker()
        self.assertEqual(rc, 0, out)

    def test_later_mt6363_okay_override_rejected(self):
        rc, out = self.run_checker(self.append(
            f"{MEDIATEK}/mt6899-rodin.dts",
            '\n&mt6363 { status = "okay"; };\n'))
        self.assertEqual(rc, 1, out)

    def test_okay_in_new_overlay_file_rejected(self):
        rc, out = self.run_checker(self.append(
            f"{MEDIATEK}/rodin-overlay.dtso",
            '/dts-v1/; /plugin/;\n&mt6363 { status = "okay"; };\n'
            '&mt6363_vemc { regulator-always-on; };\n'
            '/ { x { vcc-supply = <&mt6363_vemc>; }; };\n'))
        self.assertEqual(rc, 1, out)

    def test_delete_property_status_rejected(self):
        rc, out = self.run_checker(self.append(
            f"{MEDIATEK}/mt6899.dtsi",
            '\n&mt6363 { /delete-property/ status; };\n'))
        self.assertEqual(rc, 1, out)

    def test_supply_with_extra_cell_rejected(self):
        rc, out = self.run_checker(self.append(
            f"{MEDIATEK}/mt6899-rodin.dts",
            '\n/ { x { vcc-supply = <&mt6363_vemc 0>; }; };\n'))
        self.assertEqual(rc, 1, out)

    def test_duplicate_rail_definition_rejected(self):
        rc, out = self.run_checker(self.append(
            f"{MEDIATEK}/mt6899-rodin.dts",
            '\n/ { mt6363_vemc: vemc2 { regulator-name = "x"; }; };\n'))
        self.assertEqual(rc, 1, out)

    def test_always_on_rejected(self):
        rc, out = self.run_checker(self.append(
            f"{MEDIATEK}/mt6899-rodin.dts",
            '\n&mt6363_vemc { regulator-always-on; };\n'))
        self.assertEqual(rc, 1, out)

    def test_wired_supply_rejected(self):
        rc, out = self.run_checker(self.append(
            f"{MEDIATEK}/mt6899-rodin.dts",
            '\n/ { x { vcc-supply = <&mt6363_vemc>; }; };\n'))
        self.assertEqual(rc, 1, out)

    def edit_frag(self, old, new):
        def mutate(root):
            p = root / MEDIATEK / "mt6899-mt6363.dtsi"
            text = p.read_text()
            self.assertIn(old, text)
            p.write_text(text.replace(old, new, 1))
        return mutate

    def test_inverted_min_max_rejected(self):
        # vemc 1200000..3500000 -> min above max passed before rule 7.
        rc, out = self.run_checker(self.edit_frag(
            "regulator-min-microvolt = <1200000>;",
            "regulator-min-microvolt = <3500001>;"))
        self.assertEqual(rc, 1, out)

    def test_override_min_above_max_rejected(self):
        rc, out = self.run_checker(self.append(
            f"{MEDIATEK}/mt6899-rodin.dts",
            "\n&mt6363_vio18 { regulator-min-microvolt = <3300000>; };\n"))
        self.assertEqual(rc, 1, out)

    def test_swapped_regulator_name_rejected(self):
        rc, out = self.run_checker(self.edit_frag(
            'regulator-name = "mt6363_vemc";',
            'regulator-name = "mt6363_vio18";'))
        self.assertEqual(rc, 1, out)

    def test_delete_property_max_rejected(self):
        rc, out = self.run_checker(self.append(
            f"{MEDIATEK}/mt6899-rodin.dts",
            "\n&mt6363_vemc { /delete-property/ "
            "regulator-max-microvolt; };\n"))
        self.assertEqual(rc, 1, out)

    def test_comment_okay_always_on_ignored(self):
        rc, out = self.run_checker(self.append(
            f"{MEDIATEK}/mt6899-rodin.dts",
            '\n/* &mt6363 { status = "okay"; }; '
            'regulator-always-on; */\n'))
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main()
