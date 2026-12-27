#!/usr/bin/env python3
"""Estrutura thermal-zones/cooling-maps LVTS MT6899 (rodin 7.3).

Angulo nao coberto pelos checkers existentes (medido em 8afb8f1):
check_lvts_calib_cooling.py conta temperature/hysteresis/type em
lista plana global e check-rodin-cpufreq-cooling.py resolve so o
label de cooling-device. Nenhum valida, por zona: trip unico/
monotonico, histerese < temperatura, critical como maior trip,
nem cooling-map: trip=<&label> pendurado ou de outra zona,
contribution fora de 0..100, cooling-min-level > cooling-max-level.
Um cooling-map com referencia quebrada/invertida passava.

Fail-closed, somente leitura, sem flip: zona/cooler seguem como
estao (disabled, HW=0/190, NAO-FLASHABLE). Cooling-map presente
continua exigindo as provas dos checkers de calibracao/cpufreq;
este so garante que, se existir, e estruturalmente sano.

Uso: check-lvts-thermal-map.py --dts FILE  (FILE=- le stdin)
"""
import argparse
import json
import re
import sys

TRIP_TYPES = {"active", "passive", "hot", "critical"}


def strip_comments(s):
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return re.sub(r"//[^\n]*", "", s)


def block(s, start):
    """Retorna (corpo, fim) do bloco {..} cujo '{' esta em start."""
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "{":
            depth += 1
        elif s[i] == "}":
            depth -= 1
            if depth == 0:
                return s[start + 1:i], i + 1
    return None, len(s)


def children(body):
    """Filhos diretos: lista (label|None, nome, corpo)."""
    out, i, n = [], 0, len(body)
    while i < n:
        m = re.compile(
            r"(?:([\w-]+)\s*:\s*)?([\w@,.-]+)\s*\{").search(body, i)
        if not m:
            break
        # so filho direto: nenhum '{'/' }' aberto entre i e m
        inner, end = block(body, m.end() - 1)
        if inner is None:
            break
        out.append((m.group(1), m.group(2), inner))
        i = end
    return out


def prop_int(body, name):
    return [int(v, 0) for v in re.findall(
        rf"(?<![\w-]){re.escape(name)}\s*=\s*<\s*(\w+)\s*>", body)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dts", required=True)
    args = ap.parse_args()
    raw = sys.stdin.read() if args.dts == "-" else \
        open(args.dts, encoding="utf-8").read()
    dts = strip_comments(raw)
    errors = []

    m = re.search(r"(?<![\w-])thermal-zones\s*\{", dts)
    if not m:
        print(json.dumps({"ok": False,
                          "errors": ["SEM_THERMAL_ZONES"]}))
        return 1
    tz, _ = block(dts, m.end() - 1)
    zones = children(tz)
    if not zones:
        errors.append("THERMAL_ZONES_VAZIO")

    labels_dts = set(re.findall(r"(?m)^\s*([\w-]+)\s*:\s*[\w@,.-]+\s*\{",
                                dts))
    seen_chan, seen_zone = {}, set()
    n_maps = 0
    for _zlabel, zname, zbody in zones:
        if zname in seen_zone:
            errors.append(f"ZONA_DUPLICADA:{zname}")
        seen_zone.add(zname)
        chans = [int(c) for c in re.findall(
            r"thermal-sensors\s*=\s*<&lvts\s+(\d+)\s*>", zbody)]
        if len(chans) != 1:
            errors.append(f"{zname}:THERMAL_SENSORS!={len(chans)}")
        elif chans[0] in seen_chan:
            errors.append(
                f"{zname}:CANAL_LVTS_DUPLICADO:{chans[0]}"
                f"={seen_chan[chans[0]]}")
        else:
            seen_chan[chans[0]] = zname

        trips_blk = [c for c in children(zbody) if c[1] == "trips"]
        if len(trips_blk) != 1:
            errors.append(f"{zname}:TRIPS_BLOCOS!={len(trips_blk)}")
            continue
        trip_labels, temps = {}, []
        for tlabel, tname, tbody in children(trips_blk[0][2]):
            t = prop_int(tbody, "temperature")
            h = prop_int(tbody, "hysteresis")
            ty = re.findall(r'(?<![\w-])type\s*=\s*"(\w+)"', tbody)
            if len(t) != 1 or len(h) != 1 or len(ty) != 1:
                errors.append(
                    f"{zname}/{tname}:TRIP_CAMPOS temp={len(t)}"
                    f" hyst={len(h)} type={len(ty)}")
                continue
            if ty[0] not in TRIP_TYPES:
                errors.append(f"{zname}/{tname}:TYPE_INVALIDO:{ty[0]}")
            if not 0 < h[0] < t[0]:
                errors.append(
                    f"{zname}/{tname}:HISTERESIS_FORA temp={t[0]}"
                    f" hyst={h[0]}")
            temps.append((t[0], ty[0], tname))
            if tlabel:
                trip_labels[tlabel] = tname
        if not temps:
            errors.append(f"{zname}:SEM_TRIP_VALIDO")
            continue
        vals = [t for t, _ty, _n in temps]
        if vals != sorted(vals) or len(set(vals)) != len(vals):
            errors.append(f"{zname}:TRIPS_NAO_MONOTONICOS:{vals}")
        crit = [t for t, ty, _n in temps if ty == "critical"]
        if len(crit) > 1 or (crit and crit[0] != max(vals)):
            errors.append(f"{zname}:CRITICAL_NAO_E_MAIOR:{temps}")

        for _ml, mname, mbody in children(zbody):
            if mname != "cooling-maps":
                continue
            for _cl, cname, cbody in children(mbody):
                n_maps += 1
                tag = f"{zname}/{cname}"
                tref = re.findall(r"(?<![\w-])trip\s*=\s*<&([\w-]+)>",
                                  cbody)
                if len(tref) != 1:
                    errors.append(f"{tag}:TRIP_REF!={len(tref)}")
                elif tref[0] not in trip_labels:
                    errors.append(
                        f"{tag}:TRIP_REF_PENDURADA_OU_OUTRA_ZONA:"
                        f"&{tref[0]}")
                dev = re.findall(
                    r"cooling-device\s*=\s*<&([\w-]+)[^>]*>", cbody)
                if len(dev) != 1:
                    errors.append(f"{tag}:COOLING_DEVICE!={len(dev)}")
                elif dev[0] not in labels_dts:
                    errors.append(
                        f"{tag}:COOLING_DEVICE_PENDURADO:&{dev[0]}")
                contrib = prop_int(cbody, "contribution")
                if len(contrib) > 1 or \
                        (contrib and not 0 <= contrib[0] <= 100):
                    errors.append(
                        f"{tag}:CONTRIBUTION_FORA_0_100:{contrib}")
                lo = prop_int(cbody, "cooling-min-level")
                hi = prop_int(cbody, "cooling-max-level")
                if len(lo) > 1 or len(hi) > 1:
                    errors.append(f"{tag}:LEVEL_DUPLICADO")
                elif lo and hi and hi[0] != 0xFFFFFFFF \
                        and lo[0] > hi[0]:
                    errors.append(
                        f"{tag}:LEVEL_INVERTIDO min={lo[0]}"
                        f" max={hi[0]}")

    ok = not errors
    print(json.dumps({"ok": ok, "zones": len(zones),
                      "cooling_maps": n_maps, "errors": errors}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
