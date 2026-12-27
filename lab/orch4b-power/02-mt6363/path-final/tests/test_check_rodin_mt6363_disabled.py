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

    def test_comment_mentions_ignored(self):
        r = run(self.text + "\n/* regulator-always-on "
                            'status = "okay"; vcc-supply = '
                            "<&mt6363_nope>; */\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


    # --- mutantes orch4b-checkers (fail-open cacados) ---

    def test_override_okay_sem_espacos_fails(self):
        r = run(self.text + '\n&mt6363{status="okay";};\n')
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_delete_property_status_fails(self):
        r = run(self.text +
                "\n&mt6363 { /delete-property/ status; };\n")
        self.assertEqual(r.returncode, 1, r.stdout)

    def test_supply_sem_espacos_e_multi_phandle_fails(self):
        for bad in ("\nfoo { vcc-supply=<&mt6363_vbuck1>; };\n",
                    "\nfoo { vcc-supply = <&other>, "
                    "<&mt6363_vbuck1>; };\n"):
            r = run(self.text + bad)
            self.assertEqual(r.returncode, 1, r.stdout)

if __name__ == "__main__":
    unittest.main()
