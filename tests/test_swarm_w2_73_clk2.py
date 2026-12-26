#!/usr/bin/env python3
"""Testes w2-73-clk2 (offline, NAO-FLASHABLE)."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w2-73-clk2"
sys.path.insert(0, str(LAB))
import ccf_rate  # noqa: E402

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
                r = ccf_rate.check(copy.deepcopy(FIX[name]))
                self.assertEqual(r["verdict"], "OFFLINE_PASS_GATE_OPEN", r)
                self.assertEqual(r["errors"], [])
                self.assertFalse(r["flashable"])
                self.assertFalse(r["gate_real_closed"])
                self.assertFalse(r["authorizes_flip"])
                self.assertEqual(r["hw_percent"], 0)

    def test_each_fail_exactly_one_error(self):
        for name in FAIL:
            with self.subTest(name=name):
                r = ccf_rate.check(copy.deepcopy(FIX[name]))
                self.assertEqual(r["verdict"], "FAIL", r)
                self.assertEqual(len(r["errors"]), 1, r)

    def test_fail_codes_match_names(self):
        expect = {
            "set-rate-gate-on-fail": "SET_RATE_GATED_ON",
            "no-reparent-blocked-fail": "NO_REPARENT_BLOCKED",
            "propagation-not-allowed-fail": "PARENT_PROPAGATION_NOT_ALLOWED",
            "rate-not-achievable-fail": "RATE_NOT_ACHIEVABLE",
            "disturbs-enabled-sibling-fail": "DISTURBS_ENABLED",
            "rate-range-fail": "RATE_RANGE",
            "enable-without-prepare-fail": "ENABLE_WITHOUT_PREPARE",
            "enable-parent-off-fail": "ENABLE_PARENT_OFF",
            "prepare-parent-off-fail": "PREPARE_PARENT_OFF",
            "disable-underflow-fail": "DISABLE_UNDERFLOW",
            "unprepare-while-enabled-fail": "UNPREPARE_WHILE_ENABLED",
            "disable-with-child-enabled-fail": "DISABLE_WITH_CHILD_ENABLED",
            "critical-disable-fail": "CRITICAL_DISABLE",
            "set-parent-not-allowed-fail": "PARENT_NOT_ALLOWED",
            "set-parent-while-enabled-fail": "SET_PARENT_WHILE_ENABLED",
            "rate-noop-fail": "RATE_NOOP",
            "initial-rates-fail": "INITIAL_RATES",
            "final-rates-fail": "FINAL_RATES",
            "final-not-quiescent-fail": "FINAL_NOT_QUIESCENT",
            "anchor-mismatch-fail": "ANCHOR_MISMATCH",
            "claim-gate-fechado-fail": "CLAIM",
            "qemu-executado-fail": "QEMU",
            "time-regression-fail": "TIME_REGRESSION",
        }
        self.assertEqual(set(expect), set(FAIL))
        for name, code in expect.items():
            with self.subTest(name=name):
                r = ccf_rate.check(copy.deepcopy(FIX[name]))
                self.assertTrue(r["errors"][0].startswith(code + ":"), r)


class Semantics(unittest.TestCase):
    def test_propagation_exact_beats_rounding_and_moves_pll(self):
        r = ccf_rate.check(copy.deepcopy(FIX["pass"]))
        self.assertEqual(r["final_rates"]["pll_main"], 600_000_000)
        self.assertEqual(r["final_rates"]["top_bus"], 300_000_000)
        # round_closest: 200M pedido -> 156M (624/4), nao 312M (624/2)
        self.assertEqual(r["final_rates"]["top_disp"], 156_000_000)

    def test_reparent_via_set_rate(self):
        r = ccf_rate.check(copy.deepcopy(FIX["pass-reparent"]))
        self.assertEqual(r["final_parents"]["bus_child"], "pll_alt")
        self.assertEqual(r["final_rates"]["bus_child"], 312_000_000)

    def test_unanchored_pass_still_blocked(self):
        r = ccf_rate.check(copy.deepcopy(FIX["pass"]))
        self.assertFalse(r["head_pinned"])
        self.assertIn("external_anchor", r["blocking_criteria"])
        self.assertIn("deivison_explicit_ok", r["blocking_criteria"])

    def test_anchored_pass_drops_only_external_anchor(self):
        r = ccf_rate.check(copy.deepcopy(FIX["pass-anchored"]))
        self.assertTrue(r["head_pinned"])
        self.assertNotIn("external_anchor", r["blocking_criteria"])
        self.assertEqual(len(r["blocking_criteria"]), 3)

    def test_resealed_substitution_needs_external_anchor(self):
        doc = copy.deepcopy(FIX["pass"])
        head = ccf_rate.chain_head(doc)
        doc["ops"][0]["t_us"] += 1  # semanticamente valido, reselado
        self.assertEqual(ccf_rate.check(copy.deepcopy(doc))["verdict"],
                         "OFFLINE_PASS_GATE_OPEN")
        r = ccf_rate.check(doc, expect_head=head)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(r["errors"][0].startswith("ANCHOR_MISMATCH"))

    def test_bool_is_not_int(self):
        doc = copy.deepcopy(FIX["pass"])
        doc["hw_percent"] = False
        r = ccf_rate.check(doc)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any(e.startswith("CLAIM") for e in r["errors"]))

    def test_extra_key_and_unknown_flag_and_unsorted_table(self):
        for mutate in (
                lambda d: d.update(extra=1),
                lambda d: d["clocks"][3].update(flags=["bogus"]),
                lambda d: d["clocks"][3].update(div_table=[2, 1]),
                lambda d: d["clocks"].append(copy.deepcopy(d["clocks"][0]))):
            doc = copy.deepcopy(FIX["pass"])
            mutate(doc)
            self.assertEqual(ccf_rate.check(doc)["verdict"], "FAIL")

    def test_parent_cycle_rejected(self):
        doc = copy.deepcopy(FIX["pass"])
        for c in doc["clocks"]:
            if c["id"] == "top_bus":
                c["parents"] = ["bus_child"]
                c["parent"] = "bus_child"
        r = ccf_rate.check(doc)
        self.assertEqual(r["verdict"], "FAIL")
        self.assertTrue(any("PARENT_CYCLE" in e for e in r["errors"]), r)

    def test_cli_pass_and_fail_exit_codes(self):
        ok = subprocess.run([sys.executable, str(LAB / "ccf_rate.py"),
                             str(LAB / "fixtures/pass.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("OFFLINE_PASS_GATE_OPEN", ok.stdout)
        bad = subprocess.run([sys.executable, str(LAB / "ccf_rate.py"),
                              str(LAB / "fixtures/no-reparent-blocked-fail.json")],
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertIn("NO_REPARENT_BLOCKED", bad.stdout)


if __name__ == "__main__":
    unittest.main()
