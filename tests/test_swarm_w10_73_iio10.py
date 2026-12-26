import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w10-73-iio10"
sys.path.insert(0, str(LANE))
from iio10_model import FACETS, SENSORS, build_contract  # noqa: E402
from iio10_check import apply_patch, check_fixtures, validate  # noqa: E402

CONTRACT = json.loads((LANE / "contract.json").read_text())
FIXTURES = json.loads((LANE / "fixtures/negative.json").read_text())


class TestIio10(unittest.TestCase):
    def test_contract_valid_and_matches_model(self):
        self.assertEqual(validate(CONTRACT), [])
        self.assertEqual(CONTRACT, build_contract())

    def test_nao_flashable_hw0(self):
        self.assertIs(CONTRACT["flashable"], False)
        self.assertEqual(CONTRACT["hw_evidence"], 0)
        self.assertIs(CONTRACT["authorizes"], False)
        self.assertEqual(CONTRACT["status"], "disabled")

    def test_matrix_shape(self):
        self.assertEqual(CONTRACT["summary"], {
            "sensors": 6, "facets": 10, "cells": 60,
            "applicable": 50, "non_applicable": 10})
        self.assertEqual(len(SENSORS), 6)
        self.assertEqual(len(FACETS), 10)

    def test_scale_null_everywhere(self):
        self.assertIsNone(CONTRACT["scale"])
        self.assertIsNone(CONTRACT["unit"])
        for c in CONTRACT["cells"]:
            self.assertIsNone(c["scale"], c)
            self.assertIsNone(c["offset"], c)
            self.assertIsNone(c["unit"], c)

    def test_scp_absent_locked(self):
        scp = CONTRACT["scp"]
        self.assertIs(scp["assumed_present"], False)
        self.assertIs(scp["registered"], False)
        self.assertIs(scp["fallback_allowed"], False)
        for k in ("provider", "trigger_provider", "iio_device"):
            self.assertIsNone(scp[k])

    def test_all_nulls_and_disabled(self):
        for c in CONTRACT["cells"]:
            for k in ("selected", "buffer_length", "watermark",
                      "current_trigger", "scan_index", "storagebits",
                      "registered"):
                self.assertIsNone(c[k], (k, c))
            self.assertIs(c["enabled"], False)
            self.assertIs(c["proof"], False)
            self.assertIs(c["authorizes"], False)

    def test_timestamp_non_applicable(self):
        ts = [c for c in CONTRACT["cells"] if c["sensor"] == "timestamp"]
        self.assertEqual(len(ts), 10)
        for c in ts:
            self.assertEqual(c["applicability"], "non_applicable")
            self.assertEqual(c["candidates"], [])
            self.assertIsNone(c["proof_required"])

    def test_real_sensors_all_facets_open(self):
        for s, _, _, _ in SENSORS:
            if s == "timestamp":
                continue
            cells = [c for c in CONTRACT["cells"] if c["sensor"] == s]
            self.assertEqual(len(cells), 10)
            self.assertTrue(all(c["applicability"] == "applicable"
                                for c in cells))
            self.assertTrue(all(c["candidates"] for c in cells))

    def test_buffer_and_trigger_facets_present(self):
        facets = {f for f, _, _, _ in FACETS}
        self.assertTrue({"buffer_impl", "buffer_length_watermark",
                         "trigger_provider", "trigger_assignment",
                         "trigger_state_ops", "scan_elements",
                         "timestamp_in_scan", "scale_offset_abi"} <= facets)

    def test_no_scp_trigger_candidate(self):
        for c in CONTRACT["cells"]:
            for cand in c["candidates"]:
                self.assertNotIn("scp", cand)

    def test_proximity_chip_unknown(self):
        self.assertIsNone(CONTRACT["chips"]["proximity"])

    def test_gates_requirements_pending(self):
        self.assertGreaterEqual(len(CONTRACT["gates"]), 12)
        for g in CONTRACT["gates"] + CONTRACT["requirements"]:
            self.assertEqual(g["status"], "pending")
            self.assertIsNone(g["evidence_ref"])
            self.assertIs(g["authorizes"], False)

    def test_negative_fixtures_all_rejected(self):
        self.assertGreaterEqual(len(FIXTURES), 12)
        self.assertEqual(check_fixtures(CONTRACT, FIXTURES), [])
        for fx in FIXTURES:
            with self.subTest(fixture=fx["id"]):
                self.assertTrue(validate(apply_patch(CONTRACT, fx["patch"])))

    def test_strict_types(self):
        for patch in ({"hw_evidence": True}, {"hw_evidence": "0"},
                      {"scale": 0}, {"cells.0.authorizes": "false"},
                      {"cells.8.offset": 0}, {"extra": 1}):
            mutated = apply_patch(copy.deepcopy(CONTRACT), patch)
            self.assertTrue(validate(mutated), patch)

    def test_empty_and_wrong_type_rejected(self):
        self.assertTrue(validate({}))
        self.assertTrue(validate([]))
        self.assertTrue(validate(None))

    def test_doc_exists_and_states_locks(self):
        doc = (ROOT / "docs/swarm/w10-73-iio10.md").read_text()
        for needle in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "scale=null", "SCP ausente"):
            self.assertIn(needle, doc)


if __name__ == "__main__":
    unittest.main()
