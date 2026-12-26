#!/usr/bin/env python3
"""w1-73-regulator: checker offline do modelo de regulators (mt6899/rodin).

NAO-FLASHABLE, HW=0%. Modelo declarado/sintetico de rails PMIC: supply
(vin ou rail pai), tabela de seletores de tensao, dropout, passo maximo
de rampa, settle/enable-delay com poll, modo normal/low_power e
consumidores com faixa de tensao e carga. Nao le /sys, nao boota, nao
toca hardware/UFS/rodin, nao e captura de DTS/PMIC real.
Fail-closed: schema estrito (chaves exatas, bool nao e int, sem vazio/
negativo), op reprovada nao e aplicada, checks finais so com sequencia
limpa (sem cascata: fixture fail = 1 defeito = 1 erro).
"""
import argparse
import hashlib
import json
import sys

SCHEMA = "w1-73-regulator/rails-v1"
BLOCKING = ["external_anchor", "real_pmic_capture",
            "hw_boot_one_rail_rollback", "deivison_explicit_ok"]
TOP_KEYS = {"schema", "nao_flashable", "hw_percent", "gate_real_closed",
            "authorizes_flip", "qemu", "supplies", "rails", "consumers",
            "initial_cfg_words", "final_cfg_words", "ops", "expect_head"}
SUPPLY_KEYS = {"id", "voltage_uv", "critical", "initial_on"}
RAIL_KEYS = {"id", "supply", "selectors_uv", "selector", "min_uv", "max_uv",
             "dropout_uv", "max_step_uv", "settle_us", "enable_delay_us",
             "max_load_ma", "critical", "initial_on", "cfg"}
