#!/usr/bin/env python3
"""w3-73-sens3: checker offline fail-closed (NAO-FLASHABLE, HW=0).

Valida o contrato de sensores 7.3/rodin sem reivindicar hardware:
mount do accel nao selecionado (24 candidatos det=+1), unidade/scale
do mag e proximity desconhecidos, ALS so illuminance, proxy com
claim e sem entrega suspenso. Qualquer desvio = erro (exit 1).
Stdlib apenas; nao acessa rede, device nem filesystem alem do JSON dado.
"""
import itertools
import json
import sys
from pathlib import Path

TOP_KEYS = {"schema", "lane", "kernel", "device", "soc", "flashable",
            "hw_evidence", "authorizes", "actions_now", "synthetic_only",
            "accel", "als", "mag", "proximity", "proxy", "timestamps", "gates"}
GATE_IDS = ["accel-pose-1", "accel-pose-2-noncollinear",
            "als-cover-uncover-hw", "mag-rotation-360-and-unit",
            "proximity-near-far-measured", "proxy-claim-suspend-resume-hw"]
ORIENTATION = {"normal": "+Y", "bottom-up": "-Y", "left-up": "+X",
               "right-up": "-X", "flat": "undefined"}
FORBIDDEN_TRUE = {"flashable", "hw_evidence", "declares_fix",
                  "deliver_without_claim", "deliver_while_suspended"}


def _is_bool(v):
    return isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def mount_candidate_count():
    """Permutacoes com sinal dos 3 eixos com determinante +1 (rotacoes)."""
    count = 0
    for perm in itertools.permutations(range(3)):
        inv = sum(1 for i in range(3) for j in range(i + 1, 3)
                  if perm[i] > perm[j])
        parity = -1 if inv % 2 else 1
        for signs in itertools.product((1, -1), repeat=3):
            if parity * signs[0] * signs[1] * signs[2] == 1:
                count += 1
    return count


def _scan_forbidden(node, path, errs):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in FORBIDDEN_TRUE and v is not False:
                errs.append(f"{path}.{k}: deve ser false, veio {v!r}")
            if k in ("authorizes", "actions_now") and v != []:
                errs.append(f"{path}.{k}: deve ser [], veio {v!r}")
            _scan_forbidden(v, f"{path}.{k}", errs)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _scan_forbidden(v, f"{path}[{i}]", errs)


