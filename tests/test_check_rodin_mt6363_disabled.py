#!/usr/bin/env python3
"""MT6363 fragment checker: positive + fail-closed negatives.

RODIN_TREE env (default: sibling orch4-power2 worktree if present)
enables the tree checks; fragment checks always run.
"""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve()
ROOT = HERE.parent.parent
FRAG = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi"
CHECKER = ROOT / "scripts/check-rodin-mt6363-disabled.py"
TREE = os.environ.get("RODIN_TREE", "")


def run(frag_text=None, tree=TREE):
    with tempfile.TemporaryDirectory() as td:
        frag = FRAG
        if frag_text is not None:
            frag = pathlib.Path(td) / "mt6899-mt6363.dtsi"
            frag.write_text(frag_text)
        cmd = [sys.executable, str(CHECKER), str(frag)]
        if tree:
            cmd.append(tree)
        return subprocess.run(cmd, capture_output=True, text=True,
                              timeout=30)


class Mt6363Disabled(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = FRAG.read_text()

    def test_positive(self):
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("rails=36/36", r.stdout)

    def test_status_okay_fails(self):
        r = run(self.text.replace('status = "disabled";',
                                  'status = "okay";', 1))
        self.assertEqual(r.returncode, 1)
        self.assertIn("checker exige disabled", r.stdout)

    def test_status_missing_fails(self):
        r = run(self.text.replace('\t\tstatus = "disabled";\n', "", 1))
        self.assertEqual(r.returncode, 1)

    def test_always_on_fails(self):
        r = run(self.text.replace(
            'regulator-name = "mt6363_vemc";',
            'regulator-name = "mt6363_vemc";\n\t\t\t\tregulator-always-on;'))
        self.assertEqual(r.returncode, 1)
        self.assertIn("regulator-always-on", r.stdout)

    def test_wrong_reg_fails(self):
        r = run(self.text.replace("reg = <0x4 0>;", "reg = <0x5 0>;"))
        self.assertEqual(r.returncode, 1)

    def test_missing_consumer_rail_fails(self):
        r = run(self.text.replace("mt6363_vufs18:", "mt6363_vufs18x:"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("mt6363_vufs18", r.stdout)

    def test_rail_voltage_drift_fails(self):
        r = run(self.text.replace(
            'regulator-name = "mt6363_vemc";\n\t\t\t\t'
            "regulator-min-microvolt = <1200000>;",
            'regulator-name = "mt6363_vemc";\n\t\t\t\t'
            "regulator-min-microvolt = <1000000>;"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("mt6363_vemc", r.stdout)

    def test_dangling_supply_fails(self):
        r = run(self.text + "\n&spmi { x { vcc-supply = "
                            "<&mt6363_nope>; }; };\n")
        self.assertEqual(r.returncode, 1)
        self.assertIn("dangling", r.stdout)

    def test_wired_supply_fails(self):
        # Even a defined label must not be wired in this lane.
        r = run(self.text + "\n&spmi { x { vcc-supply = "
                            "<&mt6363_vemc>; }; };\n")
        self.assertEqual(r.returncode, 1)

    def test_regulators_status_missing_fails(self):
        # regulators@30 status (3 tabs): deleting it must fail too,
        # not only the pmic one (test_status_missing_fails).
        r = run(self.text.replace('\t\t\tstatus = "disabled";\n',
                                  "", 1))
        self.assertEqual(r.returncode, 1)
        self.assertIn("checker exige disabled", r.stdout)

    def test_rail_vin_supply_other_pmic_fails(self):
        # vin-supply to a non-mt6363 label slipped past the old
        # <&mt6363_*>-only supply scan.
        r = run(self.text.replace(
            'regulator-name = "mt6363_vbuck2";',
            'regulator-name = "mt6363_vbuck2";\n\t\t\t\t'
            "vin-supply = <&mt6368_vbuck1>;"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("non-vendor properties", r.stdout)

    def test_rail_extra_limit_property_fails(self):
        r = run(self.text.replace(
            'regulator-name = "mt6363_vbuck2";',
            'regulator-name = "mt6363_vbuck2";\n\t\t\t\t'
            "regulator-max-microamp = <2000000>;"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("non-vendor properties", r.stdout)

    def test_isink_load_invented_limit_fails(self):
        r = run(self.text.replace(
            'regulator-name = "mt6363_isink_load";',
            'regulator-name = "mt6363_isink_load";\n\t\t\t\t'
            "regulator-min-microvolt = <0>;"))
        self.assertEqual(r.returncode, 1)

    def test_comment_mentions_ignored(self):
        r = run(self.text + "\n/* regulator-always-on "
                            'status = "okay"; vcc-supply = '
                            "<&mt6363_nope>; */\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
