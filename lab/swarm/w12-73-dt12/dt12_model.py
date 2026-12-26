"""Modelo dt12: cobertura dos 44 fixes e prova de flip unico.

Desbloqueio (no modelo) e conjuncao estrita: todos os fixes que
cobrem o no fechados E todos os gates abertos E hw>0. Logo nenhum
flip unico -- de fix, de gate ou de hw -- desbloqueia no algum, e
nem fechar os 44 fixes autoriza (schema nao e evidencia).
"""
from collections import Counter

from dt12_facts import BLOCKED, FIXES, FORBIDDEN, GATES, SCHEMA_DRAFT


def coverage():
    c = Counter()
    for f in FIXES:
        c.update(f["applies_to"])
    return {n: c[n] for n in BLOCKED}


def _authorizes(closed_fixes, open_gates, hw):
    return (
        len(closed_fixes) == len(FIXES)
        and len(open_gates) == len(GATES)
        and hw > 0
    )


def _unlocked(closed_fixes, open_gates, hw):
    if not _authorizes(closed_fixes, open_gates, hw):
        return []
    return list(BLOCKED)


def single_flips():
    """Todo flip unico possivel: 44 fixes + 8 gates + hw."""
    out = []
    for f in FIXES:
        out.append({
            "flip": f["id"], "kind": "fix",
            "remaining_locked": len(FIXES) - 1,
            "nodes_unlocked": _unlocked({f["id"]}, set(), 0),
            "authorizes": _authorizes({f["id"]}, set(), 0),
        })
    for g in GATES:
        out.append({
            "flip": g, "kind": "gate", "remaining_locked": len(FIXES),
            "nodes_unlocked": _unlocked(set(), {g}, 0),
            "authorizes": _authorizes(set(), {g}, 0),
        })
    out.append({
        "flip": "hw", "kind": "hw", "remaining_locked": len(FIXES),
        "nodes_unlocked": _unlocked(set(), set(), 1),
        "authorizes": _authorizes(set(), set(), 1),
    })
    return out


def build_design():
    cov = coverage()
    flips = single_flips()
    cats = Counter(f["category"] for f in FIXES)
    all44 = {f["id"] for f in FIXES}
    return {
        "lane": "w12-73-dt12",
        "flashable": False,
        "enableable": False,
        "authorizes": False,
        "hw": 0,
        "plan_current": [],
        "blocked_nodes": list(BLOCKED),
        "gates": {g: False for g in GATES},
        "schema_draft": SCHEMA_DRAFT,
        "fixes": [dict(f, applies_to=list(f["applies_to"])) for f in FIXES],
        "fixes_total": len(FIXES),
        "fixes_locked": sum(1 for f in FIXES if f["locked"]),
        "fixes_by_category": dict(sorted(cats.items())),
        "coverage_per_node": cov,
        "coverage_min": min(cov.values()),
        "coverage_max": max(cov.values()),
        "min_flips_to_unlock_any_node_schema_only": min(cov.values()),
        "single_flips": flips,
        "single_flips_total": len(flips),
        "single_flip_unlocks": sum(1 for x in flips if x["nodes_unlocked"]),
        "all_44_closed_authorizes": _authorizes(all44, set(), 0),
        "all_44_and_gates_hw0_authorizes": _authorizes(all44, set(GATES), 0),
        "schema_is_hw_evidence": False,
        "forbidden_inferences": list(FORBIDDEN),
        "forbidden_open": [],
    }
