#!/usr/bin/env python3
"""w1-73-clk: checker offline do modelo de registradores topckgen (mt6899).

NAO-FLASHABLE, HW=0%. Modelo declarado/sintetico de mux+divider+gate
(CLK_CFG) com handshake de update (busy/poll). Nao le /sys, nao boota,
nao toca hardware/UFS/rodin, nao e captura de DTS/HW.
Fail-closed: schema estrito (chaves exatas, bool nao e int, sem vazio/
negativo), op reprovada nao e aplicada, checks finais so com sequencia
limpa (sem cascata: fixture fail = 1 defeito = 1 erro).
"""
import argparse
import hashlib
import json
import sys
from fractions import Fraction

SCHEMA = "w1-73-clk/topckgen-v1"
BLOCKING = ["external_anchor", "real_topckgen_capture",
            "hw_boot_one_block_rollback", "deivison_explicit_ok"]
TOP_KEYS = {"schema", "nao_flashable", "hw_percent", "gate_real_closed",
            "authorizes_flip", "qemu", "sources", "muxes", "consumers",
            "initial_cfg_words", "final_cfg_words", "ops", "expect_head"}
SRC_KEYS = {"id", "rate_hz", "critical", "initial_on"}
MUX_KEYS = {"id", "parents", "parent", "divider", "div_min", "div_max",
            "glitch_free", "update_us", "cfg", "rate_min_hz",
            "rate_max_hz", "critical", "initial_gate_on"}
CFG_KEYS = {"mux_shift", "mux_width", "div_shift", "div_width", "gate_bit"}
CONS_KEYS = {"id", "clock"}
QEMU_KEYS = {"declared", "executed", "timeout_s"}
OP_KEYS = {
    "enable_source": {"t_us", "op", "source"},
    "disable_source": {"t_us", "op", "source"},
    "gate_on": {"t_us", "op", "clock"},
    "gate_off": {"t_us", "op", "clock"},
    "set_mux": {"t_us", "op", "clock", "parent"},
    "set_div": {"t_us", "op", "clock", "divider"},
    "set_cfg": {"t_us", "op", "clock", "parent", "divider"},
    "poll_update": {"t_us", "op", "clock"},
    "consumer_start": {"t_us", "op", "consumer"},
    "consumer_stop": {"t_us", "op", "consumer"},
}


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_str(v):
    return isinstance(v, str) and bool(v.strip())


