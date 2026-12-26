"""w5-73-clk5: PLL lock frac-N/integer-N + SSC + timeout (offline)."""
import importlib.util
import re
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w5-73-clk5"
_spec = importlib.util.spec_from_file_location(
    "clk5_pll_lock", LANE / "clk5_pll_lock.py")
clk5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(clk5)


def load(name):
    return json.loads((LANE / "fixtures" / f"{name}.json").read_text())


def codes(name):
    return [e["code"] for e in clk5.check(load(name))["errors"]]


PASS = ["pass", "pass-anchored", "pass-retry-timeout", "pass-tolerancia"]
FAIL = {
    "anchor-mismatch-fail": "ANCHOR_MISMATCH",
    "bool-int-fail": "SCHEMA",
    "cfg-noop-fail": "CFG_NOOP",
    "cfg-while-failed-fail": "CFG_WHILE_FAILED",
    "cfg-while-locked-fail": "CFG_WHILE_ACTIVE",
    "consumer-not-locked-fail": "CONSUMER_NOT_LOCKED",
    "consumer-stop-underflow-fail": "CONSUMER_STOP_UNDERFLOW",
    "disable-critical-fail": "DISABLE_CRITICAL",
    "disable-while-locking-fail": "DISABLE_WHILE_LOCKING",
    "disable-with-consumer-fail": "DISABLE_WITH_CONSUMER",
    "enable-not-disabled-fail": "ENABLE_NOT_DISABLED",
    "fbdiv-range-fail": "FBDIV_RANGE",
    "final-not-quiescent-fail": "FINAL_NOT_QUIESCENT",
    "final-snapshot-fail": "FINAL_SNAPSHOT",
    "frac-range-fail": "FRAC_RANGE",
    "frac-unsupported-fail": "FRAC_UNSUPPORTED",
    "gate-claim-fail": "GATE_CLAIM",
    "initial-snapshot-fail": "INITIAL_SNAPSHOT",
    "lock-expect-mismatch-fail": "LOCK_EXPECT_MISMATCH",
    "lock-not-stable-fail": "LOCK_NOT_STABLE",
    "lock-poll-early-fail": "LOCK_POLL_EARLY",
    "out-range-fail": "OUT_RANGE",
    "poll-not-locking-fail": "POLL_NOT_LOCKING",
    "postdiv-invalid-fail": "POSTDIV_INVALID",
    "qemu-executado-fail": "QEMU_EXECUTED",
    "ssc-exceeds-consumer-fail": "SSC_EXCEEDS_CONSUMER",
    "ssc-range-fail": "SSC_RANGE",
    "ssc-step-fail": "SSC_STEP",
    "ssc-unsupported-fail": "SSC_UNSUPPORTED",
    "target-tolerance-fail": "TARGET_TOLERANCE",
    "time-regression-fail": "TIME_REGRESSION",
    "unknown-pll-fail": "UNKNOWN_PLL",
    "vco-range-fail": "VCO_RANGE",
}


def test_pass_fixtures_gate_open():
    for name in PASS:
        r = clk5.check(load(name))
        assert r["verdict"] == "OFFLINE_PASS_GATE_OPEN", name
        assert r["errors"] == [] and r["flashable"] is False
        assert r["hw_percent"] == 0 and r["authorizes"] is False
        assert r["authorizes_flip"] is False
        assert r["gate_real_closed"] is False


def test_fail_fixtures_one_defect_one_error():
    assert len(FAIL) >= 12
    for name, code in FAIL.items():
        assert codes(name) == [code], name


def test_all_fixtures_accounted():
    on_disk = {p.stem for p in (LANE / "fixtures").glob("*.json")}
    assert on_disk == set(PASS) | set(FAIL)


def test_rate_exact_fraction():
    cfg = {"fbdiv": 40, "frac": 128, "postdiv": 2, "ssc_ppm": 0}
    assert clk5.rate_of(cfg, 8) == Fraction(526_500_000)
    assert clk5.vco_of(cfg, 8) == Fraction(1_053_000_000)
    # frac 1/256 de 26M nao e inteiro: rate exata, nunca float
    odd = {"fbdiv": 32, "frac": 1, "postdiv": 1, "ssc_ppm": 0}
    assert clk5.rate_of(odd, 8) == Fraction(1_664_203_125, 2)
    assert clk5.rate_str(clk5.rate_of(odd, 8)) == "1664203125/2"


def test_ssc_bounds_exact():
    lo, hi = clk5.ssc_bounds(Fraction(897_000_000), 5000)
    assert hi == Fraction(901_485_000) and lo == Fraction(892_515_000)


