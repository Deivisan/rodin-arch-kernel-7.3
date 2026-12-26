#!/usr/bin/env python3
"""w6-73-clk6: OF clock specifiers + assigned-clocks defaults (offline).

Modelo declarado/sintetico, NAO-FLASHABLE, HW=0%. Nao le /sys, nao boota,
nao toca hardware. Eixo distinto das lanes clk anteriores: resolucao de
specifier por provider (#clock-cells 0/1), probe adiado enquanto provider
nao registrado, e aplicacao sequencial de assigned-clocks/-parents/-rates
(arrays paralelos, null/0 = skip) com rollback em ordem reversa quando um
passo falha. authorizes=false sempre; veredito maximo OFFLINE_PASS_GATE_OPEN.
"""
import argparse
import copy
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

TOP_KEYS = {"lane", "version", "flashable", "hw_percent", "qemu", "gate",
            "providers", "clocks", "nodes", "ops", "initial", "final",
            "expect_head"}
PROVIDER_KEYS = {"id", "cells", "critical", "clocks"}
CLOCK_KEYS = {"id", "provider", "parent", "parents_allowed", "dividers",
              "divider", "rate_hz", "rate_min_hz", "rate_max_hz",
              "adjustable", "rate_step_hz", "critical", "enabled"}
NODE_KEYS = {"id", "clocks", "assigned_clocks", "assigned_parents",
             "assigned_rates"}
NODE_CLOCK_KEYS = {"name", "spec"}
SPEC_KEYS = {"provider", "cells"}
SNAP_KEYS = {"parents", "dividers", "rates", "registered", "probed"}
OPS = {
    "register_provider": {"t_us", "op", "provider"},
    "unregister_provider": {"t_us", "op", "provider"},
    "probe_node": {"t_us", "op", "node", "expect"},
    "release_node": {"t_us", "op", "node"},
    "lookup": {"t_us", "op", "node", "name", "expect_clock"},
}


class Fail(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code = code
        self.detail = detail


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_bool(v):
    return isinstance(v, bool)


def is_id(v):
    return isinstance(v, str) and bool(v) and all(
        c.islower() or c.isdigit() or c == "_" for c in v)


def exact(obj, keys, what):
    if not isinstance(obj, dict) or set(obj) != keys:
        raise Fail("SCHEMA", f"{what}: chaves exatas {sorted(keys)}")


def chain_head(bundle):
    body = {k: v for k, v in bundle.items() if k != "expect_head"}
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False).encode()
    return hashlib.sha256(canon).hexdigest()


def validate_spec(spec, providers, what):
    exact(spec, SPEC_KEYS, what)
    if not is_id(spec["provider"]):
        raise Fail("SCHEMA", f"{what}.provider")
    if spec["provider"] not in providers:
        raise Fail("UNKNOWN_PROVIDER", spec["provider"])
    cells = spec["cells"]
    if not isinstance(cells, list) or len(cells) > 1 or \
            any(not is_int(c) or c < 0 for c in cells):
        raise Fail("SCHEMA", f"{what}.cells")


