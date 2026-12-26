#!/usr/bin/env python3
"""Testes w3-73-clk3 (offline, NAO-FLASHABLE)."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w3-73-clk3"
sys.path.insert(0, str(LAB))
import notifier_phase  # noqa: E402

FIX = {p.stem: json.loads(p.read_text())
       for p in sorted((LAB / "fixtures").glob("*.json"))}
PASS = [n for n in FIX if n.startswith("pass")]
FAIL = [n for n in FIX if n.endswith("-fail")]


class Fixtures(unittest.TestCase):
    def test_counts(self):
        self.assertGreaterEqual(len(PASS), 3)
        self.assertGreaterEqual(len(FAIL), 12)

    def test_pass_verdict_gate_open(self):
        for name in PASS:
            with self.subTest(name=name):
                r = notifier_phase.check(copy.deepcopy(FIX[name]))
                self.assertEqual(r["verdict"], "OFFLINE_PASS_GATE_OPEN", r)
                self.assertEqual(r["errors"], [])
                self.assertFalse(r["flashable"])
                self.assertTrue(r["nao_flashable"])
                self.assertFalse(r["gate_real_closed"])
                self.assertFalse(r["authorizes_flip"])
                self.assertEqual(r["hw_percent"], 0)

    def test_each_fail_exactly_one_error(self):
        for name in FAIL:
            with self.subTest(name=name):
                r = notifier_phase.check(copy.deepcopy(FIX[name]))
                self.assertEqual(r["verdict"], "FAIL", r)
                self.assertEqual(len(r["errors"]), 1, r)

    def test_fail_codes_match_names(self):
        expect = {
            "phase-step-fail": "PHASE_STEP",
            "phase-range-fail": "PHASE_RANGE",
            "phase-noop-fail": "PHASE_NOOP",
            "phase-unsupported-fail": "PHASE_UNSUPPORTED",
            "phase-while-enabled-fail": "PHASE_WHILE_ENABLED",
            "duty-step-fail": "DUTY_STEP",
            "duty-range-fail": "DUTY_RANGE",
            "duty-noop-fail": "DUTY_NOOP",
            "duty-unsupported-fail": "DUTY_UNSUPPORTED",
            "duty-while-enabled-fail": "DUTY_WHILE_ENABLED",
            "veto-unexpected-fail": "VETO_UNEXPECTED",
            "veto-missing-fail": "VETO_MISSING",
            "set-rate-not-source-fail": "SET_RATE_NOT_SOURCE",
            "rate-range-fail": "RATE_RANGE",
            "rate-step-fail": "RATE_STEP",
            "rate-noop-fail": "RATE_NOOP",
            "notifier-duplicate-fail": "NOTIFIER_DUPLICATE",
            "notifier-unknown-fail": "NOTIFIER_UNKNOWN",
            "enable-parent-off-fail": "ENABLE_PARENT_OFF",
            "disable-with-child-enabled-fail": "DISABLE_WITH_CHILD_ENABLED",
            "disable-underflow-fail": "DISABLE_UNDERFLOW",
            "critical-disable-fail": "CRITICAL_DISABLE",
            "unknown-clock-fail": "UNKNOWN_CLOCK",
            "time-regression-fail": "TIME_REGRESSION",
            "initial-snapshot-fail": "INITIAL_SNAPSHOT",
            "final-rates-fail": "FINAL_RATES",
            "final-phases-fail": "FINAL_PHASES",
            "final-events-fail": "FINAL_EVENTS",
            "final-not-quiescent-fail": "FINAL_NOT_QUIESCENT",
            "anchor-mismatch-fail": "ANCHOR_MISMATCH",
            "claim-gate-fechado-fail": "CLAIM",
            "qemu-executado-fail": "QEMU",
        }
        self.assertEqual(set(expect), set(FAIL))
        for name, code in expect.items():
            with self.subTest(name=name):
                r = notifier_phase.check(copy.deepcopy(FIX[name]))
                self.assertTrue(r["errors"][0].startswith(code + ":"), r)


class Semantics(unittest.TestCase):
    def test_veto_aborts_without_post_and_keeps_rate(self):
        r = notifier_phase.check(copy.deepcopy(FIX["pass"]))
        ev = r["events"]
        # tentativa 600->1000 vetada por sub_disp_hi: ABORT reverso, sem POST
        i = ev.index("PRE:sub_disp_hi:disp:150000000->250000000")
        self.assertEqual(ev[i + 1:i + 4], [
            "ABORT:sub_disp_hi:disp:150000000->250000000",
            "ABORT:sub_bus:top_bus:300000000->500000000",
            "ABORT:sub_pll:pll_main:600000000->1000000000"])
        self.assertNotIn("POST:sub_pll:pll_main:1000000000", ev)
        # commit seguinte parte de 600M (rollback), nao de 1000M
        self.assertIn("PRE:sub_pll:pll_main:600000000->640000000", ev)
        self.assertEqual(r["final_rates"]["pll_main"], 640_000_000)
        self.assertEqual(r["final_rates"]["disp"], 160_000_000)

    def test_pre_order_dfs_and_priority(self):
        r = notifier_phase.check(copy.deepcopy(FIX["pass"]))
        pre = [e for e in r["events"][:8] if e.startswith("PRE:")]
        self.assertEqual(pre, [
            "PRE:sub_pll:pll_main:800000000->600000000",
            "PRE:sub_bus:top_bus:400000000->300000000",
            "PRE:sub_disp_hi:disp:200000000->150000000",
            "PRE:sub_disp_lo:disp:200000000->150000000"])

    def test_phase_duty_preserved_across_rate_change(self):
        r = notifier_phase.check(copy.deepcopy(FIX["pass"]))
        self.assertEqual(r["final_phases"]["disp"], 270)
        self.assertEqual(r["final_phases"]["top_bus"], 135)
        self.assertEqual(r["final_duties"]["top_bus"], 400)
        self.assertEqual(r["final_duties"]["disp"], 250)

    def test_veto_below_first_subscriber(self):
        r = notifier_phase.check(copy.deepcopy(FIX["pass-veto-below"]))
        self.assertEqual(r["events"], [
            "PRE:sub_pll:pll_main:800000000->400000000",
            "ABORT:sub_pll:pll_main:800000000->400000000"])
        self.assertEqual(r["final_rates"]["pll_main"], 800_000_000)

    def test_unanchored_pass_still_blocked(self):
        r = notifier_phase.check(copy.deepcopy(FIX["pass"]))
        self.assertFalse(r["head_pinned"])
        self.assertIn("external_anchor", r["blocking_criteria"])
        self.assertIn("deivison_explicit_ok", r["blocking_criteria"])

    def test_anchored_pass_drops_only_external_anchor(self):
        r = notifier_phase.check(copy.deepcopy(FIX["pass-anchored"]))
        self.assertTrue(r["head_pinned"])
        self.assertNotIn("external_anchor", r["blocking_criteria"])
        self.assertEqual(len(r["blocking_criteria"]), 3)

    def test_resealed_substitution_needs_external_anchor(self):
        doc = copy.deepcopy(FIX["pass"])
        head = notifier_phase.chain_head(doc)
        doc["ops"][0]["t_us"] += 1  # semanticamente valido, reselado
        self.assertEqual(notifier_phase.check(copy.deepcopy(doc))["verdict"],
                         "OFFLINE_PASS_GATE_OPEN")
        r = notifier_phase.check(doc, expect_head=head)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(r["errors"][0].startswith("ANCHOR_MISMATCH"))

    def test_bool_is_not_int(self):
        doc = copy.deepcopy(FIX["pass"])
        doc["hw_percent"] = False
        r = notifier_phase.check(doc)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any(e.startswith("CLAIM") for e in r["errors"]))

    def test_extra_key_unknown_flag_duplicate_clock(self):
        for mutate in (
                lambda d: d.update(extra=1),
                lambda d: d["clocks"][2].update(flags=["bogus"]),
                lambda d: d["clocks"].append(copy.deepcopy(d["clocks"][0])),
                lambda d: d["subscribers"].append(
                    copy.deepcopy(d["subscribers"][0]))):
            doc = copy.deepcopy(FIX["pass"])
            mutate(doc)
            self.assertEqual(notifier_phase.check(doc)["verdict"], "FAIL")

    def test_parent_cycle_rejected(self):
        doc = copy.deepcopy(FIX["pass"])
        for c in doc["clocks"]:
            if c["id"] == "top_bus":
                c["parent"] = "disp"
                c["rate_hz"] = None
        r = notifier_phase.check(doc)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("PARENT_CYCLE" in e for e in r["errors"]), r)

    def test_cli_pass_and_fail_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, str(LAB / "notifier_phase.py"),
             str(LAB / "fixtures/pass.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("OFFLINE_PASS_GATE_OPEN", ok.stdout)
        bad = subprocess.run(
            [sys.executable, str(LAB / "notifier_phase.py"),
             str(LAB / "fixtures/veto-unexpected-fail.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertIn("VETO_UNEXPECTED", bad.stdout)


if __name__ == "__main__":
    unittest.main()
