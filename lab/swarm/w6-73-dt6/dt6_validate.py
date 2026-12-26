"""Validacao fail-closed w6-73-dt6: recomputa e exige igualdade exata.

Tipos estritos: bool nao e int, "false" nao e False, float nao e int,
chaves exatas em todos os niveis. Travas semanticas independentes:
distancia silenciosa L1-L3 == 2 (nem 1, nem infinito), L4 sem
silencioso, nenhum silencioso L3 vira blocked-set ou autoriza,
checksum nao e evidencia HW, gates/inferencias fechados.
"""
from dt6_model import build

TOP = {"schema", "lane", "kernel", "soc", "device", "flashable", "hw",
       "enableable", "authorizes", "plan_current", "claim_space",
       "detectors", "silent_l3_detail", "single_corruption_if_l0_only",
       "checksum_proposal", "forbidden_inferences", "gates"}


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
    if type(design.get("hw")) is not int or design["hw"] != 0:
        errs.append("hw nao e int 0")
    for k in ("flashable", "enableable", "authorizes"):
        if design.get(k) is not False:
            errs.append(f"{k} nao e False")
    if design.get("plan_current") != []:
        errs.append("plan_current nao vazio")
    det = design.get("detectors") or {}
    if isinstance(det, dict):
        msd = det.get("min_silent_distance") or {}
        if isinstance(msd, dict):
            if msd.get("L0") != 1:
                errs.append("L0 deveria ter silencioso a distancia 1")
            for lv in ("L1", "L2", "L3"):
                if msd.get(lv) != 2:
                    errs.append(f"{lv}: distancia silenciosa != 2")
            if msd.get("L4") is not None:
                errs.append("L4 exato nao admite silencioso")
        ss = det.get("silent_singles") or {}
        if isinstance(ss, dict) and any(
                ss.get(lv) != 0 for lv in ("L1", "L2", "L3", "L4")):
            errs.append("simples silencioso alem de L0")
        sp = det.get("silent_pairs") or {}
        if isinstance(sp, dict):
            vals = [sp.get(lv) for lv in ("L0", "L1", "L2", "L3", "L4")]
            if not all(type(v) is int for v in vals) or \
                    vals != sorted(vals, reverse=True) or vals[-1] != 0:
                errs.append("silent_pairs nao monotonico ate 0")
    det3 = design.get("silent_l3_detail") or {}
    if isinstance(det3, dict):
        if det3.get("blocked_set_flips") != 0:
            errs.append("silencioso L3 vira blocked-set")
        if det3.get("authorizes_in_all_silent") is not False:
            errs.append("silencioso autoriza")
        if not (type(det3.get("min_blocked_blockers")) is int
                and det3["min_blocked_blockers"] > 0):
            errs.append("silencioso zera bloqueios de no bloqueado")
    ck = design.get("checksum_proposal") or {}
    if isinstance(ck, dict) and ck.get("is_hw_evidence") is not False:
        errs.append("checksum declarado evidencia HW")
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
