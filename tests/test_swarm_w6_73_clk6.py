"""w6-73-clk6: specifiers OF + assigned-clocks + deferred probe (offline)."""
import copy
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w6-73-clk6"
_spec = importlib.util.spec_from_file_location(
    "clk6_assigned", LANE / "clk6_assigned.py")
clk6 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(clk6)

PASS = ["pass", "pass-anchored", "pass-source-rate", "pass-short-arrays"]
FAIL = {
    "anchor-mismatch-fail": "ANCHOR_MISMATCH",
    "assigned-length-fail": "ASSIGNED_LENGTH",
    "assigned-not-in-clocks-fail": "ASSIGNED_NOT_IN_CLOCKS",
    "assigned-parent-cycle-fail": "ASSIGNED_PARENT_CYCLE",
    "assigned-parent-noop-fail": "ASSIGNED_PARENT_NOOP",
    "assigned-parent-not-allowed-fail": "ASSIGNED_PARENT_NOT_ALLOWED",
    "assigned-rate-noop-fail": "ASSIGNED_RATE_NOOP",
    "assigned-rate-range-fail": "ASSIGNED_RATE_RANGE",
    "assigned-rate-unachievable-fail": "ASSIGNED_RATE_UNACHIEVABLE",
    "assigned-while-enabled-fail": "ASSIGNED_WHILE_ENABLED",
    "bool-int-fail": "SCHEMA",
    "duplicate-clock-name-fail": "SCHEMA",
    "duplicate-register-fail": "DUPLICATE_REGISTER",
    "extra-key-fail": "SCHEMA",
    "final-not-quiescent-fail": "FINAL_NOT_QUIESCENT",
    "final-snapshot-fail": "FINAL_SNAPSHOT",
    "gate-claim-fail": "GATE_CLAIM",
    "initial-snapshot-fail": "INITIAL_SNAPSHOT",
    "lookup-mismatch-fail": "LOOKUP_MISMATCH",
    "lookup-not-probed-fail": "LOOKUP_NOT_PROBED",
    "lookup-unknown-name-fail": "LOOKUP_UNKNOWN_NAME",
    "probe-already-probed-fail": "PROBE_ALREADY_PROBED",
    "probe-expect-mismatch-fail": "PROBE_EXPECT_MISMATCH",
    "qemu-executado-fail": "QEMU_EXECUTED",
    "qemu-timeout-fail": "QEMU_TIMEOUT",
    "release-not-probed-fail": "RELEASE_NOT_PROBED",
    "specifier-cells-fail": "SPECIFIER_CELLS",
    "specifier-index-fail": "SPECIFIER_INDEX",
    "time-regression-fail": "TIME_REGRESSION",
    "unknown-provider-fail": "UNKNOWN_PROVIDER",
    "unregister-in-use-fail": "UNREGISTER_IN_USE",
    "unregister-not-registered-fail": "UNREGISTER_NOT_REGISTERED",
}


def load(name):
    return json.loads((LANE / "fixtures" / f"{name}.json").read_text())


def codes(bundle):
    return [e["code"] for e in clk6.check(bundle)["errors"]]


def test_pass_fixtures_gate_open():
    for name in PASS:
        r = clk6.check(load(name))
        assert r["verdict"] == "OFFLINE_PASS_GATE_OPEN", name
        assert r["errors"] == [] and r["flashable"] is False
        assert r["hw_percent"] == 0 and r["authorizes"] is False
        assert r["authorizes_flip"] is False
        assert r["gate_real_closed"] is False


def test_fail_fixtures_one_defect_one_error():
    assert len(FAIL) >= 12
    for name, code in FAIL.items():
        assert codes(load(name)) == [code], name


def test_all_fixtures_accounted():
    on_disk = {p.stem for p in (LANE / "fixtures").glob("*.json")}
    assert on_disk == set(PASS) | set(FAIL)


def test_unanchored_pass_blocks_on_external_anchor():
    r = clk6.check(load("pass"))
    assert r["head_pinned"] is False
    assert r["blocking_criteria"][0] == "external_anchor"
    assert "deivison_explicit_ok" in r["blocking_criteria"]


def test_anchored_pass_drops_external_anchor():
    r = clk6.check(load("pass-anchored"))
    assert r["head_pinned"] is True
    assert "external_anchor" not in r["blocking_criteria"]
    assert r["blocking_criteria"] == [
        "real_of_assigned_capture", "hw_boot_one_block_rollback",
        "deivison_explicit_ok"]