def validate(bundle):
    if not isinstance(bundle, dict):
        raise Fail("SCHEMA", "bundle nao-objeto")
    keys = set(bundle)
    if keys - TOP_KEYS or (TOP_KEYS - {"expect_head"}) - keys:
        raise Fail("SCHEMA", "chaves do bundle")
    if bundle["lane"] != "w6-73-clk6" or bundle["version"] != 1:
        raise Fail("SCHEMA", "lane/version")
    if not is_bool(bundle["flashable"]) or not is_int(bundle["hw_percent"]):
        raise Fail("SCHEMA", "flashable/hw_percent")
    exact(bundle["qemu"], {"declared", "executed", "timeout_s"}, "qemu")
    q = bundle["qemu"]
    if not is_bool(q["declared"]) or not is_bool(q["executed"]) or \
            not is_int(q["timeout_s"]):
        raise Fail("SCHEMA", "qemu tipos")
    exact(bundle["gate"], {"gate_real_closed", "authorizes",
                           "authorizes_flip"}, "gate")
    if any(not is_bool(v) for v in bundle["gate"].values()):
        raise Fail("SCHEMA", "gate tipos")
    if "expect_head" in bundle and not (
            isinstance(bundle["expect_head"], str)
            and len(bundle["expect_head"]) == 64
            and all(c in "0123456789abcdef" for c in bundle["expect_head"])):
        raise Fail("SCHEMA", "expect_head")

    providers = {}
    if not isinstance(bundle["providers"], list) or not bundle["providers"]:
        raise Fail("SCHEMA", "providers")
    for p in bundle["providers"]:
        exact(p, PROVIDER_KEYS, "provider")
        if not is_id(p["id"]) or p["id"] in providers:
            raise Fail("SCHEMA", "provider id")
        if p["cells"] not in (0, 1) or isinstance(p["cells"], bool):
            raise Fail("SCHEMA", "provider cells")
        if not is_bool(p["critical"]):
            raise Fail("SCHEMA", "provider critical")
        if not isinstance(p["clocks"], list) or not p["clocks"] or \
                any(not is_id(c) for c in p["clocks"]) or \
                len(set(p["clocks"])) != len(p["clocks"]):
            raise Fail("SCHEMA", "provider clocks")
        if p["cells"] == 0 and len(p["clocks"]) != 1:
            raise Fail("SCHEMA", "cells=0 exige exatamente 1 clock")
        providers[p["id"]] = p

    clocks = {}
    if not isinstance(bundle["clocks"], list) or not bundle["clocks"]:
        raise Fail("SCHEMA", "clocks")
    for c in bundle["clocks"]:
        exact(c, CLOCK_KEYS, "clock")
        if not is_id(c["id"]) or c["id"] in clocks:
            raise Fail("SCHEMA", "clock id")
        if c["provider"] not in providers:
            raise Fail("UNKNOWN_PROVIDER", str(c["provider"]))
        if c["parent"] is not None and not is_id(c["parent"]):
            raise Fail("SCHEMA", "clock parent")
        pa = c["parents_allowed"]
        if not isinstance(pa, list) or any(not is_id(x) for x in pa) or \
                len(set(pa)) != len(pa) or c["id"] in pa:
            raise Fail("SCHEMA", "parents_allowed")
        if c["parent"] is None and pa:
            raise Fail("SCHEMA", "source com parents_allowed")
        if c["parent"] is not None and c["parent"] not in pa:
            raise Fail("SCHEMA", "parent inicial fora de parents_allowed")
        divs = c["dividers"]
        if not isinstance(divs, list) or not divs or \
                any(not is_int(d) or d <= 0 for d in divs) or \
                divs != sorted(set(divs)):
            raise Fail("SCHEMA", "dividers")
        if not is_int(c["divider"]) or c["divider"] not in divs:
            raise Fail("SCHEMA", "divider")
        for k in ("rate_hz", "rate_min_hz", "rate_max_hz", "rate_step_hz"):
            if not is_int(c[k]) or c[k] < 0:
                raise Fail("SCHEMA", f"clock {k}")
        if not (0 < c["rate_min_hz"] <= c["rate_hz"] <= c["rate_max_hz"]):
            raise Fail("SCHEMA", "faixa de rate inicial")
        if not is_bool(c["adjustable"]) or not is_bool(c["critical"]) or \
                not is_bool(c["enabled"]):
            raise Fail("SCHEMA", "clock flags")
        if c["adjustable"] and (c["parent"] is not None
                                or c["rate_step_hz"] <= 0):
            raise Fail("SCHEMA", "adjustable so em source com step")
        if not c["adjustable"] and c["rate_step_hz"] != 0:
            raise Fail("SCHEMA", "rate_step sem adjustable")
        if c["critical"] and not c["enabled"]:
            raise Fail("SCHEMA", "critico desligado")
        clocks[c["id"]] = c
    # provider <-> clock bidirecional, sem clock orfao/duplicado
    listed = [cid for p in providers.values() for cid in p["clocks"]]
    if sorted(listed) != sorted(clocks):
        raise Fail("SCHEMA", "provider.clocks != clocks")
    for cid, c in clocks.items():
        if cid not in providers[c["provider"]]["clocks"]:
            raise Fail("SCHEMA", "clock fora do provider declarado")
        for ref in ([c["parent"]] if c["parent"] else []) + \
                c["parents_allowed"]:
            if ref not in clocks:
                raise Fail("SCHEMA", f"referencia {ref}")
    # grafo inicial aciclico + rate inicial = pai/divider (source: declarada)
    for cid in clocks:
        seen, cur = set(), cid
        while cur is not None:
            if cur in seen:
                raise Fail("SCHEMA", "ciclo inicial")
            seen.add(cur)
            cur = clocks[cur]["parent"]
    state = initial_state(clocks)
    for cid, c in clocks.items():
        if rate_of(state, clocks, cid) != c["rate_hz"]:
            raise Fail("SCHEMA", f"rate inicial incoerente {cid}")

    nodes = {}
    if not isinstance(bundle["nodes"], list) or not bundle["nodes"]:
        raise Fail("SCHEMA", "nodes")
    for n in bundle["nodes"]:
        exact(n, NODE_KEYS, "node")
        if not is_id(n["id"]) or n["id"] in nodes:
            raise Fail("SCHEMA", "node id")
        if not isinstance(n["clocks"], list) or not n["clocks"]:
            raise Fail("SCHEMA", "node clocks")
        names = []
        for nc in n["clocks"]:
            exact(nc, NODE_CLOCK_KEYS, "node clock")
            if not is_id(nc["name"]):
                raise Fail("SCHEMA", "node clock name")
            names.append(nc["name"])
            validate_spec(nc["spec"], providers, "node clock spec")
        if len(set(names)) != len(names):
            raise Fail("SCHEMA", "nome de clock duplicado no node")
        ac, ap, ar = (n["assigned_clocks"], n["assigned_parents"],
                      n["assigned_rates"])
        if not isinstance(ac, list) or not isinstance(ap, list) or \
                not isinstance(ar, list):
            raise Fail("SCHEMA", "assigned arrays")
        if len(ap) > len(ac) or len(ar) > len(ac):
            raise Fail("ASSIGNED_LENGTH", n["id"])
        for spec in ac:
            validate_spec(spec, providers, "assigned_clocks")
        for spec in ap:
            if spec is not None:
                validate_spec(spec, providers, "assigned_parents")
        if any(not is_int(r) or r < 0 for r in ar):
            raise Fail("SCHEMA", "assigned_rates")
        nodes[n["id"]] = n

    if not isinstance(bundle["ops"], list) or not bundle["ops"]:
        raise Fail("SCHEMA", "ops")
    for op in bundle["ops"]:
        if not isinstance(op, dict) or op.get("op") not in OPS:
            raise Fail("SCHEMA", "op desconhecida")
        exact(op, OPS[op["op"]], "op")
        if not is_int(op["t_us"]) or op["t_us"] < 0:
            raise Fail("SCHEMA", "t_us")
        if op["op"] in ("register_provider", "unregister_provider") and \
                op["provider"] not in providers:
            raise Fail("UNKNOWN_PROVIDER", str(op["provider"]))
        if op["op"] in ("probe_node", "release_node", "lookup") and \
                op["node"] not in nodes:
            raise Fail("SCHEMA", "node desconhecido")
        if op["op"] == "probe_node" and \
                op["expect"] not in ("ok", "deferred", "failed"):
            raise Fail("SCHEMA", "probe expect")
        if op["op"] == "lookup" and (not is_id(op["name"])
                                     or not is_id(op["expect_clock"])):
            raise Fail("SCHEMA", "lookup campos")
    for snap_name in ("initial", "final"):
        snap = bundle[snap_name]
        exact(snap, SNAP_KEYS, snap_name)
        for k in ("parents", "dividers", "rates"):
            if not isinstance(snap[k], dict) or set(snap[k]) != set(clocks):
                raise Fail("SCHEMA", f"{snap_name}.{k} cobertura")
        if any(v is not None and not is_id(v)
               for v in snap["parents"].values()):
            raise Fail("SCHEMA", f"{snap_name}.parents")
        if any(not is_int(v) or v <= 0 for v in snap["dividers"].values()):
            raise Fail("SCHEMA", f"{snap_name}.dividers")
        if any(not is_int(v) or v <= 0 for v in snap["rates"].values()):
            raise Fail("SCHEMA", f"{snap_name}.rates")
        for k, universe in (("registered", providers), ("probed", nodes)):
            if not isinstance(snap[k], list) or \
                    any(not is_id(v) or v not in universe for v in snap[k]) or \
                    len(set(snap[k])) != len(snap[k]):
                raise Fail("SCHEMA", f"{snap_name}.{k}")
    return providers, clocks, nodes


