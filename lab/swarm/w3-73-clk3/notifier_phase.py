#!/usr/bin/env python3
"""w3-73-clk3 — checker offline (NAO-FLASHABLE, HW=0%) de notifier CCF
(PRE/POST/ABORT_RATE_CHANGE com veto) + clk_set_phase/duty-cycle.

Modelo declarado/sintetico, nao captura de DTS/HW: nao le /sys, nao
boota, nao toca hardware/UFS/rodin. Fail-closed: schema estrito,
1a op reprovada nao e aplicada e encerra a sequencia (checks finais
so com sequencia limpa), snapshots celula a celula incluindo o log
de eventos do notifier. Ver docs/swarm/w3-73-clk3.md.
"""
import hashlib
import json
import sys
from fractions import Fraction
from pathlib import Path

SCHEMA = "w3-73-clk3/notifier-phase-duty-v1"
TOP_KEYS = {"schema", "nao_flashable", "hw_percent", "gate_real_closed",
            "authorizes_flip", "qemu", "clocks", "subscribers",
            "initial", "final", "ops"}
CLOCK_KEYS = {"id", "parent", "divider", "rate_hz", "adjustable",
              "rate_min_hz", "rate_max_hz", "rate_step_hz",
              "phase_deg", "phase_step_deg", "supports_phase",
              "duty_permille", "duty_step_permille", "duty_min_permille",
              "duty_max_permille", "supports_duty", "flags",
              "initial_enabled"}
SUB_KEYS = {"id", "clock", "priority", "veto_above_hz", "veto_below_hz"}
FLAGS = {"critical", "ignore_unused", "allow_live_phase", "allow_live_duty"}
OP_KEYS = {
    "enable": {"t_us", "op", "clock"},
    "disable": {"t_us", "op", "clock"},
    "set_rate": {"t_us", "op", "clock", "rate_hz", "expect"},
    "set_phase": {"t_us", "op", "clock", "phase_deg"},
    "set_duty": {"t_us", "op", "clock", "duty_permille"},
    "register": {"t_us", "op", "subscriber"},
    "unregister": {"t_us", "op", "subscriber_id"},
}
BLOCKING = ["real_notifier_phase_capture", "hw_boot_one_block_rollback",
            "deivison_explicit_ok"]


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def chain_head(doc):
    body = {k: v for k, v in doc.items() if k != "expect_head"}
    canon = json.dumps(body, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False).encode()
    return hashlib.sha256(canon).hexdigest()


def _result(errors, state=None, head_pinned=False):
    blocking = list(BLOCKING)
    if not head_pinned:
        blocking = ["external_anchor"] + blocking
    out = {
        "verdict": "FAIL" if errors else "OFFLINE_PASS_GATE_OPEN",
        "errors": errors,
        "flashable": False,
        "nao_flashable": True,
        "hw_percent": 0,
        "gate_real_closed": False,
        "authorizes_flip": False,
        "head_pinned": head_pinned,
        "blocking_criteria": blocking,
    }
    if state is not None:
        out["final_rates"] = state["rates"]
        out["final_phases"] = state["phases"]
        out["final_duties"] = state["duties"]
        out["events"] = state["events"]
    return out


def _check_sub(sub, clock_ids, where):
    if not isinstance(sub, dict) or set(sub) != SUB_KEYS:
        return f"SCHEMA: {where} chaves != {sorted(SUB_KEYS)}"
    if not isinstance(sub["id"], str) or not sub["id"]:
        return f"SCHEMA: {where}.id invalido"
    if sub["clock"] not in clock_ids:
        return f"SCHEMA: {where}.clock desconhecido {sub['clock']!r}"
    if not _is_int(sub["priority"]) or not -100 <= sub["priority"] <= 100:
        return f"SCHEMA: {where}.priority fora de [-100,100]"
    for k in ("veto_above_hz", "veto_below_hz"):
        if sub[k] is not None and (not _is_int(sub[k]) or sub[k] <= 0):
            return f"SCHEMA: {where}.{k} deve ser null ou int>0"
    if (sub["veto_above_hz"] is not None
            and sub["veto_below_hz"] is not None
            and sub["veto_below_hz"] >= sub["veto_above_hz"]):
        return f"SCHEMA: {where} janela de veto vazia"
    return None