def test_resealed_substitution_needs_anchor():
    b = load("pass")
    b["ops"][-1]["t_us"] += 1  # semanticamente valido, reselado
    assert clk6.check(b)["errors"] == []
    head = clk6.check(load("pass"))["chain_head"]
    assert codes_with_anchor(b, head) == ["ANCHOR_MISMATCH"]


def codes_with_anchor(bundle, head):
    return [e["code"] for e in
            clk6.check(bundle, expect_head=head)["errors"]]


def test_chain_head_ignores_expect_head():
    b = load("pass-anchored")
    assert clk6.chain_head(b) == b["expect_head"]
    b2 = copy.deepcopy(b)
    b2["expect_head"] = "0" * 64
    assert clk6.chain_head(b2) == b["expect_head"]


def test_deferred_masks_invalid_specifier_until_registered():
    # indice invalido + provider nao registrado = deferred, nao erro;
    # apos registrar, o mesmo probe falha com SPECIFIER_INDEX.
    b = load("specifier-index-fail")
    b["ops"] = [{"t_us": 0, "op": "probe_node", "node": "node_disp",
                 "expect": "deferred"}] + b["ops"]
    assert codes(b) == ["SPECIFIER_INDEX"]


def test_failed_probe_rolls_back_assigned():
    # node_bad muda top_disp (div 2->4) e depois falha em top_bus;
    # o pass principal prova rollback: top_disp so muda no node_disp.
    b = load("pass")
    assert b["final"]["dividers"]["top_disp"] == 4
    assert b["final"]["parents"]["top_bus"] == "pll_alt"
    assert b["final"]["rates"]["bus_child"] == 104_000_000


def test_assigned_parent_before_rate_same_entry():
    # top_bus: pai pll_alt (624M) depois rate 208M => divider 3, nao 4
    # (832/208) como seria se a rate viesse antes do pai.
    assert load("pass")["final"]["dividers"]["top_bus"] == 3


def test_cells_zero_provider_resolves_single_clock():
    b = load("pass-short-arrays")
    assert clk6.check(b)["errors"] == []
    ao = next(p for p in b["providers"] if p["id"] == "prov_ao")
    assert ao["cells"] == 0 and ao["clocks"] == ["ao"]


def test_source_rate_propagates_to_descendants():
    fin = load("pass-source-rate")["final"]["rates"]
    assert fin["pll_alt"] == 640_000_000
    assert fin["top_disp"] == 320_000_000 and fin["codec"] == 160_000_000


def test_gate_claim_variants_fail_closed():
    for mutate in (
            lambda b: b.update(flashable=True),
            lambda b: b.update(hw_percent=1),
            lambda b: b["gate"].update(authorizes=True),
            lambda b: b["gate"].update(authorizes_flip=True)):
        b = load("pass")
        mutate(b)
        assert codes(b) == ["GATE_CLAIM"]


def test_non_object_and_empty_bundle_fail_closed():
    assert codes(None) == ["SCHEMA"]
    assert codes({}) == ["SCHEMA"]
    assert codes([]) == ["SCHEMA"]


def test_cli_pass_and_fail_exit_codes():
    ok = subprocess.run(
        [sys.executable, str(LANE / "clk6_assigned.py"),
         str(LANE / "fixtures" / "pass.json")],
        capture_output=True, text=True)
    assert ok.returncode == 0
    out = json.loads(ok.stdout)
    assert out["verdict"] == "OFFLINE_PASS_GATE_OPEN"
    assert out["authorizes"] is False
    bad = subprocess.run(
        [sys.executable, str(LANE / "clk6_assigned.py"),
         str(LANE / "fixtures" / "specifier-index-fail.json")],
        capture_output=True, text=True)
    assert bad.returncode == 1
    assert json.loads(bad.stdout)["errors"][0]["code"] == "SPECIFIER_INDEX"


def test_cli_expect_head_flag():
    head = clk6.check(load("pass"))["chain_head"]
    ok = subprocess.run(
        [sys.executable, str(LANE / "clk6_assigned.py"),
         str(LANE / "fixtures" / "pass.json"), "--expect-head", head],
        capture_output=True, text=True)
    assert ok.returncode == 0
    assert json.loads(ok.stdout)["head_pinned"] is True


def test_no_ip_or_home_paths_in_lane():
    ip = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
    for path in LANE.rglob("*"):
        if path.is_file() and path.suffix != ".pyc":
            text = path.read_text(errors="ignore")
            assert not ip.search(text), path
            assert ("/ho" + "me/") not in text, path
