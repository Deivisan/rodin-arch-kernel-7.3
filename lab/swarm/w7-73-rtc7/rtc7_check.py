#!/usr/bin/env python3
"""Checker fail-closed w7-73-rtc7: reconciliacao de timebases, offline.

PASS = aritmetica coerente e ainda NO_GO. Nunca autoriza flash, escrita
no RTC ou rtcwake (proibido). HW=0, NAO-FLASHABLE, authorizes=false.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from rtc7_model import CNTFRQ_HZ, TICK_NS_DEN, TICK_NS_NUM, delta32, erro_drift_ns, ticks_ate_wrap64, ticks_para_ns

GATES = ["cntfrq-medido-hw", "rtc-vs-monotonic-medido", "drift-ppm-medido",
         "suspend-accounting-hw", "alarm-quantizacao", "ok-explicito-escrita-rtc"]
PROIBIDO_MIN = {"rtcwake", "escrita-rtc", "flash", "reboot", "ufs"}
TOP = {"lane", "status", "hw", "authorizes", "rtcwake_authorized",
       "rtc_write_authorized", "flash_authorized", "cntfrq_hz",
       "cntfrq_provado_hw", "tick_ns", "conversoes", "drift",
       "wrap64", "delta32", "relogios", "gates", "nao_prova", "proibido"}
IP_RE = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
HOME = "/" + "home" + "/"


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def exact(obj, keys, onde, erros):
    if not isinstance(obj, dict) or set(obj) != keys:
        erros.append(f"{onde}: chaves != {sorted(keys)}")
        return False
    return True


def scan_strings(obj, erros):
    if isinstance(obj, str):
        if IP_RE.search(obj) or HOME in obj:
            erros.append(f"string proibida (IP/caminho-home): {obj!r}")
    elif isinstance(obj, dict):
        for v in obj.values():
            scan_strings(v, erros)
    elif isinstance(obj, list):
        for v in obj:
            scan_strings(v, erros)


def check(spec):
    e = []
    if not exact(spec, TOP, "topo", e):
        return e
    scan_strings(spec, e)
    if spec["lane"] != "w7-73-rtc7":
        e.append("lane != w7-73-rtc7")
    if spec["status"] != "NAO-FLASHABLE":
        e.append("status != NAO-FLASHABLE")
    if not is_int(spec["hw"]) or spec["hw"] != 0:
        e.append("hw deve ser int 0")
    for k in ("authorizes", "rtcwake_authorized", "rtc_write_authorized",
              "flash_authorized", "cntfrq_provado_hw"):
        if spec[k] is not False:
            e.append(f"{k} deve ser false (bool)")
    if not is_int(spec["cntfrq_hz"]) or spec["cntfrq_hz"] != CNTFRQ_HZ:
        e.append("cntfrq_hz != 13000000")
    if exact(spec["tick_ns"], {"numerador", "denominador"}, "tick_ns", e):
        t = spec["tick_ns"]
        if t["numerador"] != TICK_NS_NUM or t["denominador"] != TICK_NS_DEN \
                or not is_int(t["numerador"]) or not is_int(t["denominador"]):
            e.append("tick_ns != 1000/13")

    ids = set()
    for c in spec["conversoes"] if isinstance(spec["conversoes"], list) else []:
        if not exact(c, {"id", "ticks", "ns_piso", "resto"}, "conversao", e):
            continue
        if c["id"] in ids:
            e.append(f"conversao id duplicado {c['id']}")
        ids.add(c["id"])
        if not all(is_int(c[k]) for k in ("ticks", "ns_piso", "resto")) or c["ticks"] < 0:
            e.append(f"conversao {c['id']}: tipos/faixa")
        elif ticks_para_ns(c["ticks"]) != (c["ns_piso"], c["resto"]):
            e.append(f"conversao {c['id']}: ns/resto nao recomputam")
    if not ids:
        e.append("conversoes vazias")

    for d in spec["drift"] if isinstance(spec["drift"], list) else []:
        if not exact(d, {"id", "segundos", "ppm", "erro_ns"}, "drift", e):
            continue
        if not all(is_int(d[k]) for k in ("segundos", "ppm", "erro_ns")) or d["segundos"] <= 0:
            e.append(f"drift {d['id']}: tipos/faixa")
        elif erro_drift_ns(d["segundos"], d["ppm"]) != d["erro_ns"]:
            e.append(f"drift {d['id']}: erro_ns nao recomputa")
    if not isinstance(spec["drift"], list) or not spec["drift"]:
        e.append("drift vazio")

    if exact(spec["wrap64"], {"largura_bits", "valor_ticks", "ticks_ate_wrap",
                               "segundos_ate_wrap_piso"}, "wrap64", e):
        w = spec["wrap64"]
        if w["largura_bits"] != 64 or not is_int(w["valor_ticks"]) \
                or not 0 <= w["valor_ticks"] < (1 << 64):
            e.append("wrap64: largura/valor fora de faixa")
        elif w["ticks_ate_wrap"] != ticks_ate_wrap64(w["valor_ticks"]) \
                or w["segundos_ate_wrap_piso"] != w["ticks_ate_wrap"] // CNTFRQ_HZ:
            e.append("wrap64: nao recomputa")

    for d in spec["delta32"] if isinstance(spec["delta32"], list) else []:
        if not exact(d, {"id", "de", "para", "delta"}, "delta32", e):
            continue
        if not all(is_int(d[k]) for k in ("de", "para", "delta")) \
                or not (0 <= d["de"] < (1 << 32) and 0 <= d["para"] < (1 << 32)):
            e.append(f"delta32 {d['id']}: tipos/faixa")
        elif delta32(d["de"], d["para"]) != d["delta"]:
            e.append(f"delta32 {d['id']}: delta nao recomputa")
    if not isinstance(spec["delta32"], list) or not spec["delta32"]:
        e.append("delta32 vazio")

    for r in spec["relogios"] if isinstance(spec["relogios"], list) else []:
        if not exact(r, {"id", "monotonic_delta_s", "boottime_delta_s",
                         "realtime_delta_s", "suspend_delta_s", "discrepancia_s"},
                     "relogios", e):
            continue
        ks = ("monotonic_delta_s", "boottime_delta_s", "realtime_delta_s",
              "suspend_delta_s", "discrepancia_s")
        if not all(is_int(r[k]) for k in ks):
            e.append(f"relogios {r['id']}: tipos")
            continue
        if r["monotonic_delta_s"] < 0 or r["boottime_delta_s"] < r["monotonic_delta_s"]:
            e.append(f"relogios {r['id']}: boottime < monotonic")
        if r["suspend_delta_s"] != r["boottime_delta_s"] - r["monotonic_delta_s"] \
                or r["suspend_delta_s"] < 0:
            e.append(f"relogios {r['id']}: suspend != boottime-monotonic")
        if r["discrepancia_s"] != r["realtime_delta_s"] - r["boottime_delta_s"]:
            e.append(f"relogios {r['id']}: discrepancia != realtime-boottime")
    if not isinstance(spec["relogios"], list) or not spec["relogios"]:
        e.append("relogios vazio")

    gates = spec["gates"] if isinstance(spec["gates"], list) else []
    if [g.get("id") for g in gates if isinstance(g, dict)] != GATES:
        e.append("gates: ids/ordem divergem")
    for g in gates:
        if exact(g, {"id", "estado", "authorizes"}, "gate", e):
            if g["estado"] != "pendente" or g["authorizes"] is not False:
                e.append(f"gate {g['id']}: nao pendente/authorizes!=false")

    if not isinstance(spec["nao_prova"], list) or not spec["nao_prova"] \
            or not all(isinstance(x, str) and x for x in spec["nao_prova"]):
        e.append("nao_prova vazio/invalido")
    if not isinstance(spec["proibido"], list) \
            or not PROIBIDO_MIN <= set(spec["proibido"]):
        e.append("proibido nao cobre rtcwake/escrita-rtc/flash/reboot/ufs")
    return e


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", help="spec alternativo (fixture negativa deve falhar)")
    a = ap.parse_args(argv)
    path = Path(a.fixture) if a.fixture else Path(__file__).with_name("spec.json")
    try:
        spec = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed: ilegivel/malformado reprova
        print(f"FAIL leitura {path}: {exc}")
        return 1
    erros = check(spec)
    if erros:
        for x in erros:
            print(f"FAIL {x}")
        return 1
    print("PASS w7-73-rtc7 NO_GO (aritmetica coerente; authorizes=false; sem escrita RTC/rtcwake)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
