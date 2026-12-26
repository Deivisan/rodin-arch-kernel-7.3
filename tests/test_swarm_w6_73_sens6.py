import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w6-73-sens6"


def load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


model = load("sens6_model")
check = load("sens6_check")
CONTRACT = json.loads((LANE / "contract.json").read_text())
FIXTURES = json.loads((LANE / "fixtures" / "negative.json").read_text())


class Sens6Test(unittest.TestCase):
    def test_contract_valid(self):
        self.assertEqual(check.validate(CONTRACT), [])

    def test_matrix_counts(self):
        self.assertEqual(CONTRACT["summary"],
                         {"sensors": 6, "knobs": 8, "cells": 48,
                          "applicable": 31, "non_applicable": 17})

    def test_nao_flashable_hw0(self):
        self.assertIs(CONTRACT["flashable"], False)
        self.assertEqual(CONTRACT["hw_evidence"], 0)
        self.assertIs(type(CONTRACT["hw_evidence"]), int)
        self.assertIs(CONTRACT["authorizes"], False)

    def test_all_cells_unconfigured(self):
        for cell in CONTRACT["cells"]:
            for key in ("selected", "register_address", "register_value",
                        "configured", "delivered"):
                self.assertIsNone(cell[key], (cell["sensor"], cell["knob"], key))
            self.assertIs(cell["enabled"], False)
            self.assertIs(cell["proof"], False)
            self.assertIs(cell["authorizes"], False)

    def test_timestamp_non_applicable(self):
        ts = [c for c in CONTRACT["cells"] if c["sensor"] == "timestamp"]
        self.assertEqual(len(ts), 8)
        self.assertTrue(all(c["applicability"] == "non_applicable"
                            and c["candidates"] == [] for c in ts))

    def test_applicability_per_sensor(self):
        counts = {}
        for c in CONTRACT["cells"]:
            if c["applicability"] == "applicable":
                counts[c["sensor"]] = counts.get(c["sensor"], 0) + 1
        self.assertEqual(counts, {"accel": 8, "gyro": 7, "mag": 7,
                                  "als": 4, "proximity": 5})

    def test_chips_uncertain(self):
        self.assertEqual(CONTRACT["chips"]["accel"], "LSM6DSVQ")
        self.assertEqual(CONTRACT["chips"]["gyro"], "LSM6DSVQ")
        self.assertEqual(CONTRACT["chips"]["mag"], "QMC6308")
        self.assertEqual(CONTRACT["chips"]["als"], "TSL2522")
        self.assertIsNone(CONTRACT["chips"]["proximity"])
        self.assertIsNone(CONTRACT["sensorhub"]["owner"])
        self.assertIsNone(CONTRACT["sensorhub"]["loaded"])

    def test_same_chip_no_inheritance(self):
        # accel configured must not validate gyro cell via equality
        mutated = check.apply_patch(CONTRACT, {"cells.0.selected": "tier_high"})
        self.assertTrue(check.validate(mutated))

    def test_gates_pending(self):
        self.assertEqual(len(CONTRACT["gates"]), 10)
        self.assertTrue(all(g["status"] == "pending"
                            and g["evidence_ref"] is None
                            for g in CONTRACT["gates"]))

    def test_requirements_pending(self):
        self.assertEqual(len(CONTRACT["requirements"]), 5)
        self.assertTrue(all(r["status"] == "pending"
                            for r in CONTRACT["requirements"]))

    def test_actions_all_false(self):
        self.assertTrue(all(v is False for v in CONTRACT["actions"].values()))
        self.assertTrue(all(v is False for v in CONTRACT["enable"].values()))

    def test_negative_fixtures_rejected(self):
        self.assertGreaterEqual(len(FIXTURES), 12)
        self.assertEqual(check.check_fixtures(CONTRACT, FIXTURES), [])
        for fixture in FIXTURES:
            with self.subTest(fixture=fixture["id"]):
                mutated = check.apply_patch(CONTRACT, fixture["patch"])
                self.assertTrue(check.validate(mutated))

    def test_strict_types(self):
        self.assertFalse(check.strict_equal(True, 1))
        self.assertFalse(check.strict_equal("false", False))
        self.assertFalse(check.strict_equal(0, None))
        self.assertTrue(check.strict_equal({"a": [1, None]}, {"a": [1, None]}))

    def test_empty_and_wrong_type_rejected(self):
        for bad in ({}, [], None, "false", 0):
            self.assertTrue(check.validate(bad))

    def test_traps_present(self):
        traps = {c["knob"]: c["trap"] for c in CONTRACT["cells"]}
        self.assertEqual(len(traps), 8)
        self.assertIn("not_delivered", traps["odr"])
        self.assertIn("not_ap_wakeup", traps["wakeup_source"])

    def test_doc_declares_limits(self):
        doc = (ROOT / "docs" / "swarm" / "w6-73-sens6.md").read_text()
        for needle in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "LSM6DSVQ", "QMC6308", "TSL2522"):
            self.assertIn(needle, doc)


if __name__ == "__main__":
    unittest.main()