def test_ssc_pushing_out_of_range_rejected():
    b = load("pass")
    # 988M com SSC 5000ppm: hi=992.94M dentro; sobe out_max p/ baixo via
    # cfg 988M + ssc e teto declarado menor -> OUT_RANGE, nao SSC_RANGE
    b["plls"]["pll_main"]["out_max_hz"] = 990_000_000
    b["ops"][0].update(fbdiv=38, frac=0, postdiv=1, ssc_ppm=5000,
                       target_hz=988_000_000)
    assert [e["code"] for e in clk5.check(b)["errors"]] == ["OUT_RANGE"]


def test_anchor_pinned_removes_only_external_criterion():
    r = clk5.check(load("pass-anchored"))
    assert r["head_pinned"] is True
    assert "external_anchor" not in r["blocking_criteria"]
    assert "deivison_explicit_ok" in r["blocking_criteria"]
    r2 = clk5.check(load("pass"))
    assert r2["head_pinned"] is False
    assert "external_anchor" in r2["blocking_criteria"]


def test_resealed_substitution_needs_anchor():
    b = load("pass-tolerancia")  # semanticamente valido, outro bundle
    b["expect_head"] = clk5.chain_head(load("pass"))
    assert [e["code"] for e in clk5.check(b)["errors"]] == \
        ["ANCHOR_MISMATCH"]


def test_lock_boundary_exact_times_pass():
    b = load("pass")
    # poll exatamente em enable+lock e consumidor em locked+stable ja
    # sao os tempos da fixture; 1us antes de cada um reprova (fixtures)
    assert b["ops"][2]["t_us"] == 60 and b["ops"][3]["t_us"] == 80
    assert codes("lock-poll-early-fail") == ["LOCK_POLL_EARLY"]
    assert codes("lock-not-stable-fail") == ["LOCK_NOT_STABLE"]


def test_timeout_then_cfg_without_disable_fails_but_retry_passes():
    assert codes("cfg-while-failed-fail") == ["CFG_WHILE_FAILED"]
    assert clk5.check(load("pass-retry-timeout"))["errors"] == []


def test_schema_strictness():
    for mutate in (
            lambda b: b.update(extra=1),
            lambda b: b.pop("ops"),
            lambda b: b.update(ops=[]),
            lambda b: b["ops"][0].update(t_us=-1),
            lambda b: b["ops"][0].update(op="flash"),
            lambda b: b["qemu"].update(declared_timeout_s=61),
            lambda b: b["gate"].update(hw_percent=1),
            lambda b: b.update(schema="outro/9"),
    ):
        b = load("pass")
        mutate(b)
        assert clk5.check(b)["verdict"] == "FAIL"
        assert len(clk5.check(b)["errors"]) == 1


def test_unknown_consumer_and_double_start():
    b = load("pass")
    b["ops"][3]["consumer"] = "cons_zzz"
    assert [e["code"] for e in clk5.check(b)["errors"]] == \
        ["UNKNOWN_CONSUMER"]
    b = load("pass")
    b["ops"].insert(4, dict(op="consumer_start", t_us=85,
                            consumer="cons_main"))
    assert [e["code"] for e in clk5.check(b)["errors"]] == \
        ["CONSUMER_ALREADY_ACTIVE"]


def test_disable_underflow():
    b = load("pass")
    b["ops"].append(dict(op="disable", t_us=570, pll="pll_alt"))
    assert [e["code"] for e in clk5.check(b)["errors"]] == \
        ["DISABLE_UNDERFLOW"]


def test_cli_pass_and_fail_rc():
    ok = subprocess.run(
        [sys.executable, str(LANE / "clk5_pll_lock.py"),
         str(LANE / "fixtures" / "pass.json"), "--json"],
        capture_output=True, text=True, timeout=30)
    assert ok.returncode == 0
    out = json.loads(ok.stdout)
    assert out["verdict"] == "OFFLINE_PASS_GATE_OPEN"
    assert out["authorizes"] is False
    bad = subprocess.run(
        [sys.executable, str(LANE / "clk5_pll_lock.py"),
         str(LANE / "fixtures" / "lock-poll-early-fail.json")],
        capture_output=True, text=True, timeout=30)
    assert bad.returncode == 1 and "LOCK_POLL_EARLY" in bad.stdout


def test_cli_expect_head():
    head = clk5.chain_head(load("pass"))
    ok = subprocess.run(
        [sys.executable, str(LANE / "clk5_pll_lock.py"),
         str(LANE / "fixtures" / "pass.json"),
         "--expect-head", head],
        capture_output=True, text=True, timeout=30)
    assert ok.returncode == 0 and "pinned=True" in ok.stdout


def test_no_forbidden_strings_in_lane():
    for p in list(LANE.rglob("*")) + [ROOT / "docs" / "swarm" /
                                      "w5-73-clk5.md"]:
        if p.is_file() and p.suffix in (".py", ".md", ".json"):
            text = p.read_text()
            assert not re.search(r"100\.\d+\.\d+\.\d+", text), p
            assert "/" + "home/" not in text, p