def initial_state(clocks):
    return {
        "parent": {cid: c["parent"] for cid, c in clocks.items()},
        "divider": {cid: c["divider"] for cid, c in clocks.items()},
        "source_rate": {cid: c["rate_hz"] for cid, c in clocks.items()
                        if c["parent"] is None},
        "registered": set(),
        "probed": set(),
    }


def rate_of(state, clocks, cid):
    parent = state["parent"][cid]
    if parent is None:
        return Fraction(state["source_rate"][cid])
    return rate_of(state, clocks, parent) / state["divider"][cid]


def descendants(state, clocks, cid):
    out = []
    for other in clocks:
        cur = state["parent"][other]
        while cur is not None:
            if cur == cid:
                out.append(other)
                break
            cur = state["parent"][cur]
    return out


def snapshot(state, clocks):
    rates = {}
    for cid in clocks:
        r = rate_of(state, clocks, cid)
        rates[cid] = int(r) if r.denominator == 1 else f"{r.numerator}/{r.denominator}"
    return {
        "parents": dict(state["parent"]),
        "dividers": dict(state["divider"]),
        "rates": rates,
        "registered": sorted(state["registered"]),
        "probed": sorted(state["probed"]),
    }


def resolve(spec, providers, state):
    """Specifier -> clock id. Provider nao registrado = deferred (None);
    arity/indice so sao conferidos depois do registro, como no xlate."""
    prov = providers[spec["provider"]]
    if spec["provider"] not in state["registered"]:
        return None
    if len(spec["cells"]) != prov["cells"]:
        raise Fail("SPECIFIER_CELLS", spec["provider"])
    idx = spec["cells"][0] if prov["cells"] == 1 else 0
    if idx >= len(prov["clocks"]):
        raise Fail("SPECIFIER_INDEX", f"{spec['provider']}[{idx}]")
    return prov["clocks"][idx]


