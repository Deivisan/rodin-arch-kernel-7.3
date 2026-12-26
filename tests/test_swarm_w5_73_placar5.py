import copy, json, pathlib, subprocess, sys, unittest
from fractions import Fraction
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w5-73-placar5"
sys.path.insert(0, str(LANE))
from placar5_core import (CELL_PP, PCT_EXACT, check_manifest, fmt_ptbr,
                          reachable_percent_2dp, round_half_up)
BASE = json.loads((LANE / "manifest.json").read_text())

class Placar5(unittest.TestCase):
    def test_manifest_pass(self): self.assertEqual(check_manifest(BASE), [])
    def test_exact_fraction(self):
        self.assertEqual(PCT_EXACT, Fraction(540, 19))
        self.assertEqual(fmt_ptbr(PCT_EXACT, 2), "28,42%")
    def test_cell_step(self):
        self.assertEqual(CELL_PP, Fraction(10, 19))
        self.assertEqual(float(round_half_up(CELL_PP, 2)), 0.53)
    def test_prev_next(self):
        self.assertEqual(float(round_half_up(Fraction(5300, 190), 2)), 27.89)
        self.assertEqual(float(round_half_up(Fraction(5500, 190), 2)), 28.95)
    def test_half_up_not_bankers(self):
        self.assertEqual(round_half_up(Fraction(5, 2), 0), Fraction(3))
        self.assertEqual(round_half_up(Fraction(28425, 1000), 2), Fraction(2843, 100))
    def test_reachable_grid(self):
        r = reachable_percent_2dp()
        self.assertIn(Fraction(2842, 100), r)
        self.assertNotIn(Fraction(2843, 100), r)   # nenhum n/190 arredonda p/ 28,43
        self.assertNotIn(Fraction(75), r)          # 75,00 exato inalcancavel
        self.assertIn(Fraction(30), r)
    def test_complement(self):
        self.assertEqual(BASE["score"]["complement_cells"], 136)
        self.assertEqual(BASE["score"]["complement_percent_2dp"], 71.58)
    def test_hw_zero(self):
        self.assertEqual(BASE["score"]["hw_cells"], 0)
        m = copy.deepcopy(BASE); m["score"]["hw_cells"] = 1
        self.assertTrue(check_manifest(m))
    def test_inflate_rejected(self):
        for v in (28.43, 28.5, 29):
            m = copy.deepcopy(BASE); m["score"]["percent_2dp"] = v
            self.assertTrue(check_manifest(m), v)
    def test_types_strict(self):
        for bad in ("28.42", True, None):
            m = copy.deepcopy(BASE); m["score"]["percent_2dp"] = bad
            self.assertTrue(check_manifest(m), bad)
        m = copy.deepcopy(BASE); m["authorizes"] = "false"
        self.assertTrue(check_manifest(m))
    def test_pp_vs_relative(self):
        m = copy.deepcopy(BASE); m["claims"][5]["text"] = "+0,53%"
        self.assertTrue(check_manifest(m))
        m = copy.deepcopy(BASE); m["claims"][6]["value"] = 0.53
        self.assertTrue(check_manifest(m))
    def test_milestones(self):
        by = {x["target_percent"]: x for x in BASE["milestones"]}
        self.assertEqual((by[30]["extra_cells"], by[50]["extra_cells"]), (3, 41))
        self.assertEqual(by[75]["cells_needed_total"], 143)
        self.assertFalse(by[75]["reachable_exact"])
    def test_fixtures(self):
        fx = sorted((LANE / "fixtures").glob("*.json"))
        fails = [f for f in fx if f.name.startswith("fail-")]
        self.assertGreaterEqual(len(fails), 12)
        for f in fx:
            e = check_manifest(json.loads(f.read_text()))
            self.assertEqual(bool(e), f.name.startswith("fail-"), f.name)
    def test_cli_rc0(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "check_placar5.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("28,42%", r.stdout)
    def test_no_authorizes(self):
        self.assertIs(BASE["authorizes"], False)
        self.assertEqual(BASE["verdict"], "NAO-FLASHABLE")

if __name__ == "__main__":
    unittest.main()
