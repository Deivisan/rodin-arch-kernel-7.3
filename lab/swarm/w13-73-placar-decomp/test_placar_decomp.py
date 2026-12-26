import json, subprocess, sys, unittest
from pathlib import Path
HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from check_placar_decomp import check, pct_x100

class TestDecomp(unittest.TestCase):
    def test_manifest_honesto(self):
        m = json.loads((HERE/"manifest.json").read_text())
        self.assertEqual(check(m), [])
        self.assertEqual(m["decomposed_cells"], [])      # 0 decompostas hoje
        self.assertEqual(m["unattributed_legacy"], 54)   # legado sem dono
        self.assertEqual(m["new_credit"], 0)
        self.assertEqual(m["hw_numerator"], 0)
    def test_pct_exato(self):
        self.assertEqual(pct_x100(54,190), 2842)
        self.assertEqual(pct_x100(55,190), 2895)
        self.assertEqual(pct_x100(0,190), 0)
    def test_fixtures(self):
        for p in sorted((HERE/"fixtures").glob("*.json")):
            errs = check(json.loads(p.read_text()))
            if p.name.startswith("pass-"): self.assertEqual(errs, [], p.name)
            else: self.assertTrue(errs, p.name)
    def test_cli_rc(self):
        r = subprocess.run([sys.executable,"-B",str(HERE/"check_placar_decomp.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("decompostas=0", r.stdout)
        bad = HERE/"fixtures"/"fail-infla-55.json"
        r = subprocess.run([sys.executable,"-B",str(HERE/"check_placar_decomp.py"),str(bad)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 3)

if __name__ == "__main__":
    unittest.main()