def apply_assigned(state, clocks, providers, node, resolved_clocks):
    """Aplica entries em ordem (parent antes de rate em cada entry).
    Retorna 'deferred' sem efeito, ou levanta Fail apos rollback total."""
    # deferred: qualquer provider de assigned/parent ainda nao registrado
    specs = list(node["assigned_clocks"]) + \
        [s for s in node["assigned_parents"] if s is not None]
    if any(s["provider"] not in state["registered"] for s in specs):
        return "deferred"
    targets = [resolve(s, providers, state)
               for s in node["assigned_clocks"]]
    for t in targets:
        if t not in resolved_clocks:
            raise Fail("ASSIGNED_NOT_IN_CLOCKS", t)
    saved = copy.deepcopy(state)
    try:
        for i, target in enumerate(targets):
            parent_spec = node["assigned_parents"][i] \
                if i < len(node["assigned_parents"]) else None
            rate = node["assigned_rates"][i] \
                if i < len(node["assigned_rates"]) else 0
            if parent_spec is not None:
                new_parent = resolve(parent_spec, providers, state)
                if new_parent == state["parent"][target]:
                    raise Fail("ASSIGNED_PARENT_NOOP", target)
                if new_parent not in clocks[target]["parents_allowed"]:
                    raise Fail("ASSIGNED_PARENT_NOT_ALLOWED",
                               f"{target}->{new_parent}")
                # ciclo: new_parent nao pode descender do alvo
                cur = new_parent
                while cur is not None:
                    if cur == target:
                        raise Fail("ASSIGNED_PARENT_CYCLE", target)
                    cur = state["parent"][cur]
                if clocks[target]["enabled"] or any(
                        clocks[d]["enabled"]
                        for d in descendants(state, clocks, target)):
                    raise Fail("ASSIGNED_WHILE_ENABLED", target)
                state["parent"][target] = new_parent
                check_affected_rates_only(state, clocks, target)
            if rate:
                if rate == rate_of(state, clocks, target):
                    raise Fail("ASSIGNED_RATE_NOOP", target)
                if clocks[target]["enabled"] or any(
                        clocks[d]["enabled"]
                        for d in descendants(state, clocks, target)):
                    raise Fail("ASSIGNED_WHILE_ENABLED", target)
                parent = state["parent"][target]
                if parent is None:
                    if not clocks[target]["adjustable"] or \
                            rate % clocks[target]["rate_step_hz"]:
                        raise Fail("ASSIGNED_RATE_UNACHIEVABLE", target)
                    state["source_rate"][target] = rate
                else:
                    parent_rate = rate_of(state, clocks, parent)
                    div = next((d for d in clocks[target]["dividers"]
                                if parent_rate / d == rate), None)
                    if div is None:
                        raise Fail("ASSIGNED_RATE_UNACHIEVABLE", target)
                    state["divider"][target] = div
                check_affected_rates_only(state, clocks, target)
    except Fail:
        # rollback total (ordem reversa equivalente: estado salvo)
        state.clear()
        state.update(saved)
        raise
    return "ok"