def _validate(doc):
    """Retorna (erro_ou_None, clocks_by_id, ordem_declaracao)."""
    if not isinstance(doc, dict):
        return "SCHEMA: documento nao e objeto", None, None
    keys = set(doc)
    if keys != TOP_KEYS and keys != TOP_KEYS | {"expect_head"}:
        return f"SCHEMA: chaves topo {sorted(keys)}", None, None
    if doc["schema"] != SCHEMA:
        return f"SCHEMA: schema != {SCHEMA}", None, None
    # claims / qemu tem codigos proprios, checados em check()
    clocks = doc["clocks"]
    if not isinstance(clocks, list) or not clocks:
        return "SCHEMA: clocks vazio", None, None
    by_id, order = {}, []
    for c in clocks:
        if not isinstance(c, dict) or set(c) != CLOCK_KEYS:
            return "SCHEMA: clock com chaves invalidas", None, None
        if not isinstance(c["id"], str) or not c["id"] or c["id"] in by_id:
            return f"SCHEMA: clock id duplicado/invalido {c.get('id')!r}", None, None
        by_id[c["id"]] = c
        order.append(c["id"])
        if c["parent"] is not None and not isinstance(c["parent"], str):
            return f"SCHEMA: {c['id']}.parent invalido", None, None
        if not _is_int(c["divider"]) or c["divider"] < 1:
            return f"SCHEMA: {c['id']}.divider < 1", None, None
        for k in ("adjustable", "supports_phase", "supports_duty",
                  "initial_enabled"):
            if not isinstance(c[k], bool):
                return f"SCHEMA: {c['id']}.{k} nao e bool", None, None
        if not isinstance(c["flags"], list) \
                or len(set(c["flags"])) != len(c["flags"]) \
                or not set(c["flags"]) <= FLAGS:
            return f"SCHEMA: {c['id']}.flags invalidas", None, None
        if c["parent"] is None:
            if not _is_int(c["rate_hz"]) or c["rate_hz"] <= 0:
                return f"SCHEMA: fonte {c['id']} sem rate_hz int>0", None, None
            if c["divider"] != 1:
                return f"SCHEMA: fonte {c['id']} divider != 1", None, None
        elif c["rate_hz"] is not None or c["adjustable"]:
            return f"SCHEMA: filho {c['id']} com rate_hz/adjustable", None, None
        if c["adjustable"]:
            if not all(_is_int(c[k]) for k in
                       ("rate_min_hz", "rate_max_hz", "rate_step_hz")) \
                    or not 0 < c["rate_min_hz"] <= c["rate_hz"] \
                    <= c["rate_max_hz"] or c["rate_step_hz"] <= 0 \
                    or (c["rate_hz"] - c["rate_min_hz"]) % c["rate_step_hz"]:
                return f"SCHEMA: {c['id']} faixa/step de rate invalida", None, None
        elif any(c[k] is not None for k in
                 ("rate_min_hz", "rate_max_hz", "rate_step_hz")):
            return f"SCHEMA: {c['id']} nao-ajustavel com faixa de rate", None, None
        if not _is_int(c["phase_step_deg"]) or c["phase_step_deg"] <= 0 \
                or 360 % c["phase_step_deg"]:
            return f"SCHEMA: {c['id']}.phase_step nao divide 360", None, None
        if not _is_int(c["phase_deg"]) or not 0 <= c["phase_deg"] < 360 \
                or c["phase_deg"] % c["phase_step_deg"]:
            return f"SCHEMA: {c['id']}.phase inicial invalida", None, None
        if not c["supports_phase"] and c["phase_deg"] != 0:
            return f"SCHEMA: {c['id']} sem phase com phase != 0", None, None
        if not all(_is_int(c[k]) for k in
                   ("duty_permille", "duty_step_permille",
                    "duty_min_permille", "duty_max_permille")) \
                or not 0 < c["duty_min_permille"] <= c["duty_permille"] \
                <= c["duty_max_permille"] < 1000 \
                or c["duty_step_permille"] <= 0 \
                or c["duty_permille"] % c["duty_step_permille"]:
            return f"SCHEMA: {c['id']} duty inicial invalido", None, None
        if not c["supports_duty"] and c["duty_permille"] != 500:
            return f"SCHEMA: {c['id']} sem duty com duty != 500", None, None
    for c in clocks:
        if c["parent"] is not None and c["parent"] not in by_id:
            return f"SCHEMA: pai desconhecido {c['parent']!r}", None, None
    for cid in order:  # ciclo de pais
        seen, cur = set(), cid
        while cur is not None:
            if cur in seen:
                return f"PARENT_CYCLE: ciclo via {cid}", None, None
            seen.add(cur)
            cur = by_id[cur]["parent"]
    subs = doc["subscribers"]
    if not isinstance(subs, list):
        return "SCHEMA: subscribers nao e lista", None, None
    seen_sub = set()
    for s in subs:
        err = _check_sub(s, by_id, "subscriber")
        if err:
            return err, None, None
        if s["id"] in seen_sub:
            return f"SCHEMA: subscriber duplicado {s['id']}", None, None
        seen_sub.add(s["id"])
    for snap, keys_ in (("initial", {"rates", "phases", "duties"}),
                        ("final", {"rates", "phases", "duties", "enabled",
                                   "subscribers", "events"})):
        s = doc[snap]
        if not isinstance(s, dict) or set(s) != keys_:
            return f"SCHEMA: {snap} chaves invalidas", None, None
        for k in ("rates", "phases", "duties"):
            if not isinstance(s[k], dict) or set(s[k]) != set(by_id) \
                    or not all(_is_int(v) for v in s[k].values()):
                return f"SCHEMA: {snap}.{k} deve cobrir todos os clocks (int)", None, None
    fin = doc["final"]
    if not isinstance(fin["enabled"], dict) \
            or set(fin["enabled"]) != set(by_id) \
            or not all(_is_int(v) and v >= 0 for v in fin["enabled"].values()):
        return "SCHEMA: final.enabled invalido", None, None
    if not isinstance(fin["subscribers"], list) \
            or not all(isinstance(x, str) for x in fin["subscribers"]) \
            or fin["subscribers"] != sorted(set(fin["subscribers"])):
        return "SCHEMA: final.subscribers deve ser lista ordenada unica", None, None
    if not isinstance(fin["events"], list) \
            or not all(isinstance(x, str) for x in fin["events"]):
        return "SCHEMA: final.events deve ser lista de strings", None, None
    if not isinstance(doc["ops"], list):
        return "SCHEMA: ops nao e lista", None, None
    return None, by_id, order


