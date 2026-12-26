#!/usr/bin/env python3
"""w2-73-clk2: checker offline de flags CCF de rate + prepare/enable.

NAO-FLASHABLE, HW=0%. Modelo declarado/sintetico (nao captura DTS/HW):
CLK_SET_RATE_PARENT (propagacao exata ao pai), CLK_SET_RATE_NO_REPARENT,
CLK_SET_RATE_GATE, CLK_DIVIDER_ROUND_CLOSEST (tabela com buracos),
CRITICAL/IGNORE_UNUSED e refcounts separados de prepare vs enable.
Nao le /sys, nao boota, nao toca hardware/UFS/rodin.
Fail-closed: schema estrito (chaves exatas, bool nao e int), op reprovada
nao e aplicada, checks finais so com sequencia limpa (1 defeito = 1 erro).

Prioridade declarada do set_rate (deterministica):
  A exato no pai atual (so divider) >
  B exato propagando ao pai (so com set_rate_parent, recursivo, exato) >
  C exato reparentando p/ outro pai na rate atual dele
    (proibido com set_rate_no_reparent) >
  D round_closest no pai atual (empate -> menor rate).
Rate exata via propagacao/reparent vence arredondamento. Mudanca de rate
que atinge clock habilitado fora de {alvo + ancestrais da propagacao}
reprova (irmao/descendente habilitado nao e perturbado em silencio).
"""
import argparse
import hashlib
import json
import sys
from fractions import Fraction

SCHEMA = "w2-73-clk2/ccf-rate-v1"
BLOCKING = ["external_anchor", "real_ccf_rate_capture",
            "hw_boot_one_block_rollback", "deivison_explicit_ok"]
FLAGS = {"set_rate_parent", "set_rate_no_reparent", "set_rate_gate",
         "round_closest", "critical", "ignore_unused"}
KINDS = {"fixed_source", "adjustable_source", "divider"}
TOP_KEYS = {"schema", "nao_flashable", "hw_percent", "gate_real_closed",
            "authorizes_flip", "qemu", "clocks", "initial_rates",
            "final_rates", "final_parents", "final_dividers", "ops",
            "expect_head"}
CLK_KEYS = {"id", "kind", "parents", "parent", "divider", "div_table",
            "flags", "rate_min_hz", "rate_max_hz", "step_hz",
            "initial_rate_hz", "initial_prepared", "initial_enabled"}
QEMU_KEYS = {"declared", "executed", "timeout_s"}
OP_KEYS = {op: {"t_us", "op", "clock"} for op in
           ("prepare", "unprepare", "enable", "disable")}
OP_KEYS["set_rate"] = {"t_us", "op", "clock", "rate_hz"}
OP_KEYS["set_parent"] = {"t_us", "op", "clock", "parent"}


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_str(v):
    return isinstance(v, str) and bool(v.strip())


