#!/usr/bin/env python3
"""Checker fail-closed do ledger de deltas do placar 7.3 (w3-73-placar3).

NAO-FLASHABLE. Diferente do pin da w1 (score == baseline) e do intake da
w6 (candidata pronta p/ registro), esta lane audita o *movimento*:
current.offline == baseline.offline + sum(delta.cells), celula a celula,
sem dupla contagem. Baseline pinada: offline 54/190 = 28.42%, HW 0/190.
Delta de HW e sempre FAIL (G5 blocked, zero prova HW no 7.3); credito
exige lane-fonte distinta desta, re-auditoria por lane distinta da fonte,
evidencia rc=0 com sha256 completo e cell_ids unicos no ledger inteiro.
Retracao (cells<0) exige motivo. Qualquer desvio/tipo frouxo = FAIL.
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

LANE = "w3-73-placar3"
BASELINE = {"offline_numerator": 54, "denominator": 190,
            "offline_percent": 28.42, "hw_numerator": 0, "hw_percent": 0}
SUBSYSTEMS = ["boot-dt", "clocks", "pinctrl", "iommu-smi", "display", "gpu",
              "touch", "audio", "modem-ccci", "wifi-bt", "camera", "sensores",
              "termica-lvts", "charger", "usb", "ufs", "suspend",
              "opp-cpufreq", "nfc", "fingerprint", "gps-connsys"]
FORBIDDEN = ["flash", "reboot", "ufs-write", "gpt-write", "dl0-playback"]
GATE_STATUS = {"G0": "pass-offline", "G1": "pending", "G2": "pending",
               "G3": "pending", "G4": "pending", "G5": "blocked"}
TOP_KEYS = {"lane", "kernel_target", "device", "soc", "claimed_verdict",
            "flashable", "authorizes_flash", "executes_hardware",
            "forbidden_actions", "baseline", "current", "subsystems",
            "gates", "deltas"}
SCORE_KEYS = {"offline_numerator", "denominator", "offline_percent",
              "hw_numerator", "hw_percent"}
DELTA_KEYS = {"id", "kind", "axis", "subsystem", "cells", "cell_ids",
              "source_lane", "reaudited_by", "recorded_at", "reason",
              "evidence"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
LANE_RE = re.compile(r"^w\d+-73-[a-z0-9][a-z0-9-]*$")
DELTA_ID_RE = re.compile(r"^d-\d{3,}$")
CELL_RE = re.compile(r"^([a-z0-9-]+):(\d{2})$")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def check_evidence(ev, where, errs):
    if not isinstance(ev, list) or not ev:
        errs.append(f"{where}: evidence vazia/nao-lista (fail-closed)")
        return
    for i, e in enumerate(ev):
        w = f"{where}.evidence[{i}]"
        if not isinstance(e, dict) or set(e) != {"kind", "ref", "rc", "sha256"}:
            errs.append(f"{w}: chaves invalidas")
            continue
        if e["kind"] not in ("doc", "test", "build", "dtc", "qemu"):
            errs.append(f"{w}: kind desconhecido {e['kind']!r}")
        ref = e["ref"]
        if not isinstance(ref, str) or not ref or ref.startswith("/") \
                or ".." in ref.split("/") or "://" in ref:
            errs.append(f"{w}: ref nao-relativa/invalida {ref!r}")
        if not is_int(e["rc"]) or e["rc"] != 0:
            errs.append(f"{w}: rc != 0: {e['rc']!r}")
        # Ledger nao aceita sha null: movimento sem prova pinada nao conta.
        if not (isinstance(e["sha256"], str) and SHA_RE.match(e["sha256"])):
            errs.append(f"{w}: sha256 ausente/curto/invalido")


def check_score(b, where, errs):
    if not isinstance(b, dict) or set(b) != SCORE_KEYS:
        errs.append(f"{where}: chaves invalidas")
        return False
    ok = True
    for k in ("offline_numerator", "denominator", "hw_numerator"):
        if not is_int(b[k]):
            errs.append(f"{where}.{k}: nao e int estrito: {b[k]!r}")
            ok = False
    for k in ("offline_percent", "hw_percent"):
        if not is_num(b[k]):
            errs.append(f"{where}.{k}: nao e numero estrito: {b[k]!r}")
            ok = False
    if not ok:
        return False
    if b["denominator"] != BASELINE["denominator"]:
        errs.append(f"{where}.denominator != 190 pinado: {b['denominator']}")
        ok = False
    if not 0 <= b["offline_numerator"] <= b["denominator"]:
        errs.append(f"{where}.offline_numerator fora de [0,190]")
        ok = False
    if b["hw_numerator"] != 0 or b["hw_percent"] != 0:
        errs.append(f"{where}: HW != 0 (sem prova HW 7.3, G5 blocked)")
        ok = False
    if b["offline_percent"] != round(100 * b["offline_numerator"] / 190, 2):
        errs.append(f"{where}.offline_percent nao recomputa: "
                    f"{b['offline_percent']!r}")
        ok = False
    return ok


def check(m):
    errs = []
    if not isinstance(m, dict):
        return ["manifesto nao e objeto"]
    if set(m) != TOP_KEYS:
        errs.append(f"top: chaves {sorted(set(m) ^ TOP_KEYS)}")
        return errs
    if m["lane"] != LANE:
        errs.append(f"lane != {LANE}: {m['lane']!r}")
    if m["kernel_target"] != "7.3" or m["device"] != "rodin" \
            or m["soc"] != "MT6899":
        errs.append("kernel/device/soc divergente de 7.3/rodin/MT6899")
    if m["claimed_verdict"] != "NAO-FLASHABLE":
        errs.append(f"claimed_verdict != NAO-FLASHABLE: {m['claimed_verdict']!r}")
    for k in ("flashable", "authorizes_flash", "executes_hardware"):
        if m[k] is not False:
            errs.append(f"{k} is not False: {m[k]!r}")
    if m["forbidden_actions"] != FORBIDDEN:
        errs.append("forbidden_actions diverge da lista pinada")
    if m["subsystems"] != SUBSYSTEMS:
        errs.append("subsystems != matriz exata de 21 (ordem inclusa)")
    # Gates: exatos; delta offline nunca fecha gate nem desbloqueia G5.
    gates = m["gates"]
    if not isinstance(gates, list) or len(gates) != 6:
        errs.append("gates: nao sao 6")
    else:
        for g in gates:
            if not isinstance(g, dict) or set(g) != {"id", "status"}:
                errs.append(f"gate chaves invalidas: {g!r}")
            elif GATE_STATUS.get(g["id"]) != g["status"]:
                errs.append(f"gate {g['id']!r} status {g['status']!r} != pinado")
        if [g.get("id") for g in gates if isinstance(g, dict)] != \
                ["G0", "G1", "G2", "G3", "G4", "G5"]:
            errs.append("gates: ordem/ids != G0..G5")
    base_ok = check_score(m["baseline"], "baseline", errs)
    if base_ok and m["baseline"] != BASELINE:
        errs.append(f"baseline adulterada: {m['baseline']!r} != pinada")
    cur_ok = check_score(m["current"], "current", errs)
    # Ledger de deltas.
    deltas = m["deltas"]
    if not isinstance(deltas, list):
        errs.append("deltas: nao e lista")
        return errs
    seen_ids, seen_cells, total = set(), set(), 0
    for i, d in enumerate(deltas):
        w = f"deltas[{i}]"
        if not isinstance(d, dict) or set(d) != DELTA_KEYS:
            errs.append(f"{w}: chaves invalidas")
            continue
        if not (isinstance(d["id"], str) and DELTA_ID_RE.match(d["id"])):
            errs.append(f"{w}.id invalido: {d['id']!r}")
        elif d["id"] in seen_ids:
            errs.append(f"{w}.id duplicado: {d['id']}")
        seen_ids.add(d["id"] if isinstance(d["id"], str) else repr(d["id"]))
        if d["axis"] != "offline":
            errs.append(f"{w}.axis != offline (delta HW proibido): {d['axis']!r}")
        if d["subsystem"] not in SUBSYSTEMS:
            errs.append(f"{w}.subsystem desconhecido: {d['subsystem']!r}")
        if not is_int(d["cells"]) or d["cells"] == 0:
            errs.append(f"{w}.cells nao e int estrito != 0: {d['cells']!r}")
            continue
        total += d["cells"]
        if d["kind"] == "credit":
            if d["cells"] < 0:
                errs.append(f"{w}: credit com cells<0")
            if d["reason"] is not None:
                errs.append(f"{w}: credit com reason (use retraction)")
        elif d["kind"] == "retraction":
            if d["cells"] > 0:
                errs.append(f"{w}: retraction com cells>0")
            if not (isinstance(d["reason"], str) and d["reason"].strip()):
                errs.append(f"{w}: retraction sem motivo")
        else:
            errs.append(f"{w}.kind desconhecido: {d['kind']!r}")
        ids = d["cell_ids"]
        if not isinstance(ids, list) or len(ids) != abs(d["cells"]):
            errs.append(f"{w}.cell_ids: len != |cells|")
        else:
            for c in ids:
                mm = CELL_RE.match(c) if isinstance(c, str) else None
                if not mm or mm.group(1) != d["subsystem"]:
                    errs.append(f"{w}.cell_id fora do subsistema: {c!r}")
                elif c in seen_cells:
                    errs.append(f"{w}.cell_id duplicado no ledger: {c}")
                seen_cells.add(c if isinstance(c, str) else repr(c))
        for k in ("source_lane", "reaudited_by"):
            if not (isinstance(d[k], str) and LANE_RE.match(d[k])):
                errs.append(f"{w}.{k} invalida: {d[k]!r}")
        if d["source_lane"] == LANE:
            errs.append(f"{w}: placar nao credita a si mesmo")
        if d["reaudited_by"] == d["source_lane"]:
            errs.append(f"{w}: re-auditoria pela propria lane-fonte")
        if d["reaudited_by"] == LANE:
            errs.append(f"{w}: placar nao re-audita o que registra")
        try:
            date.fromisoformat(d["recorded_at"])
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", d["recorded_at"]):
                raise ValueError
        except (ValueError, TypeError):
            errs.append(f"{w}.recorded_at invalida: {d['recorded_at']!r}")
        check_evidence(d["evidence"], w, errs)
    if cur_ok and base_ok:
        want = BASELINE["offline_numerator"] + total
        if m["current"]["offline_numerator"] != want:
            errs.append(f"ledger nao fecha: current="
                        f"{m['current']['offline_numerator']} != baseline+"
                        f"deltas={want} (total={total})")
    return errs


def main(argv):
    here = Path(__file__).resolve().parent
    paths = [Path(p) for p in argv[1:]] or [here / "manifest.json"]
    rc = 0
    for p in paths:
        try:
            m = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:  # fail-closed: ilegivel = FAIL, nunca PASS
            print(f"FAIL {p}: {e}")
            rc = 1
            continue
        errs = check(m)
        if errs:
            rc = 1
            for e in errs:
                print(f"FAIL {p}: {e}")
        else:
            print(f"PASS {p}: NAO-FLASHABLE offline="
                  f"{m['current']['offline_numerator']}/190 "
                  f"({m['current']['offline_percent']}%) HW=0/190 "
                  f"deltas={len(m['deltas'])}")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