def _rates(by_id, order, source_rates):
    rates = {}
    for cid in order:
        c = by_id[cid]
        if c["parent"] is None:
            rates[cid] = Fraction(source_rates[cid])
        else:
            # pai pode vir depois na declaracao: resolve recursivo
            rates[cid] = _rate_of(cid, by_id, source_rates)
    return rates


def _rate_of(cid, by_id, source_rates):
    c = by_id[cid]
    if c["parent"] is None:
        return Fraction(source_rates[cid])
    return _rate_of(c["parent"], by_id, source_rates) / c["divider"]


def _children(by_id, order):
    kids = {cid: [] for cid in order}
    for cid in order:
        p = by_id[cid]["parent"]
        if p is not None:
            kids[p].append(cid)
    return kids


def _dfs(root, kids):
    out, stack = [], [root]
    while stack:
        cur = stack.pop()
        out.append(cur)
        stack.extend(reversed(kids[cur]))
    return out


def check(doc, expect_head=None):
    # claims + qemu primeiro (codigos proprios, fail-closed)
    if isinstance(doc, dict):
        if doc.get("nao_flashable") is not True \
                or doc.get("hw_percent") != 0 \
                or isinstance(doc.get("hw_percent"), bool) \
                or doc.get("gate_real_closed") is not False \
                or doc.get("authorizes_flip") is not False:
            return _result(["CLAIM: exige nao_flashable=true hw_percent=0 "
                            "gate_real_closed=false authorizes_flip=false"])
        q = doc.get("qemu")
        if not isinstance(q, dict) or set(q) != {"declared", "executed",
                                                 "timeout_s"} \
                or q["declared"] is not True or q["executed"] is not False \
                or not _is_int(q["timeout_s"]) \
                or not 0 < q["timeout_s"] <= 60:
            return _result(["QEMU: exige declared=true executed=false "
                            "0<timeout_s<=60"])
    err, by_id, order = _validate(doc)
    if err:
        return _result([err])
    anchor = expect_head if expect_head is not None else doc.get("expect_head")
    head_pinned = anchor is not None
    if head_pinned and anchor != chain_head(doc):
        return _result(["ANCHOR_MISMATCH: expect_head != chain_head"],
                       head_pinned=False)

    kids = _children(by_id, order)
    source_rates = {cid: by_id[cid]["rate_hz"] for cid in order
                    if by_id[cid]["parent"] is None}
    rates = _rates(by_id, order, source_rates)
    if any(r.denominator != 1 for r in rates.values()):
        return _result(["SCHEMA: rate inicial nao inteira"],
                       head_pinned=head_pinned)
    phases = {cid: by_id[cid]["phase_deg"] for cid in order}
    duties = {cid: by_id[cid]["duty_permille"] for cid in order}
    enabled = {cid: 1 if by_id[cid]["initial_enabled"] else 0
               for cid in order}
    # estado inicial coerente: enabled exige pai enabled; critical on
    for cid in order:
        p = by_id[cid]["parent"]
        if enabled[cid] and p is not None and not enabled[p]:
            return _result([f"SCHEMA: {cid} enabled com pai off"],
                           head_pinned=head_pinned)
        if "critical" in by_id[cid]["flags"] and not enabled[cid]:
            return _result([f"SCHEMA: critico {cid} inicia off"],
                           head_pinned=head_pinned)
    init = doc["initial"]
    if init["rates"] != {k: int(v) for k, v in rates.items()} \
            or init["phases"] != phases or init["duties"] != duties:
        return _result(["INITIAL_SNAPSHOT: initial != estado calculado"],
                       head_pinned=head_pinned)

    subs = {s["id"]: dict(s) for s in doc["subscribers"]}
    events = []
    last_t = None

    def subs_of(cid):
        return sorted((s for s in subs.values() if s["clock"] == cid),
                      key=lambda s: (-s["priority"], s["id"]))

    for i, op in enumerate(doc["ops"]):
        def fail(code, msg):
            return _result([f"{code}: op{i} {msg}"], head_pinned=head_pinned)
        if not isinstance(op, dict) or op.get("op") not in OP_KEYS \
                or set(op) != OP_KEYS[op["op"]]:
            return fail("SCHEMA", "op/chaves invalidas")
        if not _is_int(op["t_us"]) or op["t_us"] < 0:
            return fail("SCHEMA", "t_us invalido")
        if last_t is not None and op["t_us"] < last_t:
            return fail("TIME_REGRESSION", f"t_us {op['t_us']} < {last_t}")
        last_t = op["t_us"]
        kind = op["op"]

        if kind in ("register", "unregister"):
            if kind == "register":
                err = _check_sub(op["subscriber"], by_id, "register")
                if err:
                    return _result([err], head_pinned=head_pinned)
                sid = op["subscriber"]["id"]
                if sid in subs:
                    return fail("NOTIFIER_DUPLICATE", f"{sid} ja registrado")
                subs[sid] = dict(op["subscriber"])
            else:
                sid = op["subscriber_id"]
                if not isinstance(sid, str) or sid not in subs:
                    return fail("NOTIFIER_UNKNOWN", f"{sid!r} nao registrado")
                del subs[sid]
            continue

        cid = op["clock"]
        if cid not in by_id:
            return fail("UNKNOWN_CLOCK", repr(cid))
        c = by_id[cid]

        if kind == "enable":
            if c["parent"] is not None and not enabled[c["parent"]]:
                return fail("ENABLE_PARENT_OFF", f"{cid} pai off")
            enabled[cid] += 1
        elif kind == "disable":
            if enabled[cid] == 0:
                return fail("DISABLE_UNDERFLOW", cid)
            if "critical" in c["flags"]:
                return fail("CRITICAL_DISABLE", cid)
            if any(enabled[k] for k in kids[cid]):
                return fail("DISABLE_WITH_CHILD_ENABLED", cid)
            enabled[cid] -= 1
        elif kind == "set_phase":
            v = op["phase_deg"]
            if not _is_int(v):
                return fail("SCHEMA", "phase_deg nao int")
            if not c["supports_phase"]:
                return fail("PHASE_UNSUPPORTED", cid)
            if not 0 <= v < 360:
                return fail("PHASE_RANGE", f"{cid} {v} fora de [0,360)")
            if v % c["phase_step_deg"]:
                return fail("PHASE_STEP",
                            f"{cid} {v} nao multiplo de {c['phase_step_deg']}")
            if v == phases[cid]:
                return fail("PHASE_NOOP", cid)
            if enabled[cid] and "allow_live_phase" not in c["flags"]:
                return fail("PHASE_WHILE_ENABLED", cid)
            phases[cid] = v
        elif kind == "set_duty":
            v = op["duty_permille"]
            if not _is_int(v):
                return fail("SCHEMA", "duty_permille nao int")
            if not c["supports_duty"]:
                return fail("DUTY_UNSUPPORTED", cid)
            if not c["duty_min_permille"] <= v <= c["duty_max_permille"]:
                return fail("DUTY_RANGE", f"{cid} {v} fora da faixa")
            if v % c["duty_step_permille"]:
                return fail("DUTY_STEP",
                            f"{cid} {v} nao multiplo de {c['duty_step_permille']}")
            if v == duties[cid]:
                return fail("DUTY_NOOP", cid)
            if enabled[cid] and "allow_live_duty" not in c["flags"]:
                return fail("DUTY_WHILE_ENABLED", cid)
            duties[cid] = v
        elif kind == "set_rate":
            v = op["rate_hz"]
            if not _is_int(v) or op["expect"] not in ("ok", "vetoed"):
                return fail("SCHEMA", "rate_hz/expect invalidos")
            if not c["adjustable"]:
                return fail("SET_RATE_NOT_SOURCE",
                            f"{cid} nao e fonte ajustavel")
            if not c["rate_min_hz"] <= v <= c["rate_max_hz"]:
                return fail("RATE_RANGE", f"{cid} {v} fora da faixa")
            if (v - c["rate_min_hz"]) % c["rate_step_hz"]:
                return fail("RATE_STEP", f"{cid} {v} fora do step")
            if v == source_rates[cid]:
                return fail("RATE_NOOP", cid)
            new_sources = dict(source_rates, **{cid: v})
            new_rates = _rates(by_id, order, new_sources)
            if any(r.denominator != 1 for r in new_rates.values()):
                return fail("RATE_NOT_INTEGER", f"{cid}={v} gera fracao")
            affected = [x for x in _dfs(cid, kids)
                        if new_rates[x] != rates[x]]
            # PRE em DFS pre-ordem; subscribers por prioridade desc, id asc
            delivered, vetoer = [], None
            for x in affected:
                for s in subs_of(x):
                    events.append(
                        f"PRE:{s['id']}:{x}:{int(rates[x])}->{int(new_rates[x])}")
                    delivered.append((s, x))
                    if (s["veto_above_hz"] is not None
                            and new_rates[x] > s["veto_above_hz"]) or \
                       (s["veto_below_hz"] is not None
                            and new_rates[x] < s["veto_below_hz"]):
                        vetoer = s
                        break
                if vetoer:
                    break
            if vetoer is not None:
                # ABORT em ordem reversa de entrega (inclui o vetante);
                # rate nao muda, nenhum POST
                for s, x in reversed(delivered):
                    events.append(
                        f"ABORT:{s['id']}:{x}:{int(rates[x])}->{int(new_rates[x])}")
                if op["expect"] != "vetoed":
                    return fail("VETO_UNEXPECTED",
                                f"{vetoer['id']} vetou {cid}={v}")
                continue
            if op["expect"] != "ok":
                return fail("VETO_MISSING",
                            f"esperava veto em {cid}={v}, ninguem vetou")
            source_rates, rates = new_sources, new_rates
            for x in affected:
                for s in subs_of(x):
                    events.append(
                        f"POST:{s['id']}:{x}:{int(new_rates[x])}")
    # checks finais, um codigo por categoria
    state = {"rates": {k: int(v) for k, v in rates.items()},
             "phases": phases, "duties": duties, "events": events}
    fin = doc["final"]
    if fin["rates"] != state["rates"]:
        return _result(["FINAL_RATES: final.rates != calculado"],
                       state, head_pinned)
    if fin["phases"] != phases:
        return _result(["FINAL_PHASES: final.phases != calculado"],
                       state, head_pinned)
    if fin["duties"] != duties:
        return _result(["FINAL_DUTIES: final.duties != calculado"],
                       state, head_pinned)
    if fin["enabled"] != enabled:
        return _result(["FINAL_ENABLED: final.enabled != calculado"],
                       state, head_pinned)
    if fin["subscribers"] != sorted(subs):
        return _result(["FINAL_SUBSCRIBERS: final.subscribers != calculado"],
                       state, head_pinned)
    if fin["events"] != events:
        return _result(["FINAL_EVENTS: log PRE/POST/ABORT != calculado"],
                       state, head_pinned)
    for cid in order:
        if enabled[cid] and not ({"critical", "ignore_unused"}
                                 & set(by_id[cid]["flags"])):
            # pai de critico/ignore_unused pode ficar on
            if not any(enabled[d] and ({"critical", "ignore_unused"}
                                       & set(by_id[d]["flags"]))
                       for d in _dfs(cid, kids)[1:]):
                return _result([f"FINAL_NOT_QUIESCENT: {cid} vazado"],
                               state, head_pinned)
    return _result([], state, head_pinned)


def main(argv):
    if len(argv) not in (2, 4) or (len(argv) == 4
                                   and argv[2] != "--expect-head"):
        print("uso: notifier_phase.py <fixture.json> [--expect-head HEX]",
              file=sys.stderr)
        return 2
    doc = json.loads(Path(argv[1]).read_text())
    r = check(doc, expect_head=argv[3] if len(argv) == 4 else None)
    print(json.dumps(r, indent=2, ensure_ascii=False))
    return 0 if r["verdict"] == "OFFLINE_PASS_GATE_OPEN" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