CFG_KEYS = {"vsel_shift", "vsel_width", "enable_bit", "mode_bit"}
CONS_KEYS = {"id", "rail", "min_uv", "max_uv", "load_ma"}
QEMU_KEYS = {"declared", "executed", "timeout_s"}
MODES = ("normal", "low_power")
OP_KEYS = {
    "enable": {"t_us", "op", "rail"},
    "disable": {"t_us", "op", "rail"},
    "set_voltage": {"t_us", "op", "rail", "voltage_uv"},
    "set_mode": {"t_us", "op", "rail", "mode"},
    "poll_settle": {"t_us", "op", "rail"},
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


def cfg_word(rail, selector, on, mode):
    c = rail["cfg"]
    return ((selector << c["vsel_shift"])
            | ((1 if on else 0) << c["enable_bit"])
            | ((1 if mode == "low_power" else 0) << c["mode_bit"]))


def _structural(doc):
    """Retorna (erros, supplies, rails, consumers) indexados por id."""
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

    supplies, rails, consumers = {}, {}, {}
    for kind, items, keys, store in (
            ("supply", doc["supplies"], SUPPLY_KEYS, supplies),
            ("rail", doc["rails"], RAIL_KEYS, rails),
            ("consumer", doc["consumers"], CONS_KEYS, consumers)):
        if not isinstance(items, list) or not items:
            bad("SCHEMA", f"{kind}s deve ser lista nao vazia")
            continue
        for it in items:
            if not isinstance(it, dict) or set(it) != keys \
                    or not is_str(it.get("id")):
                bad("SCHEMA", f"{kind} com chaves/id invalidos: {it!r}")
                continue
            if it["id"] in supplies or it["id"] in rails \
                    or it["id"] in consumers:
                bad("DUPLICATE_ID", it["id"])
                continue
            store[it["id"]] = it
    if err:
        return err, supplies, rails, consumers

    for s in supplies.values():
        if not is_int(s["voltage_uv"]) or s["voltage_uv"] <= 0 \
                or not isinstance(s["critical"], bool) \
                or not isinstance(s["initial_on"], bool):
            bad("SCHEMA", f"supply invalida {s['id']}")
        elif s["critical"] and not s["initial_on"]:
            bad("SCHEMA", f"supply critica comeca desligada {s['id']}")
    for r in rails.values():
        c = r["cfg"]
        sels = r["selectors_uv"]
        ok = (is_str(r["supply"])
              and isinstance(sels, list) and bool(sels)
              and all(is_int(v) and v > 0 for v in sels)
              and sels == sorted(set(sels))
              and is_int(r["selector"]) and 0 <= r["selector"] < len(sels)
              and all(is_int(r[k]) for k in
                      ("min_uv", "max_uv", "dropout_uv", "max_step_uv",
                       "settle_us", "enable_delay_us", "max_load_ma"))
              and 0 < r["min_uv"] <= sels[r["selector"]] <= r["max_uv"]
              and r["dropout_uv"] >= 0 and r["max_step_uv"] > 0
              and r["settle_us"] > 0 and r["enable_delay_us"] > 0
              and r["max_load_ma"] > 0
              and isinstance(r["critical"], bool)
              and isinstance(r["initial_on"], bool)
              and isinstance(c, dict) and set(c) == CFG_KEYS
              and all(is_int(c[k]) for k in CFG_KEYS))
        if not ok:
            bad("SCHEMA", f"rail invalido {r['id']}")
            continue
        if r["supply"] not in supplies and r["supply"] not in rails:
            bad("UNKNOWN_SUPPLY", f"{r['id']}->{r['supply']}")
        if r["supply"] == r["id"]:
            bad("SUPPLY_CYCLE", r["id"])
        fields = [(c["vsel_shift"], c["vsel_width"]),
                  (c["enable_bit"], 1), (c["mode_bit"], 1)]
        bits = []
        for shift, width in fields:
            if shift < 0 or width <= 0 or shift + width > 32:
                bad("CFG_LAYOUT", f"{r['id']} campo fora de 32 bits")
            bits += list(range(shift, shift + width))
        if len(bits) != len(set(bits)):
            bad("CFG_LAYOUT", f"{r['id']} campos de cfg sobrepostos")
        if len(sels) > (1 << c["vsel_width"]):
            bad("CFG_LAYOUT", f"{r['id']} vsel_width nao codifica seletores")
        if r["critical"] and not r["initial_on"]:
            bad("SCHEMA", f"rail critico comeca desligado {r['id']}")
    for cons in consumers.values():
        if cons["rail"] not in rails:
            bad("UNKNOWN_RAIL", f"{cons['id']}->{cons['rail']}")
        elif not all(is_int(cons[k]) for k in ("min_uv", "max_uv", "load_ma")) \
                or not 0 < cons["min_uv"] <= cons["max_uv"] \
                or cons["load_ma"] <= 0:
            bad("SCHEMA", f"consumer invalido {cons['id']}")
    # grafo de supplies tem de ser aciclico (rail->rail)
    visiting, done = set(), set()

    def visit(rid):
        if rid in done or rid not in rails:
            return
        if rid in visiting:
            bad("SUPPLY_CYCLE", rid)
            return
        visiting.add(rid)
        visit(rails[rid]["supply"])
        visiting.discard(rid)
        done.add(rid)

    for rid in rails:
        visit(rid)
    for name in ("initial_cfg_words", "final_cfg_words"):
        words = doc[name]
        if not isinstance(words, dict) or set(words) != set(rails) \
                or not all(is_int(v) and 0 <= v < (1 << 32)
                           for v in words.values()):
            bad("CFG_WORDS", f"{name} deve cobrir todos os rails (u32)")
    if not isinstance(doc["ops"], list) or not doc["ops"]:
        bad("SCHEMA", "ops deve ser lista nao vazia")
    else:
        for op in doc["ops"]:
            if not isinstance(op, dict) or op.get("op") not in OP_KEYS \
                    or set(op) != OP_KEYS[op["op"]] \
                    or not is_int(op.get("t_us")) or op["t_us"] < 0:
                bad("SCHEMA", f"op invalida {op!r}")
    return err, supplies, rails, consumers


def check(doc, expect_head=None):
    errors, supplies, rails, consumers = _structural(doc)
    head = chain_head(doc) if isinstance(doc, dict) else None
    result = {
        "verdict": "FAIL", "errors": errors, "flashable": False,
        "hw_percent": 0, "gate_real_closed": False,
        "authorizes_flip": False, "chain_head": head,
        "head_pinned": False, "blocking_criteria": list(BLOCKING),
        "final_voltages_uv": {}, "final_cfg_words": {},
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

    selector = {i: r["selector"] for i, r in rails.items()}
    on = {i: r["initial_on"] for i, r in rails.items()}
    mode = {i: "normal" for i in rails}
    supply_on = {i: s["initial_on"] for i, s in supplies.items()}
    active = {i: False for i in consumers}
    busy_until = {i: -1 for i in rails}
    pending = {i: False for i in rails}

    def voltage(rid):
        return rails[rid]["selectors_uv"][selector[rid]]

    def supply_voltage(rid):
        sup = rails[rid]["supply"]
        return supplies[sup]["voltage_uv"] if sup in supplies \
            else voltage(sup)

    def supply_is_on(rid):
        sup = rails[rid]["supply"]
        return supply_on[sup] if sup in supplies else on[sup]

    for rid, r in rails.items():
        if voltage(rid) + r["dropout_uv"] > supply_voltage(rid):
            errors.append(f"DROPOUT: inicial {rid} {voltage(rid)}uV + "
                          f"dropout {r['dropout_uv']}uV > supply "
                          f"{supply_voltage(rid)}uV")
        if on[rid] and not supply_is_on(rid):
            errors.append(f"SUPPLY_OFF: inicial {rid} on com supply off")
        word = cfg_word(r, selector[rid], on[rid], mode[rid])
        if doc["initial_cfg_words"][rid] != word:
            errors.append(f"CFG_WORD_INITIAL: {rid} declarado "
                          f"{doc['initial_cfg_words'][rid]:#x} != {word:#x}")
    if errors:
        return result

    def active_consumers(rid):
        return [c for c in consumers
                if consumers[c]["rail"] == rid and active[c]]

    def load_ma(rid):
        return sum(consumers[c]["load_ma"] for c in active_consumers(rid))

    last_t = -1
    for op in doc["ops"]:
        t, kind = op["t_us"], op["op"]
        if t < last_t:
            errors.append(f"TIME_REGRESSION: t={t} apos {last_t}")
            continue
        last_t = t
        if kind in ("consumer_start", "consumer_stop"):
            cid = op["consumer"]
            if cid not in consumers:
                errors.append(f"UNKNOWN_CONSUMER: {cid}")
            elif kind == "consumer_stop":
                if not active[cid]:
                    errors.append(f"CONSUMER_NOT_ACTIVE: {cid}")
                else:
                    active[cid] = False
            else:
                rid = consumers[cid]["rail"]
                if active[cid]:
                    errors.append(f"CONSUMER_ALREADY_ACTIVE: {cid}")
                elif pending[rid]:
                    errors.append(f"SETTLE_PENDING: consumer_start {cid} "
                                  f"antes do poll_settle de {rid}")
                elif not on[rid]:
                    errors.append(f"CONSUMER_RAIL_OFF: {cid} sem {rid} on")
                elif not consumers[cid]["min_uv"] <= voltage(rid) \
                        <= consumers[cid]["max_uv"]:
                    errors.append(
                        f"CONSUMER_VOLTAGE_RANGE: {cid} quer "
                        f"[{consumers[cid]['min_uv']},"
                        f"{consumers[cid]['max_uv']}]uV, {rid} em "
                        f"{voltage(rid)}uV")
                elif load_ma(rid) + consumers[cid]["load_ma"] \
                        > rails[rid]["max_load_ma"]:
                    errors.append(
                        f"LOAD_EXCEEDED: {rid} {load_ma(rid)}+"
                        f"{consumers[cid]['load_ma']}mA > "
                        f"{rails[rid]['max_load_ma']}mA")
                else:
                    active[cid] = True
            continue
        rid = op["rail"]
        if rid not in rails:
            errors.append(f"UNKNOWN_RAIL: {rid}")
            continue
        r = rails[rid]
        if kind == "poll_settle":
            if not pending[rid]:
                errors.append(f"POLL_WITHOUT_SETTLE: {rid}")
            elif t < busy_until[rid]:
                errors.append(f"SETTLE_POLL_EARLY: {rid} busy ate "
                              f"{busy_until[rid]}us, poll em {t}us")
            else:
                pending[rid] = False
        elif pending[rid]:
            errors.append(f"SETTLE_PENDING: {kind} em {rid} antes do "
                          f"poll_settle (busy ate {busy_until[rid]}us)")
        elif kind == "enable":
            if on[rid]:
                errors.append(f"ALREADY_ON: {rid}")
            elif not supply_is_on(rid):
                errors.append(f"SUPPLY_OFF: enable {rid} com supply "
                              f"{r['supply']} off")
            elif voltage(rid) + r["dropout_uv"] > supply_voltage(rid):
                errors.append(f"DROPOUT: enable {rid} sem headroom")
            else:
                on[rid] = True
                pending[rid] = True
                busy_until[rid] = t + r["enable_delay_us"]
        elif kind == "disable":
            children = [i for i in rails
                        if rails[i]["supply"] == rid and on[i]]
            if not on[rid]:
                errors.append(f"ALREADY_OFF: {rid}")
            elif active_consumers(rid):
                errors.append(f"DISABLE_CONSUMER_ACTIVE: {rid} -> "
                              f"{active_consumers(rid)}")
            elif children:
                errors.append(f"DISABLE_CHILD_ON: {rid} alimenta {children}")
            elif r["critical"]:
                errors.append(f"CRITICAL_DISABLE: {rid}")
            else:
                on[rid] = False
        elif kind == "set_mode":
            if op["mode"] not in MODES:
                errors.append(f"MODE_UNKNOWN: {op['mode']!r}")
            elif op["mode"] == mode[rid]:
                errors.append(f"MODE_NOOP: {rid} ja em {mode[rid]}")
            elif op["mode"] == "low_power" and active_consumers(rid):
                errors.append(f"LOW_POWER_CONSUMER_ACTIVE: {rid} -> "
                              f"{active_consumers(rid)}")
            else:
                mode[rid] = op["mode"]
        elif kind == "set_voltage":
            uv = op["voltage_uv"]
            if not is_int(uv) or uv not in r["selectors_uv"]:
                errors.append(f"VOLTAGE_NOT_SELECTOR: {rid} {uv!r}uV fora "
                              f"da tabela {r['selectors_uv']}")
            elif not r["min_uv"] <= uv <= r["max_uv"]:
                errors.append(f"VOLTAGE_OUT_OF_CONSTRAINT: {rid} {uv}uV "
                              f"fora de [{r['min_uv']},{r['max_uv']}]uV")
            elif uv == voltage(rid):
                errors.append(f"VOLTAGE_NOOP: {rid} ja em {uv}uV")
            elif abs(uv - voltage(rid)) > r["max_step_uv"]:
                errors.append(f"STEP_TOO_LARGE: {rid} "
                              f"{voltage(rid)}->{uv}uV excede passo "
                              f"{r['max_step_uv']}uV")
            elif uv + r["dropout_uv"] > supply_voltage(rid):
                errors.append(f"DROPOUT: {rid} {uv}uV + dropout "
                              f"{r['dropout_uv']}uV > supply "
                              f"{supply_voltage(rid)}uV")
            else:
                hurt = [c for c in active_consumers(rid)
                        if not consumers[c]["min_uv"] <= uv
                        <= consumers[c]["max_uv"]]
                if hurt:
                    errors.append(f"VOLTAGE_CONSUMER_RANGE: {rid} -> "
                                  f"{uv}uV quebra {hurt}")
                else:
                    selector[rid] = r["selectors_uv"].index(uv)
                    if on[rid]:
                        pending[rid] = True
                        busy_until[rid] = t + r["settle_us"]

    if not errors:
        unpolled = [i for i in rails if pending[i]]
        if unpolled:
            errors.append(f"SETTLE_UNPOLLED_FINAL: {unpolled} sem poll")
    if not errors:
        for rid, r in rails.items():
            word = cfg_word(r, selector[rid], on[rid], mode[rid])
            result["final_cfg_words"][rid] = word
            if doc["final_cfg_words"][rid] != word:
                errors.append(f"CFG_WORD_FINAL: {rid} declarado "
                              f"{doc['final_cfg_words'][rid]:#x} != {word:#x}")
    if not errors:
        dirty = ([f"consumer {c}" for c in consumers if active[c]]
                 + [f"rail {i}" for i in rails
                    if on[i] != rails[i]["critical"]]
                 + [f"mode {i}={mode[i]}" for i in rails
                    if mode[i] != "normal"])
        if dirty:
            errors.append(f"FINAL_NOT_QUIESCENT: {dirty}")

    result["final_voltages_uv"] = {i: voltage(i) for i in rails}
    if not result["final_cfg_words"]:
        result["final_cfg_words"] = {
            i: cfg_word(rails[i], selector[i], on[i], mode[i])
            for i in rails}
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
