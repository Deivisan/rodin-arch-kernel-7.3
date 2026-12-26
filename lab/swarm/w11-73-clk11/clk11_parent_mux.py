"""clk11 checker: clock parent/mux *design* validation, rates null.

Distinct axis from earlier clock lanes (w1 topckgen mux/div/gate +
update handshake, w2 set_rate flags + prepare/enable, w3 notifier
veto + phase/duty, w5 PLL lock/SSC, w6 OF assigned-clocks): here the
object is the design-time parent/mux topology itself -- selector
code assignment (including reserved codes), parent-option legality
(no descendant options), depth/fanout budgets, critical-parent
preservation and design freeze -- with every rate explicitly null.
No rate is known, claimed or derived; a non-null rate anywhere
fails closed (RATE_NOT_NULL).

NAO-FLASHABLE, HW=0%, authorizes=false always. QEMU is declared
only, never executed. Fail-fast: first defect wins, so each failing
fixture carries exactly one error code.
"""
from __future__ import annotations

import hashlib
import json
import math
import sys

try:  # package or plain-path import (tests insert this dir on sys.path)
    from clk11_graph import chain_to_source, depths, descendants, fanouts, find_cycle
except ImportError:  # pragma: no cover
    from .clk11_graph import chain_to_source, depths, descendants, fanouts, find_cycle

SCHEMA = "w11-73-clk11/v1"
TOP_KEYS = {"schema", "nao_flashable", "hw_percent", "authorizes", "qemu",
            "limits", "clocks", "ops", "initial", "final", "expect_head"}
CLOCK_KEYS = {"name", "kind", "parents", "codes", "reserved_codes",
              "selector_width", "parent", "glitch_free", "critical",
              "frozen", "rate_hz"}
BLOCKING = ["external_anchor", "real_parent_mux_capture",
            "hw_boot_one_block_rollback", "deivison_explicit_ok"]