def chain_head(doc):
    canon = {k: v for k, v in doc.items() if k != "expect_head"}
    blob = json.dumps(canon, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode()
    return hashlib.sha256(blob).hexdigest()


def cfg_word(mux, parent, divider, gate_on):
    c = mux["cfg"]
    return ((mux["parents"].index(parent) << c["mux_shift"])
            | ((divider - 1) << c["div_shift"])
            | ((1 if gate_on else 0) << c["gate_bit"]))


def _structural(doc):
    """Retorna (erros, sources, muxes, consumers) indexados por id."""
    err = []

    def bad(code, msg):
        err.append(f"{code}: {msg}")

    if not isinstance(doc, dict):
        return ["SCHEMA: documento nao e objeto"], {}, {}, {}
    extra = set(doc) - TOP_KEYS
    missing = (TOP_KEYS - {"expect_head"}) - set(doc)
    if extra or missing:
        bad("SCHEMA", f"chaves extra={sorted(extra)} faltando={sorted(missing)}")
        return err, {}, {}, {}
    if doc["schema"] != SCHEMA:
        bad("SCHEMA", f"schema != {SCHEMA}")
    if doc["nao_flashable"] is not True or doc["hw_percent"] != 0 \
            or not is_int(doc["hw_percent"]):
        bad("CLAIM", "nao_flashable/hw_percent devem ser true/0")
    if doc["gate_real_closed"] is not False \
            or doc["authorizes_flip"] is not False:
        bad("CLAIM", "gate_real_closed/authorizes_flip devem ser false")
    q = doc["qemu"]
    if not isinstance(q, dict) or set(q) != QEMU_KEYS \
            or q.get("declared") is not True or q.get("executed") is not False \
            or not is_int(q.get("timeout_s")) \
            or not 1 <= q.get("timeout_s", 0) <= 60:
        bad("QEMU", "qemu deve ser declarado, nao executado, timeout 1..60s")
    if "expect_head" in doc:
        h = doc["expect_head"]
        if not is_str(h) or len(h) != 64 \
                or any(c not in "0123456789abcdef" for c in h):
            bad("ANCHOR_FORMAT", "expect_head deve ser sha256 hex minusculo")

    sources, muxes, consumers = {}, {}, {}
    for kind, items, keys, store in (
            ("source", doc["sources"], SRC_KEYS, sources),
            ("mux", doc["muxes"], MUX_KEYS, muxes),
            ("consumer", doc["consumers"], CONS_KEYS, consumers)):
        if not isinstance(items, list) or not items:
            bad("SCHEMA", f"{kind}s deve ser lista nao vazia")
            continue
        for it in items:
            if not isinstance(it, dict) or set(it) != keys \
                    or not is_str(it.get("id")):
                bad("SCHEMA", f"{kind} com chaves/id invalidos: {it!r}")
                continue
            if it["id"] in sources or it["id"] in muxes \
                    or it["id"] in consumers:
                bad("DUPLICATE_ID", it["id"])
                continue
            store[it["id"]] = it
    if err:
        return err, sources, muxes, consumers

    for s in sources.values():
        if not is_int(s["rate_hz"]) or s["rate_hz"] <= 0 \
                or not isinstance(s["critical"], bool) \
                or not isinstance(s["initial_on"], bool):
            bad("SCHEMA", f"source invalida {s['id']}")
        if s["critical"] and not s["initial_on"]:
            bad("SCHEMA", f"source critica comeca desligada {s['id']}")
    for m in muxes.values():
        c = m["cfg"]
        ok = (isinstance(m["parents"], list) and m["parents"]
              and all(is_str(p) for p in m["parents"])
              and len(set(m["parents"])) == len(m["parents"])
              and m["parent"] in m["parents"]
              and all(is_int(m[k]) for k in
                      ("divider", "div_min", "div_max", "update_us",
                       "rate_min_hz", "rate_max_hz"))
              and 1 <= m["div_min"] <= m["divider"] <= m["div_max"] <= 1024
              and m["update_us"] > 0
              and 0 < m["rate_min_hz"] <= m["rate_max_hz"]
              and isinstance(m["glitch_free"], bool)
              and isinstance(m["critical"], bool)
              and isinstance(m["initial_gate_on"], bool)
              and isinstance(c, dict) and set(c) == CFG_KEYS
              and all(is_int(c[k]) for k in CFG_KEYS))
        if not ok:
            bad("SCHEMA", f"mux invalido {m['id']}")
            continue
        for p in m["parents"]:
            if p not in sources and p not in muxes:
                bad("UNKNOWN_PARENT", f"{m['id']}->{p}")
        fields = [(c["mux_shift"], c["mux_width"]),
                  (c["div_shift"], c["div_width"]), (c["gate_bit"], 1)]
        bits = []
        for shift, width in fields:
            if shift < 0 or width <= 0 or shift + width > 32:
                bad("CFG_LAYOUT", f"{m['id']} campo fora de 32 bits")
            bits += list(range(shift, shift + width))
        if len(bits) != len(set(bits)):
            bad("CFG_LAYOUT", f"{m['id']} campos de cfg sobrepostos")
        if len(m["parents"]) > (1 << c["mux_width"]):
            bad("CFG_LAYOUT", f"{m['id']} mux_width nao codifica parents")
        if m["div_max"] > (1 << c["div_width"]):
            bad("CFG_LAYOUT", f"{m['id']} div_width nao codifica div_max")
        if m["critical"] and not m["initial_gate_on"]:
            bad("SCHEMA", f"mux critico comeca com gate off {m['id']}")
    for cons in consumers.values():
        if cons["clock"] not in muxes:
            bad("UNKNOWN_CLOCK", f"{cons['id']}->{cons['clock']}")
    # grafo de parents permitidos tem de ser aciclico (mux->mux)
    visiting, done = set(), set()

    def visit(mid):
        if mid in done:
            return
        if mid in visiting:
            bad("PARENT_CYCLE", mid)
            return
        visiting.add(mid)
        for p in muxes[mid]["parents"]:
            if p in muxes:
                visit(p)
        visiting.discard(mid)
        done.add(mid)

    for mid in muxes:
        visit(mid)
    for name in ("initial_cfg_words", "final_cfg_words"):
        words = doc[name]
        if not isinstance(words, dict) or set(words) != set(muxes) \
                or not all(is_int(v) and 0 <= v < (1 << 32)
                           for v in words.values()):
            bad("CFG_WORDS", f"{name} deve cobrir todos os muxes (u32)")
    if not isinstance(doc["ops"], list) or not doc["ops"]:
        bad("SCHEMA", "ops deve ser lista nao vazia")
    else:
        for op in doc["ops"]:
            if not isinstance(op, dict) or op.get("op") not in OP_KEYS \
                    or set(op) != OP_KEYS[op["op"]] \
                    or not is_int(op.get("t_us")) or op["t_us"] < 0:
                bad("SCHEMA", f"op invalida {op!r}")
    return err, sources, muxes, consumers


def check(doc, expect_head=None):
    errors, sources, muxes, consumers = _structural(doc)
    head = chain_head(doc) if isinstance(doc, dict) else None
    result = {
        "verdict": "FAIL", "errors": errors, "flashable": False,
        "hw_percent": 0, "gate_real_closed": False,
        "authorizes_flip": False, "chain_head": head,
        "head_pinned": False, "blocking_criteria": list(BLOCKING),
        "final_parents": {}, "final_dividers": {}, "final_rates": {},
        "final_cfg_words": {},
    }
    if errors:
        return result

    anchor = expect_head if expect_head is not None \
        else doc.get("expect_head")
    if anchor is not None:
        if anchor != head:
            result["errors"] = [f"ANCHOR_MISMATCH: esperado {anchor} "
                                f"obtido {head}"]
            return result
        result["head_pinned"] = True
        result["blocking_criteria"] = [b for b in BLOCKING
                                       if b != "external_anchor"]

    parent = {i: m["parent"] for i, m in muxes.items()}
    divider = {i: m["divider"] for i, m in muxes.items()}
    gate = {i: m["initial_gate_on"] for i, m in muxes.items()}
    src_on = {i: s["initial_on"] for i, s in sources.items()}
    active = {i: False for i in consumers}
    busy_until = {i: -1 for i in muxes}
    pending = {i: False for i in muxes}

    def rate(node):
        if node in sources:
            return Fraction(sources[node]["rate_hz"])
        return rate(parent[node]) / divider[node]

    def rate_ok(mid, par, div):
        r = (Fraction(sources[par]["rate_hz"]) if par in sources
             else rate(par)) / div
        return muxes[mid]["rate_min_hz"] <= r <= muxes[mid]["rate_max_hz"], r

    for mid, m in muxes.items():
        ok, _ = rate_ok(mid, parent[mid], divider[mid])
        if not ok:
            errors.append(f"RATE_OUT_OF_RANGE: inicial {mid}")
        word = cfg_word(m, parent[mid], divider[mid], gate[mid])
        if doc["initial_cfg_words"][mid] != word:
            errors.append(f"CFG_WORD_INITIAL: {mid} declarado "
                          f"{doc['initial_cfg_words'][mid]:#x} != {word:#x}")
    if errors:
        return result

    def gated_descendants(node):
        out = []
        for mid in muxes:
            cur, seen = mid, set()
            while cur in muxes and cur not in seen:
                seen.add(cur)
                cur = parent[cur]
                if cur == node and gate[mid]:
                    out.append(mid)
                    break
        return out

    last_t = -1
    for op in doc["ops"]:
        t, kind = op["t_us"], op["op"]
        if t < last_t:
            errors.append(f"TIME_REGRESSION: t={t} apos {last_t}")
            continue
        last_t = t
        if kind in ("enable_source", "disable_source"):
            sid = op["source"]
            if sid not in sources:
                errors.append(f"UNKNOWN_SOURCE: {sid}")
            elif kind == "enable_source":
                if src_on[sid]:
                    errors.append(f"SOURCE_ALREADY_ON: {sid}")
                else:
                    src_on[sid] = True
            elif not src_on[sid]:
                errors.append(f"SOURCE_ALREADY_OFF: {sid}")
            elif gated_descendants(sid):
                errors.append(f"SOURCE_DISABLE_CHILD_ON: {sid} alimenta "
                              f"{gated_descendants(sid)}")
            elif sources[sid]["critical"]:
                errors.append(f"CRITICAL_SOURCE_OFF: {sid}")
            else:
                src_on[sid] = False
            continue
        if kind in ("consumer_start", "consumer_stop"):
            cid = op["consumer"]
            if cid not in consumers:
                errors.append(f"UNKNOWN_CONSUMER: {cid}")
            elif kind == "consumer_start":
                if active[cid]:
                    errors.append(f"CONSUMER_ALREADY_ACTIVE: {cid}")
                elif not gate[consumers[cid]["clock"]]:
                    errors.append(f"CONSUMER_CLOCK_OFF: {cid} sem gate em "
                                  f"{consumers[cid]['clock']}")
                else:
                    active[cid] = True
            elif not active[cid]:
                errors.append(f"CONSUMER_NOT_ACTIVE: {cid}")
            else:
                active[cid] = False
            continue
        mid = op["clock"]
        if mid not in muxes:
            errors.append(f"UNKNOWN_CLOCK: {mid}")
            continue
        m = muxes[mid]
        if kind == "poll_update":
            if not pending[mid]:
                errors.append(f"POLL_WITHOUT_UPDATE: {mid}")
            elif t < busy_until[mid]:
                errors.append(f"UPDATE_BUSY_POLL_EARLY: {mid} busy ate "
                              f"{busy_until[mid]}us, poll em {t}us")
            else:
                pending[mid] = False
        elif pending[mid]:
            errors.append(f"UPDATE_PENDING: {kind} em {mid} antes do "
                          f"poll_update (busy ate {busy_until[mid]}us)")
        elif kind == "gate_on":
            par = parent[mid]
            par_on = src_on[par] if par in sources else gate[par]
            if gate[mid]:
                errors.append(f"GATE_ALREADY_ON: {mid}")
            elif not par_on:
                errors.append(f"PARENT_OFF: gate_on {mid} com pai {par} off")
            else:
                gate[mid] = True
        elif kind == "gate_off":
            cons = [c for c in consumers
                    if consumers[c]["clock"] == mid and active[c]]
            if not gate[mid]:
                errors.append(f"GATE_ALREADY_OFF: {mid}")
            elif cons:
                errors.append(f"GATE_OFF_CONSUMER_ACTIVE: {mid} -> {cons}")
            elif m["critical"]:
                errors.append(f"CRITICAL_GATE_OFF: {mid}")
            else:
                gate[mid] = False
        elif kind in ("set_mux", "set_div", "set_cfg"):
            # set_cfg = write unico de CLK_CFG: mux+div atomicos, sem
            # rate transitoria entre a troca de pai e a de divider.
            new_par = op["parent"] if kind in ("set_mux", "set_cfg") \
                else parent[mid]
            new_div = op["divider"] if kind in ("set_div", "set_cfg") \
                else divider[mid]
            cons = [c for c in consumers
                    if consumers[c]["clock"] == mid and active[c]]
            if kind in ("set_mux", "set_cfg") \
                    and new_par not in m["parents"]:
                errors.append(f"PARENT_NOT_ALLOWED: {mid}->{new_par}")
            elif kind == "set_mux" and new_par == parent[mid]:
                errors.append(f"MUX_NOOP: {mid} ja esta em {new_par}")
            elif kind in ("set_div", "set_cfg") and (not is_int(new_div)
                                        or not m["div_min"] <= new_div
                                        <= m["div_max"]):
                errors.append(f"DIVIDER_OUT_OF_RANGE: {mid} div={new_div!r} "
                              f"fora de [{m['div_min']},{m['div_max']}]")
            elif kind == "set_div" and new_div == divider[mid]:
                errors.append(f"DIV_NOOP: {mid} ja esta em /{new_div}")
            elif kind == "set_cfg" and new_par == parent[mid] \
                    and new_div == divider[mid]:
                errors.append(f"CFG_NOOP: {mid} ja esta em "
                              f"{new_par}/{new_div}")
            elif cons:
                errors.append(f"CFG_WHILE_CONSUMER_ACTIVE: {kind} {mid} "
                              f"com {cons} ativo")
            elif gate[mid] and not m["glitch_free"]:
                errors.append(f"CFG_WHILE_GATED_ON: {kind} {mid} sem "
                              f"glitch_free e gate on")
            else:
                ok, r = rate_ok(mid, new_par, new_div)
                if not ok:
                    errors.append(f"RATE_OUT_OF_RANGE: {mid} iria a {r} Hz "
                                  f"fora de [{m['rate_min_hz']},"
                                  f"{m['rate_max_hz']}]")
                else:
                    parent[mid], divider[mid] = new_par, new_div
                    pending[mid] = True
                    busy_until[mid] = t + m["update_us"]

    if not errors:
        unpolled = [i for i in muxes if pending[i]]
        if unpolled:
            errors.append(f"UPDATE_UNPOLLED_FINAL: {unpolled} sem poll")
    if not errors:
        for mid, m in muxes.items():
            word = cfg_word(m, parent[mid], divider[mid], gate[mid])
            result["final_cfg_words"][mid] = word
            if doc["final_cfg_words"][mid] != word:
                errors.append(f"CFG_WORD_FINAL: {mid} declarado "
                              f"{doc['final_cfg_words'][mid]:#x} != {word:#x}")
    if not errors:
        dirty = ([f"consumer {c}" for c in consumers if active[c]]
                 + [f"gate {i}" for i in muxes
                    if gate[i] != muxes[i]["critical"]]
                 + [f"source {i}" for i in sources
                    if src_on[i] != sources[i]["critical"]])
        if dirty:
            errors.append(f"FINAL_NOT_QUIESCENT: {dirty}")

    result["final_parents"] = dict(parent)
    result["final_dividers"] = dict(divider)
    result["final_rates"] = {
        i: (int(rate(i)) if rate(i).denominator == 1 else str(rate(i)))
        for i in muxes}
    if not result["final_cfg_words"]:
        result["final_cfg_words"] = {
            i: cfg_word(muxes[i], parent[i], divider[i], gate[i])
            for i in muxes}
    if not errors:
        result["verdict"] = "OFFLINE_PASS_GATE_OPEN"
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("fixture")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--expect-head")
    args = ap.parse_args(argv)
    try:
        with open(args.fixture, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"READ_ERROR: {exc}", file=sys.stderr)
        return 2
    r = check(doc, expect_head=args.expect_head)
    if args.json:
        print(json.dumps(r, indent=2, sort_keys=True))
    else:
        print(r["verdict"])
        for e in r["errors"]:
            print(f"  {e}")
        print(f"  chain_head={r['chain_head']} "
              f"head_pinned={r['head_pinned']} "
              f"blocking={','.join(r['blocking_criteria'])}")
    return 0 if r["verdict"] == "OFFLINE_PASS_GATE_OPEN" else 1


if __name__ == "__main__":
    sys.exit(main())