def check_affected_rates_only(state, clocks, cid):
    for other in [cid] + descendants(state, clocks, cid):
        r = rate_of(state, clocks, other)
        if r.denominator != 1 or not (
                clocks[other]["rate_min_hz"] <= r
                <= clocks[other]["rate_max_hz"]):
            raise Fail("ASSIGNED_RATE_RANGE", other)


def simulate(bundle, providers, clocks, nodes):
    state = initial_state(clocks)
    if snapshot(state, clocks) != bundle["initial"]:
        raise Fail("INITIAL_SNAPSHOT")
    last_t = None
    for op in bundle["ops"]:
        if last_t is not None and op["t_us"] < last_t:
            raise Fail("TIME_REGRESSION")
        last_t = op["t_us"]
        kind = op["op"]
        if kind == "register_provider":
            if op["provider"] in state["registered"]:
                raise Fail("DUPLICATE_REGISTER", op["provider"])
            state["registered"].add(op["provider"])
        elif kind == "unregister_provider":
            if op["provider"] not in state["registered"]:
                raise Fail("UNREGISTER_NOT_REGISTERED", op["provider"])
            for nid in state["probed"]:
                specs = [nc["spec"] for nc in nodes[nid]["clocks"]]
                if any(s["provider"] == op["provider"] for s in specs):
                    raise Fail("UNREGISTER_IN_USE", op["provider"])
            state["registered"].discard(op["provider"])
        elif kind == "release_node":
            if op["node"] not in state["probed"]:
                raise Fail("RELEASE_NOT_PROBED", op["node"])
            state["probed"].discard(op["node"])
        elif kind == "lookup":
            if op["node"] not in state["probed"]:
                raise Fail("LOOKUP_NOT_PROBED", op["node"])
            node = nodes[op["node"]]
            match = [nc for nc in node["clocks"] if nc["name"] == op["name"]]
            if not match:
                raise Fail("LOOKUP_UNKNOWN_NAME", op["name"])
            got = resolve(match[0]["spec"], providers, state)
            if got != op["expect_clock"]:
                raise Fail("LOOKUP_MISMATCH", f"{got}!={op['expect_clock']}")
        elif kind == "probe_node":
            node = nodes[op["node"]]
            if op["node"] in state["probed"]:
                raise Fail("PROBE_ALREADY_PROBED", op["node"])
            # deferred mascara specifier invalido ate o provider registrar
            if any(nc["spec"]["provider"] not in state["registered"]
                   for nc in node["clocks"]):
                outcome, reason = "deferred", None
            else:
                try:
                    resolved = [resolve(nc["spec"], providers, state)
                                for nc in node["clocks"]]
                    outcome = apply_assigned(state, clocks, providers,
                                             node, resolved)
                    reason = None
                except Fail as exc:
                    outcome, reason = "failed", exc
            if outcome != op["expect"]:
                if reason is not None and op["expect"] == "ok":
                    raise reason
                raise Fail("PROBE_EXPECT_MISMATCH",
                           f"{outcome}!={op['expect']}")
            if outcome == "ok":
                state["probed"].add(op["node"])
    if snapshot(state, clocks) != bundle["final"]:
        raise Fail("FINAL_SNAPSHOT")
    critical_providers = {pid for pid, p in providers.items() if p["critical"]}
    if state["probed"] or state["registered"] != critical_providers:
        raise Fail("FINAL_NOT_QUIESCENT")
    return state


