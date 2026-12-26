import copy
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LAB = ROOT / "lab" / "swarm" / "w7-73-regulator7"
sys.path.insert(0, str(LAB))
import regulator7_checker as rc  # noqa: E402

FIX = LAB / "fixtures"


def load(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))


class Regulator7Test(unittest.TestCase):
    def test_pass_fixtures(self):
        passes = sorted(FIX.glob("pass_*.json"))
        self.assertGreaterEqual(len(passes), 3)
        for p in passes:
            self.assertEqual(rc.check(load(p.name)), [], p.name)

    def test_negative_fixtures_count_and_fail(self):
        fails = sorted(FIX.glob("fail_*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for p in fails:
            self.assertTrue(rc.check(load(p.name)), p.name)

    def test_mt6319_range_is_not_opp_value(self):
        for name in ("fail_mt6319_concrete_uv.json",
                     "fail_mt6319_opp_map.json",
                     "fail_mt6319_source_claimed.json"):
            self.assertTrue(rc.check(load(name)), name)
        base = load("pass_base.json")
        mt = [r for r in base["rails"] if r["chip"] == "mt6319"][0]
        self.assertIsNone(mt["normal_uv"])
        self.assertEqual(mt["voltage_source"], "range_only_unproven")

    def test_claims_locked(self):
        for name, code in (("fail_authorizes_true.json", "CLAIM_AUTHORIZES"),
                           ("fail_hw_nonzero.json", "CLAIM_HW"),
                           ("fail_energizes_true.json", "CLAIM_ENERGIZES")):
            self.assertIn(code, rc.check(load(name)))

    def test_wakeup_and_parent_rules(self):
        self.assertIn("WAKEUP_CRITICAL_OFF_IN_SUSPEND",
                      rc.check(load("fail_wakeup_critical_off.json")))
        self.assertIn("PARENT_OFF_CHILD_AWAKE_IN_SUSPEND",
                      rc.check(load("fail_parent_off_child_standby.json")))
        self.assertIn("ACTIVE_CONSUMER_RAIL_OFF",
                      rc.check(load("fail_active_consumer_rail_off.json")))

    def test_standby_retention_rules(self):
        self.assertIn("STANDBY_BELOW_RETENTION",
                      rc.check(load("fail_standby_below_retention.json")))
        self.assertIn("STANDBY_ABOVE_NORMAL",
                      rc.check(load("fail_standby_above_normal.json")))
        self.assertIn("STANDBY_WITHOUT_REASON",
                      rc.check(load("fail_standby_no_reason.json")))

    def test_order_rules(self):
        self.assertIn("SUSPEND_NOT_REVERSE_OF_RESUME",
                      rc.check(load("fail_order_not_reverse.json")))
        self.assertIn("ORDER_NOT_PERMUTATION",
                      rc.check(load("fail_order_duplicate.json")))
        self.assertIn("RESUME_NOT_RESTORING_NORMAL",
                      rc.check(load("fail_resume_not_restoring.json")))

    def test_schema_strict(self):
        self.assertIn("RAIL_KEYS", rc.check(load("fail_extra_key.json")))
        self.assertIn("ORDER_TYPE", rc.check(load("fail_bool_as_order.json")))
        doc = load("pass_base.json")
        doc["surprise"] = 1
        self.assertIn("SCHEMA_TOP_KEYS", rc.check(doc))
        self.assertEqual(rc.check([]), ["SCHEMA_NOT_OBJECT"])
        self.assertEqual(rc.check(None), ["SCHEMA_NOT_OBJECT"])

    def test_unknown_parent_and_consumer_rail(self):
        doc = load("pass_base.json")
        doc["rails"][1]["parent"] = "ghost"
        self.assertIn("PARENT_UNKNOWN", rc.check(doc))
        doc = load("pass_base.json")
        doc["consumers"][0]["rail"] = "ghost"
        self.assertIn("CONSUMER_RAIL_UNKNOWN", rc.check(doc))

    def test_duplicate_ids(self):
        doc = load("pass_base.json")
        doc["rails"][1]["id"] = doc["rails"][0]["id"]
        self.assertTrue(rc.check(doc))

    def test_forbidden_literals(self):
        doc = load("pass_base.json")
        doc["consumers"][0]["id"] = "wake_key"
        doc["rails"][0]["retention_reason"] = "wakeup_logic"
        bad = copy.deepcopy(doc)
        bad["schema"] = "w7-73-regulator7/v1 " + "10" + ".0.0.1"
        self.assertIn("FORBIDDEN_LITERAL", rc.check(bad))

    def test_cli_pass_and_fail(self):
        ok = subprocess.run(
            [sys.executable, str(LAB / "regulator7_checker.py"),
             str(FIX / "pass_base.json")], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        out = json.loads(ok.stdout)
        self.assertEqual(out["verdict"], "OFFLINE_PASS_GATE_OPEN")
        self.assertIs(out["authorizes"], False)
        self.assertEqual(out["hw_percent"], 0)
        bad = subprocess.run(
            [sys.executable, str(LAB / "regulator7_checker.py"),
             str(FIX / "fail_mt6319_concrete_uv.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(json.loads(bad.stdout)["verdict"], "FAIL")

    def test_cli_missing_file_exit2(self):
        r = subprocess.run(
            [sys.executable, str(LAB / "regulator7_checker.py"),
             str(FIX / "nope.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIs(json.loads(r.stdout)["authorizes"], False)

    def test_doc_declares_gate_open(self):
        doc = (ROOT / "docs" / "swarm" / "w7-73-regulator7.md").read_text(
            encoding="utf-8")
        for needle in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "MT6319", "suspens"):
            self.assertIn(needle, doc)


if __name__ == "__main__":
    unittest.main()
