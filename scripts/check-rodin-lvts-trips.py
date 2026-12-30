#!/usr/bin/env python3
"""Bandas de histerese dos trips LVTS/thermal-zones (rodin 7.3).

Adjacente a check-lvts-thermal-map.py (reposicao-1442), sem repetir:
aquele valida ordem monotona, type valido, hysteresis < temperature
e referencias de cooling-maps. Nenhum checker existente valida a
banda entre trips vizinhos da mesma zona: se a hysteresis do trip
superior for >= gap para o trip anterior, o ponto de limpeza
(temperature - hysteresis) fica <= temperature do trip anterior e
as bandas se cruzam -- ao esfriar, o trip superior so limpa depois
de ja ter cruzado o limiar do inferior, invertendo a escada de
severidade que a ordem dos trips declara. Exemplo que passava:
passive 118000/2000 seguido de critical 119000/2000 (gap 1000).

Invariante: exatamente 1 bloco thermal-zones no arquivo (um 2o bloco
era ignorado em silencio, com trips cruzados dentro). Por zona, trips
em ordem de declaracao:
  temperature estritamente crescente (pre-condicao do gap);
  type em {active, passive, hot, critical} (pre-condicao);
  hysteresis >= 0 e temperature - hysteresis > 0;
  para i > 0: hysteresis_i < temperature_i - temperature_{i-1},
  i.e. ponto de limpeza estritamente acima do trip anterior.

Hoje: 29 zonas, 1 trip cada (119000/2000), gaps_checked=0 -- o gate
e vacuo no DTS atual de proposito e arma para o primeiro segundo
trip (ex.: passive abaixo do critical vendor). Fail-closed, so
leitura, sem flip: zonas/LVTS seguem disabled, HW=0/190,
NAO-FLASHABLE.

Uso: check-rodin-lvts-trips.py --dts FILE  (FILE=- le stdin)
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
    out, i = [], 0
    pat = re.compile(r"(?:([\w-]+)\s*:\s*)?([\w@,.-]+)\s*\{")
    while i < len(body):
        m = pat.search(body, i)
        if not m:
            break
        inner, end = block(body, m.end() - 1)
        if inner is None:
            break
        out.append((m.group(1), m.group(2), inner))
        i = end
    return out


def prop_int(body, name):
    return [int(v, 0) for v in re.findall(
        rf"(?<![\w-]){re.escape(name)}\s*=\s*<\s*(-?\w+)\s*>", body)]


def check(raw):
    dts = strip_comments(raw)
    errors = []
    blocos = re.findall(r"(?<![\w-])thermal-zones\s*\{", dts)
    if len(blocos) != 1:
        errors.append(f"THERMAL_ZONES_BLOCOS!={len(blocos)} (exatamente 1)")
    m = re.search(r"(?<![\w-])thermal-zones\s*\{", dts)
    if not m:
        return {"ok": False, "zones": 0, "trips": 0,
                "gaps_checked": 0, "errors": errors}
    tz, _ = block(dts, m.end() - 1)
    zones = children(tz) if tz is not None else []
    if not zones:
        errors.append("THERMAL_ZONES_VAZIO")
    n_trips = n_gaps = 0
    for _zl, zname, zbody in zones:
        trips_blk = [c for c in children(zbody) if c[1] == "trips"]
        if len(trips_blk) != 1:
            errors.append(f"{zname}:TRIPS_BLOCOS!={len(trips_blk)}")
            continue
        trips = []
        for _tl, tname, tbody in children(trips_blk[0][2]):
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
            if h[0] < 0 or t[0] - h[0] <= 0:
                errors.append(
                    f"{zname}/{tname}:LIMPEZA_NAO_POSITIVA"
                    f" temp={t[0]} hyst={h[0]}")
            trips.append((tname, t[0], h[0]))
        if not trips:
            errors.append(f"{zname}:SEM_TRIP_VALIDO")
            continue
        n_trips += len(trips)
        for (pname, ptemp, _ph), (name, temp, hyst) in \
                zip(trips, trips[1:]):
            n_gaps += 1
            gap = temp - ptemp
            if gap <= 0:
                errors.append(
                    f"{zname}/{name}:TRIP_NAO_CRESCE"
                    f" temp={temp} anterior={pname}:{ptemp}")
            elif hyst >= gap:
                errors.append(
                    f"{zname}/{name}:HISTERESE_CRUZA_TRIP_ANTERIOR"
                    f" temp={temp} hyst={hyst} gap={gap}"
                    f" limpeza={temp - hyst} anterior={pname}:{ptemp}")
    return {"ok": not errors, "zones": len(zones), "trips": n_trips,
            "gaps_checked": n_gaps, "errors": errors}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dts", required=True)
    args = ap.parse_args()
    raw = sys.stdin.read() if args.dts == "-" else \
        open(args.dts, encoding="utf-8").read()
    result = check(raw)
    print(json.dumps(result))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