class Fail(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _exact(obj, keys, what):
    if not isinstance(obj, dict) or set(obj) != keys:
        raise Fail("SCHEMA_KEYS", what)


def _rate_null(value, what):
    if value is not None:
        raise Fail("RATE_NOT_NULL", what)


def chain_head(bundle):
    canon = {k: v for k, v in bundle.items() if k != "expect_head"}
    blob = json.dumps(canon, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True).encode()
    return hashlib.sha256(blob).hexdigest()


def _check_claims(b):
    if b["schema"] != SCHEMA:
        raise Fail("SCHEMA_ID")
    if b["nao_flashable"] is not True:
        raise Fail("CLAIM_FLASHABLE")
    if not _is_int(b["hw_percent"]) or b["hw_percent"] != 0:
        raise Fail("CLAIM_HW")
    if b["authorizes"] is not False:
        raise Fail("CLAIM_AUTHORIZES")
    q = b["qemu"]
    _exact(q, {"declared", "executed", "timeout_s"}, "qemu")
    if q["declared"] is not True:
        raise Fail("QEMU_NOT_DECLARED")
    if q["executed"] is not False:
        raise Fail("QEMU_EXECUTED")
    if not _is_int(q["timeout_s"]) or not 1 <= q["timeout_s"] <= 60:
        raise Fail("QEMU_TIMEOUT")
    lim = b["limits"]
    _exact(lim, {"max_depth", "max_fanout"}, "limits")
    for k in ("max_depth", "max_fanout"):
        if not _is_int(lim[k]) or lim[k] < 1:
            raise Fail("LIMITS_INVALID", k)
    if b["expect_head"] is not None and not (
            isinstance(b["expect_head"], str) and len(b["expect_head"]) == 64
            and all(ch in "0123456789abcdef" for ch in b["expect_head"])):
        raise Fail("ANCHOR_FORMAT")


def _check_clocks(b):
    clocks = b["clocks"]
    if not isinstance(clocks, list) or not clocks:
        raise Fail("CLOCKS_EMPTY")
    names = []
    for c in clocks:
        _exact(c, CLOCK_KEYS, "clock")
        if not isinstance(c["name"], str) or not c["name"]:
            raise Fail("CLOCK_NAME")
        names.append(c["name"])
        _rate_null(c["rate_hz"], c["name"])
        if c["kind"] not in ("source", "mux"):
            raise Fail("CLOCK_KIND", c["name"])
        for flag in ("glitch_free", "critical", "frozen"):
            if not isinstance(c[flag], bool):
                raise Fail("CLOCK_FLAG", f"{c['name']}.{flag}")
        if not isinstance(c["parents"], list) or not all(
                isinstance(p, str) and p for p in c["parents"]):
            raise Fail("PARENTS_INVALID", c["name"])
        if len(set(c["parents"])) != len(c["parents"]):
            raise Fail("PARENT_DUPLICATE", c["name"])
        if c["name"] in c["parents"]:
            raise Fail("PARENT_SELF", c["name"])
        for field in ("codes", "reserved_codes"):
            if not isinstance(c[field], list) or not all(
                    _is_int(x) and x >= 0 for x in c[field]):
                raise Fail("CODES_INVALID", f"{c['name']}.{field}")
    if len(set(names)) != len(names):
        raise Fail("CLOCK_DUPLICATE")
    by_name = {c["name"]: c for c in clocks}
    for c in clocks:
        for p in c["parents"]:
            if p not in by_name:
                raise Fail("PARENT_UNKNOWN", f"{c['name']}->{p}")
    for c in clocks:
        _check_mux_shape(c)
    return by_name


def _check_mux_shape(c):
    n = len(c["parents"])
    if c["kind"] == "source":
        if n or c["codes"] or c["reserved_codes"]:
            raise Fail("SOURCE_WITH_PARENTS", c["name"])
        if c["selector_width"] is not None or c["parent"] is not None:
            raise Fail("SOURCE_SELECTOR", c["name"])
        return
    if n < 2:
        raise Fail("MUX_SINGLE_PARENT", c["name"])
    width = c["selector_width"]
    if not _is_int(width) or width < 1:
        raise Fail("SELECTOR_WIDTH", c["name"])
    if width < math.ceil(math.log2(n)) or (1 << width) < n:
        raise Fail("SELECTOR_WIDTH", c["name"])
    if len(c["codes"]) != n:
        raise Fail("CODES_LENGTH", c["name"])
    if len(set(c["codes"])) != n:
        raise Fail("CODE_DUPLICATE", c["name"])
    if set(c["codes"]) & set(c["reserved_codes"]):
        raise Fail("CODE_RESERVED_OVERLAP", c["name"])
    # Codes + reserved must partition the whole selector space: an
    # undeclared code is an undocumented mux position (fail-closed).
    if set(c["codes"]) | set(c["reserved_codes"]) != set(range(1 << width)):
        raise Fail("CODE_SPACE_NOT_PARTITIONED", c["name"])
    if c["parent"] not in c["parents"]:
        raise Fail("SELECTED_NOT_IN_PARENTS", c["name"])


def _check_topology(b, by_name, parents_map, when):
    cycle = find_cycle(parents_map)
    if cycle:
        raise Fail("PARENT_CYCLE", f"{when}:{'->'.join(cycle)}")
    if when == "initial":
        # An option pointing at an option-graph descendant would close
        # a cycle the moment it is selected: invalid design outright.
        for c in b["clocks"]:
            desc = descendants(c["name"], b["clocks"])
            for p in c["parents"]:
                if p in desc:
                    raise Fail("PARENT_DESCENDANT_OPTION", f"{c['name']}->{p}")
    for name, d in depths(parents_map).items():
        if d > b["limits"]["max_depth"]:
            raise Fail("DEPTH_EXCEEDED", f"{when}:{name}={d}")
    for name, f in fanouts(parents_map).items():
        if f > b["limits"]["max_fanout"]:
            raise Fail("FANOUT_EXCEEDED", f"{when}:{name}={f}")
    for c in b["clocks"]:
        chain = chain_to_source(c["name"], parents_map)
        if by_name[chain[-1]]["kind"] != "source":
            raise Fail("CHAIN_NOT_SOURCE", f"{when}:{c['name']}")
        if c["critical"]:
            # Criticality must be preserved up the whole selected
            # chain, not just the immediate parent.
            for node in chain[1:]:
                if not by_name[node]["critical"]:
                    raise Fail("CRITICAL_PARENT", f"{when}:{c['name']}->{node}")


def _snapshot(b, by_name, parents_map, frozen, key):
    snap = b[key]
    _exact(snap, {"selections", "frozen"}, key)
    if snap["selections"] != parents_map or snap["frozen"] != frozen:
        raise Fail("SNAPSHOT_MISMATCH", key)


def _check_ops(b, by_name, parents_map, frozen):
    if not isinstance(b["ops"], list):
        raise Fail("OPS_INVALID")
    last_t = None
    for op in b["ops"]:
        if not isinstance(op, dict) or "op" not in op:
            raise Fail("OP_INVALID")
        kind = op["op"]
        keys = ({"op", "t_us", "clock", "parent", "rate_hz"}
                if kind == "select_parent" else {"op", "t_us", "clock"})
        if kind not in ("select_parent", "freeze", "unfreeze"):
            raise Fail("OP_UNKNOWN", str(kind))
        _exact(op, keys, "op")
        if not _is_int(op["t_us"]) or op["t_us"] < 0:
            raise Fail("OP_TIME_INVALID")
        if last_t is not None and op["t_us"] < last_t:
            raise Fail("TIME_REGRESSION")
        last_t = op["t_us"]
        clock = by_name.get(op["clock"]) if isinstance(op["clock"], str) else None
        if clock is None:
            raise Fail("OP_CLOCK_UNKNOWN", str(op["clock"]))
        if kind == "freeze":
            if frozen[op["clock"]]:
                raise Fail("FREEZE_NOOP", op["clock"])
            frozen[op["clock"]] = True
            continue
        if kind == "unfreeze":
            if not frozen[op["clock"]]:
                raise Fail("UNFREEZE_NOT_FROZEN", op["clock"])
            frozen[op["clock"]] = False
            continue
        _rate_null(op["rate_hz"], op["clock"])
        if clock["kind"] != "mux":
            raise Fail("SELECT_ON_SOURCE", op["clock"])
        if op["parent"] not in clock["parents"]:
            raise Fail("SELECT_PARENT_NOT_OPTION", op["clock"])
        if parents_map[op["clock"]] == op["parent"]:
            raise Fail("SELECT_NOOP", op["clock"])
        if frozen[op["clock"]]:
            raise Fail("SELECT_WHILE_FROZEN", op["clock"])
        if clock["critical"] and not by_name[op["parent"]]["critical"]:
            raise Fail("CRITICAL_PARENT", op["clock"])
        if clock["critical"] and not clock["glitch_free"]:
            raise Fail("GLITCH_CRITICAL_SELECT", op["clock"])
        parents_map[op["clock"]] = op["parent"]
        _check_topology(b, by_name, parents_map, "op")


def check(bundle):
    """Return verdict dict; never raises on malformed input."""
    result = {"verdict": "FAIL", "errors": [], "chain_head": None,
              "head_pinned": False, "gate_real_closed": False,
              "authorizes": False, "authorizes_flip": False,
              "nao_flashable": True, "hw_percent": 0,
              "blocking_criteria": list(BLOCKING)}
    try:
        if not isinstance(bundle, dict):
            raise Fail("SCHEMA_KEYS", "bundle")
        _exact(bundle, TOP_KEYS, "bundle")
        _check_claims(bundle)
        by_name = _check_clocks(bundle)
        parents_map = {c["name"]: c["parent"] for c in bundle["clocks"]}
        frozen = {c["name"]: c["frozen"] for c in bundle["clocks"]}
        _check_topology(bundle, by_name, parents_map, "initial")
        _snapshot(bundle, by_name, parents_map, frozen, "initial")
        _check_ops(bundle, by_name, parents_map, frozen)
        _snapshot(bundle, by_name, parents_map, frozen, "final")
        head = chain_head(bundle)
        result["chain_head"] = head
        if bundle["expect_head"] is not None:
            if bundle["expect_head"] != head:
                raise Fail("ANCHOR_MISMATCH")
            result["head_pinned"] = True
            result["blocking_criteria"] = BLOCKING[1:]
        result["verdict"] = "OFFLINE_PASS_GATE_OPEN"
    except Fail as exc:
        result["errors"] = [{"code": exc.code, "detail": exc.detail}]
        if isinstance(bundle, dict) and set(bundle) == TOP_KEYS:
            try:
                result["chain_head"] = chain_head(bundle)
            except (TypeError, ValueError):
                pass
    except Exception as exc:  # fail-closed on anything unexpected
        result["errors"] = [{"code": "INTERNAL_FAIL_CLOSED",
                             "detail": type(exc).__name__}]
    return result


def main(argv):
    expect = None
    args = [a for a in argv[1:] if not a.startswith("--expect-head=")]
    for a in argv[1:]:
        if a.startswith("--expect-head="):
            expect = a.split("=", 1)[1]
    if len(args) != 1:
        print(json.dumps({"verdict": "FAIL",
                          "errors": [{"code": "USAGE"}]}))
        return 2
    with open(args[0], encoding="utf-8") as fh:
        bundle = json.load(fh)
    if expect is not None and isinstance(bundle, dict):
        bundle["expect_head"] = expect
    result = check(bundle)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["verdict"] == "OFFLINE_PASS_GATE_OPEN" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
