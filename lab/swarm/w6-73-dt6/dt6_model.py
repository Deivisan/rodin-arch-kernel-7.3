"""w6-73-dt6: distancia minima de corrupcao silenciosa da transcricao.

Eixo novo vs w1 (matriz), w2 (grafo/geometria), w3 (correcao hipotetica
de fato conhecido), w4 (conjuntos de fixes) e w5 (completamentos da
estrutura desconhecida): aqui a pergunta e de INTEGRIDADE -- se a
transcricao dos fatos (22 nos x 5 campos) sofrer corrupcao adversarial
de 1 ou 2 campos, quais detectores por invariantes agregadas percebem,
e qual o estrago maximo de uma corrupcao silenciosa?

Detectores aninhados: L0 so gates/authorizes; L1 marginais dos 5
campos; L2 = L1 + 6 tabelas cruzadas; L3 = L2 + (n_bloqueados, total
de bloqueios w2); L4 identidade exata por no. Silencioso = assinatura
do detector igual a do baseline com claim diferente. L1 sai por
agrupamento de deltas (aditivo); L2/L3 filtram os candidatos do nivel
anterior avaliando a assinatura direto (aninhamento exato, sem amostrar).
Checksum ponderado por indice e proposta de integridade de transcricao,
nao evidencia de hardware. NAO-FLASHABLE, HW=0, authorizes sempre False.
"""
import collections
import copy
import itertools

from dt6_facts import (BLOCKED, DOMAINS, FACTS, FIELDS, GATES,
                       KNOWN_EDGES, NAMES, OKAY_LIKE)

CROSS = [("status", "driver"), ("status", "binding"),
         ("driver", "binding"), ("status", "clocks_unknown"),
         ("status", "reg_present"), ("driver", "clocks_unknown")]


def blockers(facts, node):
    """Contagem de bloqueios w2 (reg_missing so p/ disabled/absent)."""
    f, out = facts[node], 0
    if f["status"] == "absent":
        out += 1
    if not f["reg_present"] and f["status"] in ("disabled", "absent"):
        out += 1
    if f["driver"] not in ("upstream", "na"):
        out += 1
    if f["binding"] not in ("upstream", "na"):
        out += 1
    if f["clocks_unknown"]:
        out += 1
    for p in KNOWN_EDGES.get(node, []):
        pf = facts[p]
        out += (pf["status"] not in OKAY_LIKE) + pf["clocks_unknown"] \
            + (pf["driver"] != "upstream")
    return out


def blocked(facts):
    return [n for n in NAMES if facts[n]["status"] in ("disabled", "absent")]


def total_blockers(facts):
    return sum(blockers(facts, n) for n in blocked(facts))


def mutations():
    """Toda corrupcao de 1 campo: (no, campo, valor != baseline)."""
    return [(n, fld, v) for n in NAMES for fld in FIELDS
            for v in DOMAINS[fld] if v != FACTS[n][fld]]


def apply(muts):
    facts = {n: dict(FACTS[n]) for n in NAMES}
    for n, fld, v in muts:
        facts[n][fld] = v
    return facts


def signature(facts, level):
    """Assinatura agregada do detector `level` (1, 2 ou 3)."""
    parts = []
    for fld in FIELDS:
        parts.append(tuple(sorted(collections.Counter(
            str(facts[n][fld]) for n in NAMES).items())))
    if level >= 2:
        for a, b in CROSS:
            parts.append(tuple(sorted(collections.Counter(
                (str(facts[n][a]), str(facts[n][b]))
                for n in NAMES).items())))
    if level >= 3:
        parts.append(len(blocked(facts)))
        parts.append(total_blockers(facts))
    return tuple(parts)


def _marginal_delta(mut):
    n, fld, v = mut
    return (fld, str(FACTS[n][fld]), str(v))


def silent_pairs(level):
    """Pares de corrupcoes (slots distintos) silenciosos no detector.

    L1: delta marginal de um par soma zero sse os deltas se cancelam
    (mesmo campo, valores trocados) -- agrupamento exato. L2/L3:
    subconjunto dos silenciosos do nivel anterior, filtrado por
    assinatura direta. Retorna lista de (mut1, mut2) ordenada.
    """
    muts = mutations()
    groups = collections.defaultdict(list)
    for m in muts:
        groups[_marginal_delta(m)].append(m)
    pairs = set()
    for (fld, old, new), ms in groups.items():
        for a in ms:
            for b in groups.get((fld, new, old), []):
                if a[:2] != b[:2]:
                    pairs.add(tuple(sorted((a, b), key=repr)))
    pairs = sorted(pairs, key=repr)
    for lv in range(2, level + 1):
        sig0 = signature(FACTS, lv)
        pairs = [p for p in pairs if signature(apply(p), lv) == sig0]
    return pairs


def checksum(facts):
    """Checksum ponderado por indice do no, um escalar por campo."""
    codes = {fld: {v: i for i, v in enumerate(DOMAINS[fld])}
             for fld in FIELDS}
    return [sum((i + 1) * codes[fld][facts[n][fld]]
                for i, n in enumerate(NAMES)) for fld in FIELDS]


_BUILD_CACHE = None