def chain_head(doc):
    canon = {k: v for k, v in doc.items() if k != "expect_head"}
    blob = json.dumps(canon, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode()
    return hashlib.sha256(blob).hexdigest()


def _structural(doc):
    err = []

    def bad(code, msg):
        err.append(f"{code}: {msg}")

    if not isinstance(doc, dict):
        return ["SCHEMA: documento nao e objeto"], {}
    extra, missing = set(doc) - TOP_KEYS, (TOP_KEYS - {"expect_head"}) - set(doc)
    if extra or missing:
        bad("SCHEMA", f"extra={sorted(extra)} faltando={sorted(missing)}")
        return err, {}
    if doc["schema"] != SCHEMA:
        bad("SCHEMA", f"schema != {SCHEMA}")
    if doc["nao_flashable"] is not True or not is_int(doc["hw_percent"]) \
            or doc["hw_percent"] != 0:
        bad("CLAIM", "nao_flashable/hw_percent devem ser true/0")
    if doc["gate_real_closed"] is not False \
            or doc["authorizes_flip"] is not False:
        bad("CLAIM", "gate_real_closed/authorizes_flip devem ser false")
    q = doc["qemu"]
    if not isinstance(q, dict) or set(q) != QEMU_KEYS \
            or q.get("declared") is not True or q.get("executed") is not False \
            or not is_int(q.get("timeout_s")) \
            or not 1 <= q.get("timeout_s", 0) <= 60:
        bad("QEMU", "qemu declarado, nao executado, timeout 1..60s")
    if "expect_head" in doc:
        h = doc["expect_head"]
        if not is_str(h) or len(h) != 64 \
                or any(c not in "0123456789abcdef" for c in h):
            bad("ANCHOR_FORMAT", "expect_head deve ser sha256 hex minusculo")

    clocks = {}
    if not isinstance(doc["clocks"], list) or not doc["clocks"]:
        bad("SCHEMA", "clocks deve ser lista nao vazia")
        return err, clocks
    for c in doc["clocks"]:
        if not isinstance(c, dict) or set(c) != CLK_KEYS \
                or not is_str(c.get("id")):
            bad("SCHEMA", f"clock com chaves/id invalidos: {c!r}")
            continue
        if c["id"] in clocks:
            bad("DUPLICATE_ID", c["id"])
            continue
        clocks[c["id"]] = c
    if err:
        return err, clocks

    for c in clocks.values():
        cid, flags = c["id"], c["flags"]
        ok = (c["kind"] in KINDS
              and isinstance(c["parents"], list)
              and all(is_str(p) for p in c["parents"])
              and len(set(c["parents"])) == len(c["parents"])
              and isinstance(c["div_table"], list) and c["div_table"]
              and all(is_int(d) and d >= 1 for d in c["div_table"])
              and c["div_table"] == sorted(set(c["div_table"]))
              and is_int(c["divider"]) and c["divider"] in c["div_table"]
              and isinstance(flags, list)
              and all(f in FLAGS for f in flags)
              and len(set(flags)) == len(flags)
              and is_int(c["rate_min_hz"]) and is_int(c["rate_max_hz"])
              and 0 < c["rate_min_hz"] <= c["rate_max_hz"]
              and is_int(c["step_hz"]) and c["step_hz"] >= 0
              and isinstance(c["initial_prepared"], bool)
              and isinstance(c["initial_enabled"], bool)
              and (not c["initial_enabled"] or c["initial_prepared"]))
        if not ok:
            bad("SCHEMA", f"clock invalido {cid}")
            continue
        if c["kind"] == "divider":
            if not c["parents"] or c["parent"] not in c["parents"] \
                    or c["initial_rate_hz"] is not None or c["step_hz"] != 0:
                bad("SCHEMA", f"divider invalido {cid}")
        else:
            if c["parents"] or c["parent"] is not None \
                    or c["divider"] != 1 or c["div_table"] != [1] \
                    or not is_int(c["initial_rate_hz"]):
                bad("SCHEMA", f"source invalida {cid}")
            elif not c["rate_min_hz"] <= c["initial_rate_hz"] \
                    <= c["rate_max_hz"]:
                bad("SCHEMA", f"source fora da faixa {cid}")
            elif c["kind"] == "fixed_source" and (
                    c["rate_min_hz"] != c["rate_max_hz"]
                    or c["initial_rate_hz"] != c["rate_min_hz"]
                    or c["step_hz"] != 0):
                bad("SCHEMA", f"fixed_source inconsistente {cid}")
            elif c["kind"] == "adjustable_source" and (
                    c["step_hz"] <= 0
                    or (c["initial_rate_hz"] - c["rate_min_hz"])
                    % c["step_hz"]):
                bad("SCHEMA", f"adjustable_source step invalido {cid}")
        for p in c["parents"]:
            if p not in clocks:
                bad("UNKNOWN_PARENT", f"{cid}->{p}")
            elif p == cid:
                bad("PARENT_CYCLE", cid)
        if "critical" in flags and not (c["initial_prepared"]
                                        and c["initial_enabled"]):
            bad("SCHEMA", f"critico comeca desligado {cid}")
    # grafo de pais permitidos aciclico
    visiting, done = set(), set()

    def visit(cid):
        if cid in done or cid not in clocks:
            return
        if cid in visiting:
            bad("PARENT_CYCLE", cid)
            return
        visiting.add(cid)
        for p in clocks[cid]["parents"]:
            visit(p)
        visiting.discard(cid)
        done.add(cid)

    for cid in clocks:
        visit(cid)
    for name in ("initial_rates", "final_rates"):
        v = doc[name]
        if not isinstance(v, dict) or set(v) != set(clocks) \
                or not all(is_int(x) and x > 0 for x in v.values()):
            bad("RATES_SNAPSHOT", f"{name} deve cobrir todos os clocks")
    if not isinstance(doc["final_parents"], dict) \
            or set(doc["final_parents"]) != set(clocks) \
            or any(doc["final_parents"][k] != clocks[k]["parent"]
                   and doc["final_parents"][k] not in clocks[k]["parents"]
                   for k in clocks):
        bad("PARENTS_SNAPSHOT", "final_parents invalido")
    if not isinstance(doc["final_dividers"], dict) \
            or set(doc["final_dividers"]) != set(clocks) \
            or any(doc["final_dividers"][k] not in clocks[k]["div_table"]
                   for k in clocks):
        bad("DIVIDERS_SNAPSHOT", "final_dividers invalido")
    if not isinstance(doc["ops"], list) or not doc["ops"]:
        bad("SCHEMA", "ops deve ser lista nao vazia")
    else:
        for op in doc["ops"]:
            if not isinstance(op, dict) or op.get("op") not in OP_KEYS \
                    or set(op) != OP_KEYS[op["op"]] \
                    or not is_int(op.get("t_us")) or op["t_us"] < 0 \
                    or not is_str(op.get("clock")):
                bad("SCHEMA", f"op invalida {op!r}")
    return err, clocks


class Sim:
    def __init__(self, clocks):
        self.c = clocks
        self.parent = {k: v["parent"] for k, v in clocks.items()}
        self.divider = {k: v["divider"] for k, v in clocks.items()}
        self.src_rate = {k: v["initial_rate_hz"] for k, v in clocks.items()
                         if v["kind"] != "divider"}
        self.prep = {k: int(v["initial_prepared"])
                     for k, v in clocks.items()}
        self.en = {k: int(v["initial_enabled"]) for k, v in clocks.items()}

    def rates(self, parent=None, divider=None, src=None):
        parent = parent or self.parent
        divider = divider or self.divider
        src = src or self.src_rate
        memo = {}

        def rate(cid):
            if cid not in memo:
                if self.c[cid]["kind"] != "divider":
                    memo[cid] = Fraction(src[cid])
                else:
                    memo[cid] = rate(parent[cid]) / divider[cid]
            return memo[cid]

        return {k: rate(k) for k in self.c}

    def children(self, cid):
        return [k for k in self.c if self.parent[k] == cid]

    def ancestors(self, cid):
        out, cur = [], self.parent[cid]
        while cur is not None:
            out.append(cur)
            cur = self.parent[cur]
        return out

    # -- plano exato recursivo: retorna lista de candidatos (changes) --
    # changes: {cid: (parent, divider, src_rate_or_None)}
    def exact_plans(self, cid, want, allow_reparent, depth=0):
        """Candidatos A/B/C p/ rate exata `want` (Fraction) em cid."""
        clk, plans = self.c[cid], []
        if depth > len(self.c):
            return plans
        if clk["kind"] == "fixed_source":
            if want == self.src_rate[cid]:
                plans.append({})
            return plans
        if clk["kind"] == "adjustable_source":
            if want.denominator == 1 and clk["rate_min_hz"] <= want \
                    <= clk["rate_max_hz"] \
                    and (int(want) - clk["rate_min_hz"]) % clk["step_hz"] == 0:
                plans.append({cid: (None, 1, int(want))})
            return plans
        cur_parent = self.parent[cid]
        cur_rates = self.rates()
        for d in clk["div_table"]:  # A: pai atual, rate atual
            if cur_rates[cur_parent] / d == want:
                plans.append({cid: (cur_parent, d, None)})
        if "set_rate_parent" in clk["flags"]:  # B: propagar exato
            for d in clk["div_table"]:
                for sub in self.exact_plans(cur_parent, want * d,
                                            allow_reparent, depth + 1):
                    if sub:
                        plans.append({**sub, cid: (cur_parent, d, None)})
        if allow_reparent and "set_rate_no_reparent" not in clk["flags"]:
            for p in clk["parents"]:  # C: outro pai, rate atual dele
                if p == cur_parent:
                    continue
                for d in clk["div_table"]:
                    if cur_rates[p] / d == want:
                        plans.append({cid: (p, d, None)})
        # dedup preservando ordem A<B<C
        seen, uniq = set(), []
        for pl in plans:
            key = tuple(sorted(pl.items()))
            if key not in seen:
                seen.add(key)
                uniq.append(pl)
        return uniq

    def evaluate(self, cid, changes):
        """None se viavel, senao codigo de rejeicao."""
        parent, divider, src = dict(self.parent), dict(self.divider), \
            dict(self.src_rate)
        for k, (p, d, s) in changes.items():
            parent[k], divider[k] = p, d
            if s is not None:
                src[k] = s
        # set_rate_gate: quem muda divider/source estando habilitado
        for k in changes:
            if "set_rate_gate" in self.c[k]["flags"] and self.en[k] > 0 \
                    and (divider[k] != self.divider[k]
                         or src.get(k) != self.src_rate.get(k)
                         or parent[k] != self.parent[k]):
                return "SET_RATE_GATED_ON"
        before, after = self.rates(), self.rates(parent, divider, src)
        allowed = {cid} | set(self.ancestors(cid)) | set(changes)
        for k in self.c:
            if after[k].denominator != 1:
                return "RATE_NOT_INTEGER"
            if not self.c[k]["rate_min_hz"] <= after[k] \
                    <= self.c[k]["rate_max_hz"]:
                return "RATE_RANGE"
            if after[k] != before[k] and k not in allowed and self.en[k] > 0:
                return "DISTURBS_ENABLED"
        return None

    def apply(self, changes):
        for k, (p, d, s) in changes.items():
            self.parent[k], self.divider[k] = p, d
            if s is not None:
                self.src_rate[k] = s


def check(doc, expect_head=None):
    errors, clocks = _structural(doc)
    head = chain_head(doc) if isinstance(doc, dict) else None
    result = {"verdict": "FAIL", "errors": errors, "flashable": False,
              "hw_percent": 0, "gate_real_closed": False,
              "authorizes_flip": False, "chain_head": head,
              "head_pinned": False, "blocking_criteria": list(BLOCKING),
              "final_rates": {}, "final_parents": {}, "final_dividers": {}}
    if errors:
        return result
    anchor = expect_head if expect_head is not None \
        else doc.get("expect_head")
    if anchor is not None:
        if anchor != head:
            errors.append("ANCHOR_MISMATCH: expect_head != chain_head")
            return result
        result["head_pinned"] = True
        result["blocking_criteria"] = [b for b in BLOCKING
                                       if b != "external_anchor"]

    sim = Sim(clocks)
    init = sim.rates()
    if any(init[k].denominator != 1
           or int(init[k]) != doc["initial_rates"][k] for k in clocks):
        errors.append("INITIAL_RATES: snapshot inicial diverge celula a celula")
        return result
    for k in clocks:
        if not clocks[k]["rate_min_hz"] <= init[k] \
                <= clocks[k]["rate_max_hz"]:
            errors.append(f"RATE_RANGE: inicial {k}={init[k]}")
            return result

    last_t = -1
    for op in doc["ops"]:
        if errors:
            break
        if op["t_us"] < last_t:
            errors.append("TIME_REGRESSION: t_us nao monotonico")
            break
        last_t = op["t_us"]
        cid, kind = op["clock"], op["op"]
        if cid not in clocks:
            errors.append(f"UNKNOWN_CLOCK: {cid}")
            break
        clk, parent = clocks[cid], sim.parent[cid]
        if kind == "prepare":
            if parent is not None and sim.prep[parent] == 0:
                errors.append(f"PREPARE_PARENT_OFF: {cid} pai {parent}")
            else:
                sim.prep[cid] += 1
        elif kind == "unprepare":
            if sim.prep[cid] == 0:
                errors.append(f"UNPREPARE_UNDERFLOW: {cid}")
            elif sim.en[cid] > 0:
                errors.append(f"UNPREPARE_WHILE_ENABLED: {cid}")
            elif any(sim.prep[ch] > 0 for ch in sim.children(cid)):
                errors.append(f"UNPREPARE_WITH_CHILD_PREPARED: {cid}")
            else:
                sim.prep[cid] -= 1
        elif kind == "enable":
            if sim.prep[cid] == 0:
                errors.append(f"ENABLE_WITHOUT_PREPARE: {cid}")
            elif parent is not None and sim.en[parent] == 0:
                errors.append(f"ENABLE_PARENT_OFF: {cid} pai {parent}")
            else:
                sim.en[cid] += 1
        elif kind == "disable":
            if sim.en[cid] == 0:
                errors.append(f"DISABLE_UNDERFLOW: {cid}")
            elif "critical" in clk["flags"]:
                errors.append(f"CRITICAL_DISABLE: {cid}")
            elif any(sim.en[ch] > 0 for ch in sim.children(cid)):
                errors.append(f"DISABLE_WITH_CHILD_ENABLED: {cid}")
            else:
                sim.en[cid] -= 1
        elif kind == "set_parent":
            newp = op["parent"]
            if clk["kind"] != "divider" or newp not in clk["parents"]:
                errors.append(f"PARENT_NOT_ALLOWED: {cid}->{newp}")
            elif newp == parent:
                errors.append(f"PARENT_NOOP: {cid}->{newp}")
            elif sim.en[cid] > 0:
                errors.append(f"SET_PARENT_WHILE_ENABLED: {cid}")
            elif sim.prep[cid] > 0 and sim.prep[newp] == 0:
                errors.append(f"REPARENT_PARENT_UNPREPARED: {cid}->{newp}")
            else:
                code = sim.evaluate(cid, {cid: (newp, sim.divider[cid],
                                                None)})
                if code:
                    errors.append(f"{code}: set_parent {cid}->{newp}")
                else:
                    sim.apply({cid: (newp, sim.divider[cid], None)})
        elif kind == "set_rate":
            want = op["rate_hz"]
            if not is_int(want) or want <= 0:
                errors.append(f"SCHEMA: rate_hz invalida {want!r}")
                break
            if "set_rate_gate" in clk["flags"] and sim.en[cid] > 0:
                errors.append(f"SET_RATE_GATED_ON: {cid}")
                break
            if sim.rates()[cid] == want:
                errors.append(f"RATE_NOOP: {cid} ja em {want}")
                break
            plans = sim.exact_plans(cid, Fraction(want), allow_reparent=True)
            rejections, applied = [], False
            for pl in plans:
                code = sim.evaluate(cid, pl)
                if code is None:
                    sim.apply(pl)
                    applied = True
                    break
                rejections.append(code)
            if applied:
                continue
            # D: round_closest no pai atual (so divider / adjustable)
            if "round_closest" in clk["flags"] and not plans:
                cand = None
                if clk["kind"] == "divider":
                    pr = sim.rates()[parent]
                    opts = sorted((abs(pr / d - want), pr / d, d)
                                  for d in clk["div_table"])
                    cand = {cid: (parent, opts[0][2], None)}
                elif clk["kind"] == "adjustable_source":
                    lo = clk["rate_min_hz"]
                    steps = range(lo, clk["rate_max_hz"] + 1, clk["step_hz"])
                    best = min(steps, key=lambda r: (abs(r - want), r))
                    cand = {cid: (None, 1, best)}
                if cand is not None:
                    code = sim.evaluate(cid, cand)
                    if code is None:
                        sim.apply(cand)
                        continue
                    rejections.append(code)
            # diagnostico fail-closed: por que nao deu?
            if rejections:
                for pref in ("DISTURBS_ENABLED", "SET_RATE_GATED_ON",
                             "RATE_RANGE", "RATE_NOT_INTEGER"):
                    if pref in rejections:
                        errors.append(f"{pref}: set_rate {cid} -> {want}")
                        break
            elif "set_rate_no_reparent" in clk["flags"] and clk["kind"] \
                    == "divider" and any(
                        sim.rates()[p] / d == want
                        for p in clk["parents"] if p != parent
                        for d in clk["div_table"]):
                errors.append(f"NO_REPARENT_BLOCKED: {cid} -> {want} "
                              "so via outro pai")
            elif clk["kind"] == "divider" \
                    and "set_rate_parent" not in clk["flags"] and any(
                        sim.exact_plans(parent, Fraction(want * d),
                                        allow_reparent=False)
                        for d in clk["div_table"]):
                errors.append(f"PARENT_PROPAGATION_NOT_ALLOWED: {cid} "
                              f"-> {want} exige mexer no pai {parent}")
            else:
                errors.append(f"RATE_NOT_ACHIEVABLE: {cid} -> {want}")

    final = sim.rates()
    result["final_rates"] = {k: int(v) if v.denominator == 1 else str(v)
                             for k, v in final.items()}
    result["final_parents"] = dict(sim.parent)
    result["final_dividers"] = dict(sim.divider)
    if errors:
        return result
    # checks finais so com sequencia limpa
    if any(final[k].denominator != 1
           or int(final[k]) != doc["final_rates"][k] for k in clocks):
        errors.append("FINAL_RATES: snapshot final diverge celula a celula")
    elif sim.parent != doc["final_parents"]:
        errors.append("FINAL_PARENTS: snapshot final diverge")
    elif sim.divider != doc["final_dividers"]:
        errors.append("FINAL_DIVIDERS: snapshot final diverge")
    else:
        leaked = [k for k in clocks
                  if (sim.en[k] > 0 or sim.prep[k] > 0)
                  and not ({"critical", "ignore_unused"}
                           & set(clocks[k]["flags"]))]
        # ignore_unused/critical podem ficar; os demais vazam refcount.
        # Pai de critico/ignore_unused ligado e esperado (cadeia viva).
        alive = set()
        for k in clocks:
            if {"critical", "ignore_unused"} & set(clocks[k]["flags"]):
                alive.add(k)
                alive.update(sim.ancestors(k))
        leaked = [k for k in leaked if k not in alive]
        if leaked:
            errors.append(f"FINAL_NOT_QUIESCENT: refcount vazado {leaked}")
    if not errors:
        result["verdict"] = "OFFLINE_PASS_GATE_OPEN"
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("fixture")
    ap.add_argument("--expect-head", default=None)
    args = ap.parse_args(argv)
    with open(args.fixture, encoding="utf-8") as fh:
        doc = json.load(fh)
    res = check(doc, expect_head=args.expect_head)
    print(json.dumps(res, indent=2, sort_keys=True))
    return 0 if res["verdict"] == "OFFLINE_PASS_GATE_OPEN" else 1


if __name__ == "__main__":
    sys.exit(main())
