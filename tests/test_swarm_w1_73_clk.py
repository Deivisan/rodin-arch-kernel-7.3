"""Testes w1-73-clk: modelo de registradores topckgen (mux/div/gate)."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-clk"
spec = importlib.util.spec_from_file_location("topckgen", LANE / "topckgen.py")
tg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tg)

FAIL_CODES = {
    "ancora-mismatch-fail": "ANCHOR_MISMATCH",
    "cfg-consumer-active-fail": "CFG_WHILE_CONSUMER_ACTIVE",
    "cfg-gated-on-fail": "CFG_WHILE_GATED_ON",
    "cfg-word-final-fail": "CFG_WORD_FINAL",
    "cfg-word-initial-fail": "CFG_WORD_INITIAL",
    "claim-gate-fechado-fail": "CLAIM",
    "consumer-clock-off-fail": "CONSUMER_CLOCK_OFF",
    "critical-gate-off-fail": "CRITICAL_GATE_OFF",
    "divider-range-fail": "DIVIDER_OUT_OF_RANGE",
    "gate-off-consumer-active-fail": "GATE_OFF_CONSUMER_ACTIVE",
    "mux-noop-fail": "MUX_NOOP",
    "parent-not-allowed-fail": "PARENT_NOT_ALLOWED",
    "parent-off-gate-on-fail": "PARENT_OFF",
    "poll-early-fail": "UPDATE_BUSY_POLL_EARLY",
    "qemu-executado-fail": "QEMU",
    "rate-range-fail": "RATE_OUT_OF_RANGE",
    "source-disable-child-on-fail": "SOURCE_DISABLE_CHILD_ON",
    "time-regression-fail": "TIME_REGRESSION",
    "update-pending-fail": "UPDATE_PENDING",
    "update-unpolled-final-fail": "UPDATE_UNPOLLED_FINAL",
}


def load(name):
    return json.loads((LANE / "fixtures" / f"{name}.json").read_text())


class TestTopckgen(unittest.TestCase):
    def test_pass_gate_aberto_e_ancora_bloqueante(self):
        r = tg.check(load("pass"))
        self.assertEqual(r["verdict"], "OFFLINE_PASS_GATE_OPEN")
        self.assertEqual(r["errors"], [])
        self.assertFalse(r["flashable"])
        self.assertEqual(r["hw_percent"], 0)
        self.assertFalse(r["gate_real_closed"])
        self.assertFalse(r["authorizes_flip"])
        self.assertFalse(r["head_pinned"])
        self.assertIn("external_anchor", r["blocking_criteria"])
        self.assertIn("deivison_explicit_ok", r["blocking_criteria"])

    def test_pass_rates_e_cfg_words_finais(self):
        doc, r = load("pass"), tg.check(load("pass"))
        self.assertEqual(r["final_parents"],
                         {"top_bus": "pll_main", "top_disp": "pll_alt",
                          "top_ao": "clk26m"})
        self.assertEqual(r["final_dividers"],
                         {"top_bus": 4, "top_disp": 2, "top_ao": 1})
        # 832M/4 e 624M/2: set_cfg atomico, sem rate transitoria
        self.assertEqual(r["final_rates"]["top_bus"], 208_000_000)
        self.assertEqual(r["final_rates"]["top_disp"], 312_000_000)
        self.assertEqual(r["final_rates"]["top_ao"], 26_000_000)
        self.assertEqual(r["final_cfg_words"], doc["final_cfg_words"])
        # top_ao: mux0 div-1=0 gate bit12
        self.assertEqual(r["final_cfg_words"]["top_ao"], 1 << 12)

    def test_pass_rollback_restaura_cfg_inicial(self):
        doc, r = load("pass-rollback"), tg.check(load("pass-rollback"))
        self.assertEqual(r["verdict"], "OFFLINE_PASS_GATE_OPEN")
        self.assertEqual(r["final_cfg_words"], doc["initial_cfg_words"])
        self.assertEqual(r["final_parents"]["top_bus"], "clk26m")

    def test_pass_anchored_remove_so_ancora(self):
        r = tg.check(load("pass-anchored"))
        self.assertEqual(r["verdict"], "OFFLINE_PASS_GATE_OPEN")
        self.assertTrue(r["head_pinned"])
        self.assertNotIn("external_anchor", r["blocking_criteria"])
        self.assertEqual(len(r["blocking_criteria"]), 3)

    def test_substituicao_reselada_so_ancora_pega(self):
        doc = load("pass-anchored")
        head = doc["expect_head"]
        doc["muxes"][0]["update_us"] = 40  # semantica segue valida
        # poll em 100us apos set_cfg em 50: busy ate 90, ainda ok
        self.assertEqual(tg.check(doc)["verdict"], "FAIL")  # ancora velha
        sem = copy.deepcopy(doc)
        del sem["expect_head"]
        r = tg.check(sem)
        self.assertEqual(r["verdict"], "OFFLINE_PASS_GATE_OPEN")
        self.assertFalse(r["head_pinned"])
        self.assertNotEqual(r["chain_head"], head)
        r2 = tg.check(sem, expect_head=head)
        self.assertTrue(r2["errors"][0].startswith("ANCHOR_MISMATCH:"))

    def test_fixtures_um_defeito(self):
        self.assertGreaterEqual(len(FAIL_CODES) + 3, 12)
        on_disk = {p.stem for p in (LANE / "fixtures").glob("*-fail.json")}
        self.assertEqual(on_disk, set(FAIL_CODES))
        for name, code in FAIL_CODES.items():
            with self.subTest(fixture=name):
                r = tg.check(load(name))
                self.assertEqual(r["verdict"], "FAIL")
                self.assertEqual(len(r["errors"]), 1, r["errors"])
                self.assertTrue(r["errors"][0].startswith(code + ":"),
                                r["errors"])

    def test_fail_closed_schema(self):
        base = load("pass")
        casos = []
        d = copy.deepcopy(base); d["extra"] = 1; casos.append(d)
        d = copy.deepcopy(base); del d["ops"]; casos.append(d)
        d = copy.deepcopy(base); d["hw_percent"] = True; casos.append(d)
        d = copy.deepcopy(base); d["sources"][0]["rate_hz"] = -26; casos.append(d)
        d = copy.deepcopy(base); d["sources"][0]["rate_hz"] = "26M"; casos.append(d)
        d = copy.deepcopy(base); d["muxes"][0]["divider"] = True; casos.append(d)
        d = copy.deepcopy(base); d["ops"] = []; casos.append(d)
        d = copy.deepcopy(base); d["ops"][0]["op"] = "flash"; casos.append(d)
        d = copy.deepcopy(base); d["qemu"]["timeout_s"] = 3600; casos.append(d)
        d = copy.deepcopy(base)
        d["muxes"][0]["cfg"]["div_shift"] = 0  # sobrepoe mux field
        casos.append(d)
        d = copy.deepcopy(base)
        d["consumers"][0]["clock"] = "top_inexistente"; casos.append(d)
        for doc in casos:
            self.assertEqual(tg.check(doc)["verdict"], "FAIL")
        self.assertEqual(tg.check(None)["verdict"], "FAIL")
        self.assertEqual(tg.check({})["verdict"], "FAIL")
        self.assertEqual(tg.check("false")["verdict"], "FAIL")

    def test_cli_exit_codes(self):
        exe = [sys.executable, str(LANE / "topckgen.py")]
        ok = subprocess.run(exe + [str(LANE / "fixtures/pass.json"), "--json"],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(json.loads(ok.stdout)["verdict"],
                         "OFFLINE_PASS_GATE_OPEN")
        bad = subprocess.run(
            exe + [str(LANE / "fixtures/poll-early-fail.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        self.assertIn("UPDATE_BUSY_POLL_EARLY", bad.stdout)
        missing = subprocess.run(exe + [str(LANE / "fixtures/nao-existe.json")],
                                 capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2)


if __name__ == "__main__":
    unittest.main()
