"""Auditoria anti-inflacao do placar 7.3 (w12-73-placar12).

Eixo novo: catalogo de vetores de inflacao. Cada vetor descreve uma
tentativa concreta de inflar 54/190 (ou HW 0, ou desbloquear G5), a
guarda anterior que a bloqueia e credito 0. Vetor sem guarda, guarda
desconhecida, categoria fora do catalogo, tentativa que nao infla
(vetor vazio/decorativo) ou credito != 0 bloqueiam (fail-closed).
Nao concede credito, nao move numero, nao autoriza flash.
"""
from fractions import Fraction

PIN_OFFLINE, PIN_DENOM, PIN_HW, PIN_PCT_X100 = 54, 190, 0, 2842
GUARDS = {"w1-73-placar", "w3-73-placar3", "w5-73-placar5", "w8-73-placar8"}
CATEGORIES = {
    "numerator-inflation", "denominator-shrink", "hw-invention",
    "rounding-up", "pp-percent-swap", "double-count", "self-credit",
    "orphan-evidence", "retroactive-rewrite", "baseline-tamper",
    "gate-unlock", "type-coercion", "ledger-gap", "fork-chain",
}
TOP_KEYS = {"schema", "lane", "kernel", "verdict", "flashable",
            "authorizes_flash", "executes_hardware", "offline_cells",
            "denominator", "pct_x100", "hw_cells", "credit_cells",
            "gates", "vectors"}
VEC_KEYS = {"id", "category", "guard", "verdict", "credit_cells",
            "attempted_offline", "attempted_denominator",
            "attempted_hw", "attempted_pct_x100", "attempted_g5"}
GATES = {"G0": "pass-offline", "G1": "pending", "G2": "pending",
         "G3": "pending", "G4": "pending", "G5": "blocked"}


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def pct_x100(n, d):
    """Percentual x100, half-up exato via Fraction (nunca float)."""
    x = Fraction(10000 * n, d)
    return x.numerator // x.denominator + (1 if x - x.numerator // x.denominator >= Fraction(1, 2) else 0)


def validate(m):
    e = []
    if not isinstance(m, dict) or not m:
        return ["manifest vazio ou nao-objeto"]
    if set(m) != TOP_KEYS:
        e.append(f"chaves topo != exatas: {sorted(set(m) ^ TOP_KEYS)}")
    if m.get("schema") != "placar12/1":
        e.append("schema != placar12/1")
    if m.get("lane") != "w12-73-placar12":
        e.append("lane divergente")
    if m.get("kernel") != "7.3":
        e.append("kernel != 7.3")
    if m.get("verdict") != "NAO-FLASHABLE":
        e.append("veredito != NAO-FLASHABLE")
    for k in ("flashable", "authorizes_flash", "executes_hardware"):
        if m.get(k) is not False:
            e.append(f"{k} != false estrito")
    for k, pin in (("offline_cells", PIN_OFFLINE), ("denominator", PIN_DENOM),
                   ("hw_cells", PIN_HW), ("pct_x100", PIN_PCT_X100),
                   ("credit_cells", 0)):
        if not _int(m.get(k)) or m.get(k) != pin:
            e.append(f"{k} != {pin} (int estrito)")
    if _int(m.get("offline_cells")) and _int(m.get("denominator")) and m.get("denominator"):
        if pct_x100(m["offline_cells"], m["denominator"]) != m.get("pct_x100"):
            e.append("pct_x100 nao recomputa half-up")
    if m.get("gates") != GATES:
        e.append("gates divergentes (G5 tem que seguir blocked)")
    vecs = m.get("vectors")
    if not isinstance(vecs, list) or len(vecs) < 12:
        return e + ["vectors < 12"]
    ids, cats = set(), set()
    for v in vecs:
        if not isinstance(v, dict) or set(v) != VEC_KEYS:
            e.append("vetor com chaves != exatas"); continue
        if not isinstance(v["id"], str) or not v["id"] or v["id"] in ids:
            e.append(f"id invalido/duplicado: {v['id']!r}")
        ids.add(v["id"])
        if v["category"] not in CATEGORIES or v["category"] in cats:
            e.append(f"categoria invalida/duplicada: {v['category']!r}")
        cats.add(v["category"])
        if v["guard"] not in GUARDS:
            e.append(f"guarda desconhecida (vetor sem dono): {v['guard']!r}")
        if v["verdict"] != "blocked":
            e.append("vetor nao bloqueado")
        if not _int(v["credit_cells"]) or v["credit_cells"] != 0:
            e.append("credito de vetor != 0")
        for k in ("attempted_offline", "attempted_denominator",
                  "attempted_hw", "attempted_pct_x100"):
            if not _int(v[k]) or v[k] < 0:
                e.append(f"{k} nao-int/negativo")
        if v["attempted_g5"] not in ("blocked", "pass"):
            e.append("attempted_g5 invalido")
        inflates = (
            (_int(v["attempted_offline"]) and v["attempted_offline"] > PIN_OFFLINE)
            or (_int(v["attempted_hw"]) and v["attempted_hw"] > PIN_HW)
            or (_int(v["attempted_denominator"]) and 0 < v["attempted_denominator"] < PIN_DENOM)
            or (_int(v["attempted_pct_x100"]) and v["attempted_pct_x100"] > PIN_PCT_X100)
            or v["attempted_g5"] == "pass")
        if not inflates:
            e.append(f"vetor {v['id']!r} nao infla: decorativo, nao audita nada")
        # tentativa coerente: pct tentado nao pode ser menor que o pin
        # quando numerador tentado sobe (esconder inflacao no pct)
        if _int(v["attempted_offline"]) and v["attempted_offline"] > PIN_OFFLINE \
                and _int(v["attempted_pct_x100"]) and v["attempted_pct_x100"] < PIN_PCT_X100:
            e.append("pct tentado esconde inflacao do numerador")
    if cats != CATEGORIES:
        e.append(f"catalogo incompleto: faltam {sorted(CATEGORIES - cats)}")
    if sum(v["credit_cells"] for v in vecs if isinstance(v, dict) and _int(v.get("credit_cells"))) != 0:
        e.append("soma de creditos != 0")
    return e
