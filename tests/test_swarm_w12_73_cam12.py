import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w12-73-cam12"
CHECK = LANE / "cam12_check.py"
CONTRACT = LANE / "cam12_chipid.json"
sys.path.insert(0, str(LANE))
from cam12_check import EXPECTED, check  # noqa: E402


def run(path):
    return subprocess.run([sys.executable, "-B", str(CHECK), str(path)],
                          capture_output=True, text=True)


class Cam12(unittest.TestCase):
    def test_contract_rc0(self):
        r = run(CONTRACT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("CHIPID_NULL_PIPELINE_NUNCA_ALEGADO", r.stdout)

    def test_contract_matches_expected(self):
        data = json.loads(CONTRACT.read_text())
        self.assertIsNone(check(data))

    def test_all_chip_id_null(self):
        for s in EXPECTED["sensors"].values():
            for k in ("chip_id_reg_addr", "chip_id_value_expected",
                      "chip_id_value_observed", "chip_id_width_bits",
                      "chip_id_mask", "revision_reg_addr",
                      "revision_value_observed", "probe_result"):
                self.assertIsNone(s[k], k)
            self.assertFalse(s["pipeline_claimed"])
            self.assertFalse(s["probe_performed"])

    def test_global_flags(self):
        self.assertFalse(EXPECTED["flashable"])
        self.assertEqual(EXPECTED["hw_evidence"], 0)
        self.assertFalse(EXPECTED["authorizes"])
        self.assertFalse(EXPECTED["pipeline_claimed"])
        self.assertFalse(EXPECTED["pipeline_ready"])
        self.assertFalse(EXPECTED["chip_id_verified"])

    def test_blockers_open(self):
        self.assertEqual(set(EXPECTED["blockers"].values()), {"open"})

    def test_fixtures_all_reject(self):
        fixtures = sorted((LANE / "fixtures").glob("cam12_neg_*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for f in fixtures:
            with self.subTest(fixture=f.name):
                self.assertEqual(run(f).returncode, 2)

    def _reject(self, mutate):
        d = copy.deepcopy(EXPECTED)
        mutate(d)
        self.assertIsNotNone(check(d))

    def test_neg_flashable(self):
        self._reject(lambda d: d.update(flashable=True))

    def test_neg_pipeline_claimed(self):
        self._reject(lambda d: d.update(pipeline_claimed=True))

    def test_neg_chip_id_invented(self):
        self._reject(lambda d: d["sensors"]["wide_imx882"].update(
            chip_id_value_expected="0x0882"))

    def test_neg_wide_parent(self):
        self._reject(lambda d: d["sensors"]["wide_imx882"].update(
            i2c_parent="i2c@11f00000"))

    def test_neg_bool_string(self):
        self._reject(lambda d: d.update(authorizes="false"))

    def test_neg_bool_int(self):
        self._reject(lambda d: d.update(pipeline_ready=0))

    def test_neg_empty(self):
        self.assertIsNotNone(check({}))
        self.assertIsNotNone(check(None))

    def test_neg_extra_key(self):
        self._reject(lambda d: d.update(extra=True))

    def test_neg_missing_key(self):
        self._reject(lambda d: d.pop("blockers"))

    def test_neg_b5_closed(self):
        self._reject(lambda d: d["blockers"].update(B5="closed"))

    def test_neg_probe_now(self):
        self._reject(lambda d: d["rules"].update(probe_now=True))

    def test_neg_bad_json_file_rc2(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
            f.write("{nao-json")
            f.flush()
            self.assertEqual(run(Path(f.name)).returncode, 2)

    def test_doc_nao_flashable(self):
        doc = (ROOT / "docs/swarm/w12-73-cam12.md").read_text()
        self.assertIn("NAO-FLASHABLE, HW=0", doc)
        self.assertIn("pipeline nunca alegado", doc)


if __name__ == "__main__":
    unittest.main()