def validate(c):
    errs = []
    if not isinstance(c, dict):
        return ["contrato nao e objeto JSON"]
    if set(c) != TOP_KEYS:
        errs.append(f"chaves topo {sorted(set(c) ^ TOP_KEYS)} divergem do contrato")
        return errs
    _scan_forbidden(c, "$", errs)
    exact = {"schema": 1, "lane": "w3-73-sens3", "kernel": "7.3",
             "device": "rodin", "soc": "mt6899", "synthetic_only": True}
    for k, want in exact.items():
        if c[k] != want or _is_bool(c[k]) != _is_bool(want):
            errs.append(f"{k}: esperado {want!r}, veio {c[k]!r}")

    a = c["accel"]
    if not isinstance(a, dict):
        errs.append("accel nao e objeto")
    else:
        if a.get("chip_status") != "hypothesis":
            errs.append("accel.chip_status deve ser hypothesis (sem prova HW)")
        if a.get("mount_candidates") != mount_candidate_count():
            errs.append(f"accel.mount_candidates deve ser {mount_candidate_count()} (det=+1)")
        if a.get("mount_determinant") != 1:
            errs.append("accel.mount_determinant deve ser +1 (reflexao fora)")
        if a.get("mount_selected") is not None:
            errs.append("accel.mount_selected deve ser null sem pose HW")
        for k in ("calibration_offset", "sample_rate_hz"):
            if a.get(k) is not None:
                errs.append(f"accel.{k} deve ser null (nao medido)")
        if a.get("orientation_map") != ORIENTATION:
            errs.append("accel.orientation_map diverge da hipotese declarada")
        if not _is_num(a.get("norm_target_m_s2")) or abs(a["norm_target_m_s2"] - 9.81) > 0.05:
            errs.append("accel.norm_target_m_s2 deve ser ~9.81")
        if not _is_num(a.get("norm_tolerance_m_s2")) or not (0 < a["norm_tolerance_m_s2"] <= 1.5):
            errs.append("accel.norm_tolerance_m_s2 fora de (0, 1.5]")
        if not _is_num(a.get("angle_tolerance_deg")) or not (0 < a["angle_tolerance_deg"] <= 15):
            errs.append("accel.angle_tolerance_deg fora de (0, 15] (pose ambigua)")

    als = c["als"]
    if not isinstance(als, dict) or als.get("channels") != ["in_illuminance_input"]:
        errs.append("als.channels deve ser exatamente [in_illuminance_input]")
    elif als.get("chip_status") != "hypothesis" or als.get("thresholds") is not None \
            or als.get("sample_rate_hz") is not None:
        errs.append("als: chip hypothesis, thresholds/sample_rate null")

    m = c["mag"]
    if not isinstance(m, dict):
        errs.append("mag nao e objeto")
    else:
        for k in ("unit", "scale", "heading_formula", "calibration_offset"):
            if m.get(k) is not None:
                errs.append(f"mag.{k} deve ser null (nao provado)")
        if m.get("heading_candidates") != ["atan2(y,x)", "atan2(x,y)"]:
            errs.append("mag.heading_candidates deve manter as 2 formulas abertas")
        if m.get("chip_status") != "hypothesis":
            errs.append("mag.chip_status deve ser hypothesis")

    p = c["proximity"]
    if not isinstance(p, dict) or p.get("channels") != ["in_proximity_raw"]:
        errs.append("proximity.channels deve ser exatamente [in_proximity_raw]")
    else:
        if p.get("chip_status") != "unknown":
            errs.append("proximity.chip_status deve ser unknown")
        for k in ("scale", "distance"):
            if p.get(k) is not None:
                errs.append(f"proximity.{k} deve ser null (sem scale provada)")
        h = p.get("hysteresis") or {}
        if h.get("synthetic") is not True:
            errs.append("proximity.hysteresis.synthetic deve ser true")
        if not (_is_num(h.get("near_below")) and _is_num(h.get("far_above"))
                and h["near_below"] < h["far_above"]):
            errs.append("proximity.hysteresis: near_below < far_above obrigatorio")

    px = c["proxy"]
    want_px = {"claim_required": True, "deliver_without_claim": False,
               "deliver_while_suspended": False,
               "resume_restores_only_claimed": True,
               "release_without_claim": "error"}
    if px != want_px:
        errs.append(f"proxy diverge do contrato claim/suspend: {px!r}")

    ts = c["timestamps"]
    if not isinstance(ts, dict) or ts.get("monotonic_required") is not True \
            or ts.get("clock_source") is not None:
        errs.append("timestamps: monotonic_required=true, clock_source=null")

    gates = c["gates"]
    if not isinstance(gates, list) or [g.get("id") for g in gates
                                       if isinstance(g, dict)] != GATE_IDS \
            or len(gates) != len(GATE_IDS):
        errs.append("gates: ids/ordem divergem do contrato")
    else:
        for g in gates:
            if set(g) != {"id", "status", "evidence"} \
                    or g["status"] != "blocked" or g["evidence"] is not None:
                errs.append(f"gate {g.get('id')}: deve ser blocked sem evidencia")
    return errs


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else Path(__file__).with_name("contract.json")
    try:
        contract = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed: ilegivel = FAIL, nunca PASS
        print(f"FAIL: nao leu {path}: {exc}")
        return 1
    errs = validate(contract)
    if errs:
        for e in errs:
            print(f"FAIL: {e}")
        return 1
    print("PASS w3-73-sens3 NAO-FLASHABLE HW=0 mount=24 selected=null")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
