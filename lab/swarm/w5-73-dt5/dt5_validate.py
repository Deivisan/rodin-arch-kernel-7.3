"""Validacao fail-closed w5-73-dt5: recomputa e exige igualdade exata.

Tipos estritos: bool nao e int, "false" nao e False, float nao e int,
chaves exatas em todos os niveis, listas ordenadas como o modelo.
Travas semanticas independentes da recomputacao: nenhum completamento
desbloqueia, fracao aciclica estritamente entre 0 e 1, incerteza > 0,
gates fechados, inferencias proibidas fechadas, authorizes False.
"""
from dt5_model import build

TOP = {"schema", "lane", "kernel", "soc", "device", "flashable", "hw",
       "enableable", "authorizes", "plan_current", "facts_summary",
       "completions", "invariants", "contingent", "evidence_needed",
       "forbidden_inferences", "gates"}


def _strict_eq(a, b, path, errs):
    if type(a) is not type(b):
        errs.append(f"{path}: tipo {type(a).__name__}!={type(b).__name__}")
        return
    if isinstance(b, dict):
        if set(a) != set(b):
            errs.append(f"{path}: chaves {sorted(set(a) ^ set(b))}")
            return
        for k in b:
            _strict_eq(a[k], b[k], f"{path}.{k}", errs)
    elif isinstance(b, list):
        if len(a) != len(b):
            errs.append(f"{path}: len {len(a)}!={len(b)}")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _strict_eq(x, y, f"{path}[{i}]", errs)
    elif a != b:
        errs.append(f"{path}: {a!r}!={b!r}")


def validate(design):
    """Retorna lista de erros (vazia = ok). Nunca autoriza nada."""
    errs = []
    if not isinstance(design, dict):
        return ["design nao e objeto"]
    if set(design) != TOP:
        return [f"chaves topo {sorted(set(design) ^ TOP)}"]
    # Travas semanticas antes da igualdade (defesa em profundidade).
    if type(design.get("hw")) is not int or design["hw"] != 0:
        errs.append("hw nao e int 0")
    for k in ("flashable", "enableable", "authorizes"):
        if design.get(k) is not False:
            errs.append(f"{k} nao e False")
    if design.get("plan_current") != []:
        errs.append("plan_current nao vazio")
    inv = design.get("invariants") or {}
    if isinstance(inv, dict):
        if inv.get("unblocked_in_some_completion") != 0:
            errs.append("alguem desbloqueia em algum completamento")
        if inv.get("authorizes_in_all_completions") is not False:
            errs.append("authorizes em completamento")
        if inv.get("prova_hw_73") != 0:
            errs.append("prova_hw_73!=0")
        rng = inv.get("per_node_blocker_range") or {}
        if isinstance(rng, dict):
            for n, r in rng.items():
                if not (isinstance(r, list) and len(r) == 2
                        and type(r[0]) is int and type(r[1]) is int
                        and 0 < r[0] <= r[1]):
                    errs.append(f"range invalido {n}: {r!r}")
    comp = design.get("completions") or {}
    if isinstance(comp, dict):
        if not (type(comp.get("uncertainty_bits")) is int
                and comp["uncertainty_bits"] > 0):
            errs.append("incerteza nao positiva")
        fr = comp.get("acyclic_fraction")
        if not (isinstance(fr, list) and len(fr) == 2
                and all(type(x) is int for x in fr)
                and 0 < fr[0] < fr[1]):
            errs.append("fracao aciclica fora de (0,1)")
        if comp.get("empty_completion_blockers", 0) <= 0:
            errs.append("completamento vazio sem bloqueios")
    gates = design.get("gates") or {}
    if isinstance(gates, dict) and any(v is not False
                                       for v in gates.values()):
        errs.append("gate aberto")
    for fi in design.get("forbidden_inferences") or []:
        if not isinstance(fi, dict) or fi.get("open") is not False:
            errs.append("inferencia proibida aberta")
    _strict_eq(design, build(), "$", errs)
    return errs


def evaluate_enable(design):
    return False


def authorizes(design):
    return False
