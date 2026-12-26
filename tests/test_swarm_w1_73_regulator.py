#!/usr/bin/env python3
"""Testes w1-73-regulator: checker offline, NAO-FLASHABLE, HW=0%."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-regulator"
FIX = LANE / "fixtures"
spec = importlib.util.spec_from_file_location(
    "regulator", LANE / "regulator.py")
rg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rg)

EXPECTED_FAIL = {
    "ancora-mismatch-fail": "ANCHOR_MISMATCH",
    "cfg-word-final-fail": "CFG_WORD_FINAL",
    "cfg-word-initial-fail": "CFG_WORD_INITIAL",
    "claim-gate-fechado-fail": "CLAIM",
    "consumer-rail-off-fail": "CONSUMER_RAIL_OFF",
    "consumer-voltage-range-fail": "CONSUMER_VOLTAGE_RANGE",
    "disable-child-on-fail": "DISABLE_CHILD_ON",
    "disable-consumer-active-fail": "DISABLE_CONSUMER_ACTIVE",
    "disable-critical-fail": "CRITICAL_DISABLE",
    "dropout-fail": "DROPOUT",
    "enable-supply-off-fail": "SUPPLY_OFF",
    "load-exceeded-fail": "LOAD_EXCEEDED",
    "low-power-consumer-active-fail": "LOW_POWER_CONSUMER_ACTIVE",
    "poll-early-fail": "SETTLE_POLL_EARLY",
    "poll-without-settle-fail": "POLL_WITHOUT_SETTLE",
    "qemu-executado-fail": "QEMU",
    "settle-pending-fail": "SETTLE_PENDING",
    "settle-unpolled-final-fail": "SETTLE_UNPOLLED_FINAL",
    "step-too-large-fail": "STEP_TOO_LARGE",
    "time-regression-fail": "TIME_REGRESSION",
    "voltage-consumer-range-fail": "VOLTAGE_CONSUMER_RANGE",
    "voltage-noop-fail": "VOLTAGE_NOOP",
    "voltage-not-selector-fail": "VOLTAGE_NOT_SELECTOR",
    "voltage-out-of-constraint-fail": "VOLTAGE_OUT_OF_CONSTRAINT",
}
EXPECTED_PASS = ["pass", "pass-anchored", "pass-rollback"]


def load(name):
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


class TestFixtures(unittest.TestCase):
    def test_inventory(self):
        names = sorted(p.stem for p in FIX.glob("*.json"))
        self.assertEqual(names, sorted(EXPECTED_PASS + list(EXPECTED_FAIL)))
        self.assertGreaterEqual(len(EXPECTED_FAIL), 12)

    def test_pass_fixtures(self):
        for name in EXPECTED_PASS:
            with self.subTest(name=name):
                r = rg.check(load(name))
                self.assertEqual(r["verdict"], "OFFLINE_PASS_GATE_OPEN")
                self.assertEqual(r["errors"], [])
                self.assertFalse(r["flashable"])
                self.assertEqual(r["hw_percent"], 0)
                self.assertFalse(r["gate_real_closed"])
                self.assertFalse(r["authorizes_flip"])

    def test_fail_fixtures_single_defect(self):
        for name, code in EXPECTED_FAIL.items():
            with self.subTest(name=name):
                r = rg.check(load(name))
                self.assertEqual(r["verdict"], "FAIL")
                self.assertEqual(len(r["errors"]), 1, r["errors"])
                self.assertTrue(r["errors"][0].startswith(code + ":"),
                                r["errors"])

    def test_anchored_pins_head(self):
        r = rg.check(load("pass-anchored"))
        self.assertTrue(r["head_pinned"])
        self.assertNotIn("external_anchor", r["blocking_criteria"])
        self.assertIn("deivison_explicit_ok", r["blocking_criteria"])

    def test_unanchored_keeps_all_blocking(self):
        r = rg.check(load("pass"))
        self.assertFalse(r["head_pinned"])
        self.assertEqual(r["blocking_criteria"], rg.BLOCKING)

    def test_final_voltages(self):
        r = rg.check(load("pass"))
        self.assertEqual(r["final_voltages_uv"]["vcore"], 900_000)
        self.assertEqual(r["final_voltages_uv"]["vao"], 1_800_000)


class TestFailClosed(unittest.TestCase):
    def setUp(self):
        self.doc = load("pass")

    def check_bad(self, doc):
        r = rg.check(doc)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(r["errors"])
        return r

    def test_bool_is_not_int(self):
        d = copy.deepcopy(self.doc)
        d["hw_percent"] = False
        self.check_bad(d)

    def test_extra_key(self):
        d = copy.deepcopy(self.doc)
        d["surpresa"] = 1
        self.check_bad(d)

    def test_flashable_claim(self):
        d = copy.deepcopy(self.doc)
        d["nao_flashable"] = False
        self.check_bad(d)

    def test_authorizes_flip(self):
        d = copy.deepcopy(self.doc)
        d["authorizes_flip"] = True
        self.check_bad(d)

    def test_supply_cycle(self):
        d = copy.deepcopy(self.doc)
        for rail in d["rails"]:
            if rail["id"] == "vio":
                rail["supply"] = "vchild"
        self.check_bad(d)

    def test_duplicate_id(self):
        d = copy.deepcopy(self.doc)
        d["consumers"][0]["id"] = "vcore"
        self.check_bad(d)

    def test_cfg_layout_overlap(self):
        d = copy.deepcopy(self.doc)
        d["rails"][0]["cfg"]["enable_bit"] = 1
        self.check_bad(d)

    def test_external_anchor_mismatch(self):
        r = rg.check(self.doc, expect_head="0" * 64)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(r["errors"][0].startswith("ANCHOR_MISMATCH"))

    def test_rejected_op_not_applied(self):
        # disable critico reprovado nao desliga o rail: sequencia seguinte
        # limpa continua valida exceto pelo unico erro ja registrado
        d = copy.deepcopy(self.doc)
        d["ops"] = [{"t_us": 0, "op": "disable", "rail": "vao"}] + d["ops"]
        r = rg.check(d)
        self.assertEqual(len(r["errors"]), 1)
        self.assertTrue(r["errors"][0].startswith("CRITICAL_DISABLE"))


class TestCli(unittest.TestCase):
    def run_cli(self, name):
        return subprocess.run(
            [sys.executable, str(LANE / "regulator.py"),
             str(FIX / f"{name}.json")],
            capture_output=True, text=True, timeout=30)

    def test_cli_pass(self):
        p = self.run_cli("pass")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertIn("OFFLINE_PASS_GATE_OPEN", p.stdout)

    def test_cli_fail(self):
        p = self.run_cli("dropout-fail")
        self.assertEqual(p.returncode, 1)
        self.assertIn("DROPOUT", p.stdout)

    def test_cli_missing_file(self):
        p = subprocess.run(
            [sys.executable, str(LANE / "regulator.py"), "/nonexistent.json"],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
