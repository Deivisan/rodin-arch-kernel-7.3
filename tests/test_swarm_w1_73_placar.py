import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-placar"
spec = importlib.util.spec_from_file_location(
    "check_placar_w1_73", LANE / "check_placar.py")
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


class Placar(unittest.TestCase):
    def test_manifest_passes(self):
        self.assertEqual(chk.check(load(LANE / "manifest.json")), [])

    def test_placar_pinado_28_42(self):
        m = load(LANE / "manifest.json")
        self.assertEqual(m["score"]["offline_percent"], 28.42)
        self.assertEqual(round(100 * 54 / 190, 2), 28.42)
        self.assertEqual(m["score"]["hw_percent"], 0)
        self.assertEqual(m["claimed_verdict"], "NAO-FLASHABLE")
        self.assertIs(m["flashable"], False)
        self.assertEqual(len(m["subsystems"]), 21)
        self.assertTrue(all(s["status"] == "not-reaudited"
                            for s in m["subsystems"]))

    def test_fixtures(self):
        passes = sorted((LANE / "fixtures").glob("pass-*.json"))
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(passes), 1)
        self.assertGreaterEqual(len(fails), 12)
        for p in passes:
            self.assertEqual(chk.check(load(p)), [], p.name)
        for p in fails:
            self.assertNotEqual(chk.check(load(p)), [], p.name)

    def test_cli_rc(self):
        ok = subprocess.run([sys.executable, str(LANE / "check_placar.py")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(
            [sys.executable, str(LANE / "check_placar.py"),
             str(LANE / "fixtures/fail-score-inflado.json"),
             str(LANE / "fixtures/inexistente.json")],
            capture_output=True, text=True)
        self.assertNotEqual(bad.returncode, 0)

    def test_doc(self):
        doc = (ROOT / "docs/swarm/w1-73-placar.md").read_text(
            encoding="utf-8")
        for needle in ("NAO-FLASHABLE", "28,42", "54/190", "HW 0"):
            self.assertIn(needle, doc)


if __name__ == "__main__":
    unittest.main()
