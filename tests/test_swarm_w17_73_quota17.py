import pathlib
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w17-73-quota17"
FIXTURES = LANE_DIR / "fixtures"
sys.path.insert(0, str(LANE_DIR))

from quota17_model import canonical, validate, validate_text  # noqa: E402
from quota17_matrix import MATRIX  # noqa: E402


class TestQuota17(unittest.TestCase):
    def test_canonical_passes(self):
        self.assertEqual(validate(canonical()), [])

    def test_presence_null_required(self):
        for v in (0, 1, True, "present", [], {}):
            rec = canonical(); rec["quota"]["presence"] = v
            self.assertIn("presence-not-null", validate(rec), v)

    def test_no_limit_alleged(self):
        for v in (0, 1, 100, -1, 1.5, True, "unlimited", "none"):
            rec = canonical(); rec["quota"]["limit"] = v
            self.assertIn("limit-alleged", validate(rec), v)

    def test_claimed_must_be_false_bool(self):
        for v in (True, 0, 1, "false", None):
            rec = canonical(); rec["quota"]["claimed"] = v
            self.assertIn("claimed-not-false", validate(rec), v)

    def test_unit_and_source_null(self):
        rec = canonical(); rec["quota"]["unit"] = "requests"
        self.assertIn("unit-alleged", validate(rec))
        rec = canonical(); rec["quota"]["source"] = "datasheet"
        self.assertIn("source-alleged", validate(rec))

    def test_travas_flashable_hw_authorizes(self):
        rec = canonical(); rec["flashable"] = True
        self.assertIn("flashable-not-false", validate(rec))
        rec = canonical(); rec["authorizes"] = True
        self.assertIn("authorizes-not-false", validate(rec))
        for v in (1, True, False, "0", 0.0, None):
            rec = canonical(); rec["hw"] = v
            self.assertIn("hw-not-zero", validate(rec), v)

    def test_identity_fields(self):
        for key, bad in (("lane", "x"), ("kernel", "6.6"),
                         ("design", "limit-claimed")):
            rec = canonical(); rec[key] = bad
            self.assertTrue(validate(rec), key)

    def test_unknown_and_missing_keys_fail_closed(self):
        rec = canonical(); rec["extra"] = None
        self.assertIn("unknown-top-key", validate(rec))
        rec = canonical(); rec["quota"]["usage"] = None
        self.assertIn("unknown-quota-key", validate(rec))
        rec = canonical(); del rec["quota"]["presence"]
        self.assertIn("missing-quota-key", validate(rec))
        rec = canonical(); del rec["authorizes"]
        self.assertIn("missing-top-key", validate(rec))

    def test_non_object_records(self):
        for bad in (None, [], "quota", 0, True, {}):
            self.assertTrue(validate(bad), bad)
        rec = canonical(); rec["quota"] = None
        self.assertIn("quota-not-object", validate(rec))

    def test_matrix_all_rows(self):
        self.assertGreaterEqual(len(MATRIX), 40)
        passes = [r for r in MATRIX if r["expected_pass"]]
        self.assertEqual([r["id"] for r in passes], ["canonical"])
        for row in MATRIX:
            self.assertEqual(validate(row["record"]) == [],
                             row["expected_pass"], row["id"])

    def test_fixtures_on_disk(self):
        files = sorted(FIXTURES.glob("*.json"))
        self.assertGreaterEqual(len(files), 12)
        for path in files:
            errs = validate_text(path.read_text(encoding="utf-8"))
            if path.name.startswith("pass-"):
                self.assertEqual(errs, [], path.name)
            else:
                self.assertTrue(path.name.startswith("fail-"), path.name)
                self.assertNotEqual(errs, [], path.name)

    def test_strict_json_duplicate_and_nan(self):
        self.assertTrue(validate_text('{"a":1,"a":1}'))
        self.assertTrue(validate_text('{"limit": NaN}'))
        self.assertTrue(validate_text("not json"))

    def test_full_claim_fails(self):
        rec = canonical()
        rec["quota"].update(presence=1, limit=100, claimed=True,
                            unit="requests", source="datasheet")
        errs = validate(rec)
        for code in ("presence-not-null", "limit-alleged", "claimed-not-false",
                     "unit-alleged", "source-alleged"):
            self.assertIn(code, errs)

    def test_cli_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "quota17_check.py"),
             str(FIXTURES / "pass-canonical.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "quota17_check.py"),
             str(FIXTURES / "fail-limit-numeric.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)


if __name__ == "__main__":
    unittest.main()