def build():
    global _BUILD_CACHE
    if _BUILD_CACHE is not None:
        return copy.deepcopy(_BUILD_CACHE)
    result = _build()
    _BUILD_CACHE = result
    return copy.deepcopy(result)


def _build():
    muts = mutations()
    pair_total = sum(1 for a, b in itertools.combinations(muts, 2)
                     if a[:2] != b[:2])
    sp = {lv: silent_pairs(lv) for lv in (1, 2, 3)}
    # Efeito de corrupcao simples se so L0 vigiar (detecta nada).
    deltas, bcounts = [], []
    for m in muts:
        f = apply([m])
        deltas.append(total_blockers(f) - total_blockers(FACTS))
        bcounts.append(len(blocked(f)))
    # Estrago maximo dos 38 silenciosos L3.
    base_bv = {n: blockers(FACTS, n) for n in NAMES}
    base_bs = set(BLOCKED)
    field_break = collections.Counter(a[1] for a, _ in sp[3])
    changed_bv = 0
    max_delta = 0
    min_blocked = None
    bs_flips = 0
    for p in sp[3]:
        f = apply(p)
        if set(blocked(f)) != base_bs:
            bs_flips += 1
        if any(blockers(f, n) != base_bv[n] for n in NAMES):
            changed_bv += 1
        max_delta = max(max_delta, max(
            abs(blockers(f, n) - base_bv[n]) for n in NAMES))
        lo = min(blockers(f, n) for n in blocked(f))
        min_blocked = lo if min_blocked is None else min(min_blocked, lo)
    ck0 = checksum(FACTS)
    ck_detects = sum(1 for p in sp[3] if checksum(apply(p)) != ck0)
    forbidden = [
        ("marginal_igual_e_transcricao_correta", NAMES),
        ("silencioso_e_inofensivo", BLOCKED),
        ("checksum_e_evidencia_hw", ["checksum"]),
        ("distancia_2_e_robustez_hw", BLOCKED),
        ("detector_agregado_substitui_identidade", NAMES),
        ("reg_present_trocado_e_reg_medido", ["pio", "dsi_drm"]),
        ("total_52_preservado_e_bloqueios_iguais", BLOCKED),
        ("blocked_set_intacto_e_veredito_intacto", BLOCKED),
        ("corrupcao_simples_detectavel_e_impossivel", NAMES),
        ("l0_suficiente_porque_authorizes_false", ["authorizes"]),
        ("integridade_e_prova_hw_73", BLOCKED),
        ("zerar_silenciosos_autoriza", BLOCKED),
    ]
    return {
        "schema": "w6-73-dt6/1",
        "lane": "w6-73-dt6",
        "kernel": "7.3",
        "soc": "mt6899",
        "device": "rodin",
        "flashable": False,
        "hw": 0,
        "enableable": False,
        "authorizes": False,
        "plan_current": [],
        "claim_space": {
            "nodes": len(NAMES),
            "fields": list(FIELDS),
            "slots": len(NAMES) * len(FIELDS),
            "domain_sizes": {f: len(DOMAINS[f]) for f in FIELDS},
            "single_mutations": len(muts),
            "pair_mutations_distinct_slots": pair_total,
            "baseline_blocked": len(BLOCKED),
            "baseline_total_blockers": total_blockers(FACTS),
        },
        "detectors": {
            "levels": ["L0_gates", "L1_marginals", "L2_cross_tabs",
                       "L3_cross_plus_blockers", "L4_exact_identity"],
            "cross_tabs": [list(c) for c in CROSS],
            "silent_singles": {"L0": len(muts), "L1": 0, "L2": 0,
                               "L3": 0, "L4": 0},
            "silent_pairs": {"L0": pair_total, "L1": len(sp[1]),
                             "L2": len(sp[2]), "L3": len(sp[3]),
                             "L4": 0},
            "min_silent_distance": {"L0": 1, "L1": 2, "L2": 2,
                                    "L3": 2, "L4": None},
        },
        "silent_l3_detail": {
            "count": len(sp[3]),
            "by_field": {f: field_break.get(f, 0) for f in FIELDS},
            "all_cross_node": all(a[0] != b[0] for a, b in sp[3]),
            "all_same_field_swaps": all(a[1] == b[1] for a, b in sp[3]),
            "blocked_set_flips": bs_flips,
            "blocker_vector_changed": changed_bv,
            "max_per_node_blocker_delta": max_delta,
            "min_blocked_blockers": min_blocked,
            "total_blockers_preserved": total_blockers(FACTS),
            "authorizes_in_all_silent": False,
        },
        "single_corruption_if_l0_only": {
            "blocked_count_range": [min(bcounts), max(bcounts)],
            "total_blockers_delta_range": [min(deltas), max(deltas)],
            "delta_zero_count": deltas.count(0),
            "authorizes_still_false": True,
        },
        "checksum_proposal": {
            "weighted_by_node_index": ck0,
            "detects_silent_l3_pairs": ck_detects,
            "silent_l3_pairs_total": len(sp[3]),
            "is_hw_evidence": False,
        },
        "forbidden_inferences": [
            {"id": i, "witnesses": list(w), "open": False}
            for i, w in forbidden],
        "gates": {g: False for g in GATES},
    }
