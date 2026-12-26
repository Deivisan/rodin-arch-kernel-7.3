"""w11-73-input11: evdev caps design + storm quarantine (NAO-FLASHABLE)."""
import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w11-73-input11"
sys.path.insert(0, str(LANE))
from input11_check import apply_patch, strict_equal, validate  # noqa: E402
from input11_model import build_contract, fresh_contract  # noqa: E402

CONTRACT = json.loads((LANE / "contract.json").read_text())
FIXTURES = json.loads((LANE / "fixtures" / "negative.json").read_text())
DOC = (ROOT / "docs" / "swarm" / "w11-73-input11.md").read_text()


class TestInput11(unittest.TestCase):
    def test_contract_on_disk_equals_model(self):
        self.assertTrue(strict_equal(CONTRACT, build_contract()))
        self.assertEqual(validate(CONTRACT), [])

    def test_nao_flashable_hw0_authorizes_false(self):
        self.assertIs(CONTRACT["flashable"], False)
        self.assertEqual(CONTRACT["hw_evidence"], 0)
        self.assertIs(type(CONTRACT["hw_evidence"]), int)
        self.assertIs(CONTRACT["authorizes"], False)

    def test_matrix_shape(self):
        self.assertEqual(CONTRACT["summary"],
                         {"surfaces": 2, "facets": 10, "cells": 20,
                          "applicable": 14, "non_applicable": 6})

    def test_caps_all_null_no_node(self):
        self.assertIsNone(CONTRACT["node"])
        self.assertIsNone(CONTRACT["advertised"])
        for cell in CONTRACT["cells"]:
            for k in ("selected", "advertised", "node", "ev_bits",
                      "key_bits", "abs_bits", "prop_bits", "slot_count",
                      "tracking_id_max", "abs_min", "abs_max",
                      "resolution", "fuzz", "flat", "pressure_max",
                      "repeat_delay", "repeat_period", "clock_id",
                      "registered", "chip"):
                self.assertIsNone(cell[k], (cell["surface"], cell["facet"], k))
            self.assertIs(cell["proof"], False)
            self.assertIs(cell["authorizes"], False)

    def test_identity_all_null(self):
        for k, v in CONTRACT["identity"].items():
            if k in ("proof", "authorizes"):
                self.assertIs(v, False)
            else:
                self.assertIsNone(v, k)

    def test_no_surface_merging(self):
        by = {(c["surface"], c["facet"]): c for c in CONTRACT["cells"]}
        self.assertEqual(by[("touch_mt_candidate", "key_codes")]
                         ["applicability"], "non_applicable")
        self.assertEqual(by[("touch_mt_candidate", "repeat_ff_msc")]
                         ["applicability"], "non_applicable")
        for facet in ("abs_mt_axes", "btn_touch", "input_props",
                      "absinfo_ranges"):
            self.assertEqual(by[("keys_ref66", facet)]["applicability"],
                             "non_applicable", facet)
            self.assertEqual(by[("keys_ref66", facet)]["candidates"], [])

    def test_buttons_114_115_116_ref66_only(self):
        b = CONTRACT["buttons_ref66"]
        self.assertEqual(b["scope"], "reference_6.6_only")
        self.assertIs(b["asserted_73"], False)
        self.assertEqual([(c["code"], c["name"]) for c in b["codes"]],
                         [(114, "KEY_VOLUMEDOWN"), (115, "KEY_VOLUMEUP"),
                          (116, "KEY_POWER")])
        for k in ("gpio", "pmic_owner", "debounce_ms", "active_low",
                  "wakeup_source", "node", "advertised"):
            self.assertIsNone(b[k], k)

    def test_storm_symptom_is_not_threshold(self):
        s = CONTRACT["storm_quarantine"]["symptom_ref66"]
        self.assertEqual(s["irq_per_sec_approx"], 135)
        self.assertIs(s["is_threshold"], False)
        self.assertIs(s["is_expected"], False)
        self.assertIs(s["separates_hypotheses"], False)

    def test_storm_thresholds_all_null(self):
        q = CONTRACT["storm_quarantine"]
        for k in ("rate_threshold", "window_ms", "consecutive_windows",
                  "cooldown_ms", "recovery_rate", "max_quarantine_ms",
                  "entry_criterion", "exit_criterion"):
            self.assertIsNone(q[k], k)
        self.assertIs(q["auto_exit"], False)
        self.assertIs(q["auto_recovery"], False)
        for t in q["transitions"]:
            self.assertIsNone(t["guard"])
            self.assertIsNone(t["window_ms"])
            self.assertIsNone(t["rate_threshold"])
            self.assertIs(t["authorizes"], False)

    def test_storm_actions_all_locked_false(self):
        for k, v in CONTRACT["storm_quarantine"]["actions"].items():
            self.assertIs(v, False, k)
        for k, v in CONTRACT["actions"].items():
            self.assertIs(v, False, k)
        for k, v in CONTRACT["enable"].items():
            self.assertIs(v, False, k)

    def test_storm_states_and_transitions(self):
        q = CONTRACT["storm_quarantine"]
        self.assertEqual(q["states"],
                         ["normal_design", "suspect_design",
                          "quarantined_design", "recovery_design"])
        pairs = {(t["from"], t["to"]) for t in q["transitions"]}
        self.assertIn(("quarantined_design", "recovery_design"), pairs)
        self.assertNotIn(("quarantined_design", "normal_design"), pairs)

    def test_gates_and_requirements_pending(self):
        self.assertEqual(len(CONTRACT["gates"]), 12)
        self.assertEqual(len(CONTRACT["requirements"]), 6)
        for item in CONTRACT["gates"] + CONTRACT["requirements"]:
            self.assertEqual(item["status"], "pending")
            self.assertIsNone(item["evidence_ref"])
            self.assertIs(item["authorizes"], False)

    def test_negative_fixtures_at_least_12_all_rejected(self):
        self.assertGreaterEqual(len(FIXTURES), 12)
        for fixture in FIXTURES:
            with self.subTest(fixture=fixture["id"]):
                mutated = apply_patch(fresh_contract(), fixture["patch"])
                self.assertNotEqual(validate(mutated), [])

    def test_strict_types_bool_int_string(self):
        for patch in ({"hw_evidence": False}, {"authorizes": "false"},
                      {"flashable": 0}, {"node": 0},
                      {"storm_quarantine.rate_threshold": 0}):
            with self.subTest(patch=patch):
                self.assertNotEqual(
                    validate(apply_patch(fresh_contract(), patch)), [])

    def test_extra_and_missing_keys_rejected(self):
        c = fresh_contract()
        c["surprise"] = False
        self.assertNotEqual(validate(c), [])
        c = fresh_contract()
        del c["storm_quarantine"]
        self.assertNotEqual(validate(c), [])
        self.assertNotEqual(validate({}), [])
        self.assertNotEqual(validate(None), [])

    def test_fresh_contract_is_independent_copy(self):
        c = fresh_contract()
        c["cells"][0]["selected"] = "x"
        self.assertIsNone(build_contract()["cells"][0]["selected"])
        self.assertEqual(validate(copy.deepcopy(CONTRACT)), [])

    def test_doc_states_traps(self):
        for needle in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "114", "115", "116", "referência 6.6",
                       "135", "nunca limiar", "quarentena"):
            self.assertIn(needle, DOC)


if __name__ == "__main__":
    unittest.main()