def check(bundle, expect_head=None):
    head = None
    errors = []
    pinned = False
    try:
        if not isinstance(bundle, dict):
            raise Fail("SCHEMA", "bundle nao-objeto")
        head = chain_head(bundle)
        providers, clocks, nodes = validate(bundle)
        if bundle["flashable"] or bundle["hw_percent"] != 0 or \
                bundle["gate"]["gate_real_closed"] or \
                bundle["gate"]["authorizes"] or \
                bundle["gate"]["authorizes_flip"]:
            raise Fail("GATE_CLAIM")
        if bundle["qemu"]["executed"]:
            raise Fail("QEMU_EXECUTED")
        if not bundle["qemu"]["declared"] or \
                not (0 < bundle["qemu"]["timeout_s"] <= 60):
            raise Fail("QEMU_TIMEOUT")
        simulate(bundle, providers, clocks, nodes)
        anchor = expect_head or bundle.get("expect_head")
        if anchor is not None:
            if anchor != head:
                raise Fail("ANCHOR_MISMATCH")
            pinned = True
    except Fail as exc:
        errors = [{"code": exc.code, "detail": exc.detail}]
    blocking = ([] if pinned else ["external_anchor"]) + [
        "real_of_assigned_capture",
        "hw_boot_one_block_rollback",
        "deivison_explicit_ok",
    ]
    return {
        "lane": "w6-73-clk6",
        "verdict": "OFFLINE_PASS_GATE_OPEN" if not errors else "FAIL",
        "errors": errors,
        "chain_head": head,
        "head_pinned": pinned,
        "blocking_criteria": blocking,
        "flashable": False,
        "hw_percent": 0,
        "gate_real_closed": False,
        "authorizes": False,
        "authorizes_flip": False,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("bundle")
    ap.add_argument("--expect-head")
    args = ap.parse_args(argv)
    bundle = json.loads(Path(args.bundle).read_text())
    result = check(bundle, expect_head=args.expect_head)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if not result["errors"] else 1


if __name__ == "__main__":
    sys.exit(main())
