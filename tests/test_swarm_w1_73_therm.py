"""w1-73-therm: LVTS disabled/null, gate fail-closed de coleta RO."""
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-therm"
spec = importlib.util.spec_from_file_location("w1_73_therm_checker",
                                              LANE / "checker.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
FIXTURES = sorted((LANE / "fixtures").glob("*.json"))


class TestFixtures(unittest.TestCase):
    def test_at_least_twelve_fixtures(self):
        self.assertGreaterEqual(len(FIXTURES), 12)

    def test_each_fixture_matches_expectation(self):
        for path in FIXTURES:
            with self.subTest(fixture=path.name):
                data = json.loads(path.read_text(encoding="utf-8"))
                r = checker.check(data["bundle"])
                self.assertEqual(r["structural_ok"],
                                 data["expect"]["structural_ok"])
                for code in data["expect"]["blockers_contains"]:
                    self.assertIn(code, r["blockers"])
                for code in data["expect"]["flip_blockers_contains"]:
                    self.assertIn(code, r["flip_blockers"])
                self.assertIs(r["authorizes_flip"], False)
                self.assertIs(data["expect"]["authorizes_flip"], False)

    def test_empty_bundle_multi_error(self):
        r = checker.check({})
        self.assertFalse(r["structural_ok"])
        self.assertGreaterEqual(len(r["blockers"]), 5)

    def test_garbage_bundle(self):
        for bad in (None, [], "x", 42, True):
            with self.subTest(bad=bad):
                r = checker.check(bad)
                self.assertFalse(r["structural_ok"])
                self.assertIs(r["authorizes_flip"], False)

    def test_bool_int_and_string_false_fail_closed(self):
        atual = json.loads((LANE / "atual-lvts-disabled.json")
                           .read_text(encoding="utf-8"))
        for key, val in (("flashable", 0), ("flashable", "false"),
                         ("authorizes_flip", 0), ("synthetic", 0)):
            with self.subTest(key=key, val=val):
                b = dict(atual, **{key: val})
                self.assertFalse(checker.check(b)["structural_ok"])


class TestAtualDocCli(unittest.TestCase):
    def test_atual_disabled_null_no_flip(self):
        atual = json.loads((LANE / "atual-lvts-disabled.json")
                           .read_text(encoding="utf-8"))
        self.assertEqual(atual["lvts"]["status"], "disabled")
        self.assertIsNone(atual["lvts"]["channel"])
        r = checker.check(atual)
        self.assertTrue(r["structural_ok"])
        self.assertIn("lvts_disabled", r["flip_blockers"])
        self.assertIs(r["authorizes_flip"], False)

    def test_doc_invariants(self):
        doc = (ROOT / "docs/swarm/w1-73-therm.md").read_text(
            encoding="utf-8")
        for needle in ("NAO-FLASHABLE", "HW0", "authorizes_flip=false",
                       "disabled", "channel=null", "gate × evidência",
                       "21 fixtures"):
            self.assertIn(needle, doc)

    def test_cli_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "checker.py"),
             str(LANE / "fixtures/02-desenho-sintetico-completo.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertFalse(json.loads(ok.stdout)["authorizes_flip"])
        bad = subprocess.run(
            [sys.executable, str(LANE / "checker.py"),
             str(LANE / "fixtures/08-write-trip-proibido.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stderr)
        missing = subprocess.run(
            [sys.executable, str(LANE / "checker.py"),
             str(LANE / "nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2, missing.stderr)


if __name__ == "__main__":
    unittest.main()
