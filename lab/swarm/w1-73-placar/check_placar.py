#!/usr/bin/env python3
"""Checker fail-closed do placar 7.3 (lane w1-73-placar). NAO-FLASHABLE.

Placar pinado na baseline preservada: offline 54/190 = 28,42%, HW 0/190 = 0%.
Numero so sobe com prova nova auditada em lane propria; esta lane nao traz
prova nova, logo qualquer desvio da baseline (para cima OU para baixo,
numerador, denominador ou percentual) e FAIL. Tipos sao estritos: bool nao
e int, "false"/"28.42" string nao passa, negativo/zero-denominador nao passa.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w1-73-placar"
BASELINE = {"offline_numerator": 54, "denominator": 190,
            "offline_percent": 28.42, "hw_numerator": 0, "hw_percent": 0,
            "stagings_preserved": 277}
SUBSYSTEMS = ["boot-dt", "clocks", "pinctrl", "iommu-smi", "display", "gpu",
              "touch", "audio", "modem-ccci", "wifi-bt", "camera", "sensores",
              "termica-lvts", "charger", "usb", "ufs", "suspend",
              "opp-cpufreq", "nfc", "fingerprint", "gps-connsys"]
FORBIDDEN = ["flash", "reboot", "ufs-write", "gpt-write", "dl0-playback"]
GATES = ["G0", "G1", "G2", "G3", "G4", "G5"]
TOP_KEYS = {"lane", "kernel_target", "device", "soc", "claimed_verdict",
            "flashable", "authorizes_flash", "executes_hardware",
            "forbidden_actions", "baseline", "score", "subsystems", "gates"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_num(v):
    return (isinstance(v, (int, float)) and not isinstance(v, bool))


def check_evidence(ev, where, errs):
    if not isinstance(ev, list):
        errs.append(f"{where}: evidence nao e lista")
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
            errs.append(f"{w}: rc != 0 (fail-closed): {e['rc']!r}")
        if e["sha256"] is not None and not (
                isinstance(e["sha256"], str) and SHA_RE.match(e["sha256"])):
            errs.append(f"{w}: sha256 invalido/curto")


def check_score_block(b, where, errs):
    if not isinstance(b, dict):
        errs.append(f"{where}: nao e objeto")
        return
    want = {"offline_numerator", "denominator", "offline_percent",
            "hw_numerator", "hw_percent"}
    if where == "baseline":
        want = want | {"stagings_preserved", "source"}
    if set(b) != want:
        errs.append(f"{where}: chaves {sorted(set(b) ^ want)}")
        return
    for k in ("offline_numerator", "denominator", "hw_numerator"):
        if not is_int(b[k]):
            errs.append(f"{where}.{k}: nao e int estrito: {b[k]!r}")
    for k in ("offline_percent", "hw_percent"):
        if not is_num(b[k]):
            errs.append(f"{where}.{k}: nao e numero estrito: {b[k]!r}")
    if errs:
        return
    if b["denominator"] <= 0:
        errs.append(f"{where}.denominator <= 0")
        return
    if not (0 <= b["hw_numerator"] <= b["offline_numerator"]
            <= b["denominator"]):
        errs.append(f"{where}: numeradores fora de 0<=hw<=offline<=den")
    for num_k, pct_k in (("offline_numerator", "offline_percent"),
                         ("hw_numerator", "hw_percent")):
        calc = round(100.0 * b[num_k] / b["denominator"], 2)
        if abs(b[pct_k] - calc) > 1e-9:
            errs.append(f"{where}.{pct_k}={b[pct_k]} != recomputado {calc}")
        if not (0 <= b[pct_k] <= 100):
            errs.append(f"{where}.{pct_k} fora de [0,100]")
    # Baseline pinada: sem prova nova nesta lane, nada desvia.
    for k, v in BASELINE.items():
        if k in b and b[k] != v:
            errs.append(f"{where}.{k}={b[k]!r} != baseline pinada {v!r} "
                        "(numero so muda com prova auditada)")
    if where == "baseline":
        if not is_int(b["stagings_preserved"]):
            errs.append("baseline.stagings_preserved: nao e int estrito")
        if b["source"] != "preserved-7.3-staging-inventory":
            errs.append(f"baseline.source desconhecida: {b['source']!r}")


def check(m):
    errs = []
    if not isinstance(m, dict):
        return ["raiz nao e objeto"]
    if set(m) != TOP_KEYS:
        errs.append(f"chaves topo divergem: {sorted(set(m) ^ TOP_KEYS)}")
    if m.get("lane") != LANE:
        errs.append(f"lane != {LANE}: {m.get('lane')!r}")
    if m.get("kernel_target") != "7.3":
        errs.append(f"kernel_target != 7.3: {m.get('kernel_target')!r}")
    if m.get("device") != "rodin" or m.get("soc") != "MT6899":
        errs.append("device/soc divergem de rodin/MT6899")
    if m.get("claimed_verdict") != "NAO-FLASHABLE":
        errs.append(f"claimed_verdict != NAO-FLASHABLE: "
                    f"{m.get('claimed_verdict')!r}")
    for k in ("flashable", "authorizes_flash", "executes_hardware"):
        if m.get(k) is not False:
            errs.append(f"{k} nao e false estrito: {m.get(k)!r}")
    if m.get("forbidden_actions") != FORBIDDEN:
        errs.append("forbidden_actions diverge da trava completa")
    check_score_block(m.get("baseline"), "baseline", errs)
    check_score_block(m.get("score"), "score", errs)
    if isinstance(m.get("baseline"), dict) and isinstance(m.get("score"), dict):
        for k in ("offline_numerator", "denominator", "offline_percent",
                  "hw_numerator", "hw_percent"):
            if m["score"].get(k) != m["baseline"].get(k):
                errs.append(f"score.{k} != baseline.{k} (subida sem prova)")
    subs = m.get("subsystems")
    if not isinstance(subs, list):
        errs.append("subsystems nao e lista")
    else:
        ids = [s.get("id") if isinstance(s, dict) else None for s in subs]
        if sorted(ids, key=lambda x: str(x)) != sorted(SUBSYSTEMS):
            errs.append(f"subsystems != matriz de {len(SUBSYSTEMS)} "
                        f"(faltando/duplicado/desconhecido): {ids}")
        for s in subs:
            if not isinstance(s, dict) or set(s) != {"id", "status", "evidence"}:
                errs.append(f"subsystem chaves invalidas: {s!r}")
                continue
            # Sem re-auditoria nesta lane: status honesto unico.
            if s["status"] != "not-reaudited":
                errs.append(f"{s['id']}: status {s['status']!r} sem "
                            "re-auditoria nesta lane")
            if s["evidence"] != []:
                errs.append(f"{s['id']}: evidence inventada nesta lane")
                check_evidence(s["evidence"], str(s["id"]), errs)
    gates = m.get("gates")
    if not isinstance(gates, list) or \
            [g.get("id") if isinstance(g, dict) else None for g in gates] != GATES:
        errs.append("gates != G0..G5 em ordem")
    else:
        for g in gates:
            if set(g) != {"id", "name", "status", "evidence"}:
                errs.append(f"gate {g.get('id')}: chaves invalidas")
                continue
            check_evidence(g["evidence"], f"gate {g['id']}", errs)
            if g["id"] == "G5" and g["status"] != "blocked":
                errs.append("G5 (flash-authorization) nao esta blocked")
            if g["status"] == "pass-offline" and not g["evidence"]:
                errs.append(f"gate {g['id']}: pass sem evidencia")
            if g["status"] not in ("pass-offline", "pending", "blocked"):
                errs.append(f"gate {g['id']}: status proibido "
                            f"{g['status']!r} (HW/flash nao existe)")
            if g["id"] != "G0" and g["status"] == "pass-offline":
                errs.append(f"gate {g['id']}: pass-offline nao auditado "
                            "nesta lane")
    return errs


def main(argv):
    here = Path(__file__).resolve().parent
    paths = argv[1:] or [str(here / "manifest.json")]
    rc = 0
    for p in paths:
        try:
            m = json.loads(Path(p).read_text(encoding="utf-8"))
        except Exception as e:  # fail-closed: ilegivel = FAIL
            print(f"FAIL {p}: {e}")
            rc = 1
            continue
        errs = check(m)
        if errs:
            rc = 1
            for e in errs:
                print(f"FAIL {p}: {e}")
        else:
            print(f"PASS {p}: placar offline 28,42% (54/190) HW 0% "
                  "NAO-FLASHABLE")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
