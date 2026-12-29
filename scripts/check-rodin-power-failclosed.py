#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed power gate: MT6363/regulator/charger/LVTS/thermal (rodin 7.3).

NAO-FLASHABLE, HW=0. Structural PASS never authorizes flip/flash.
Until drivers are HW-measured and Deivison gives explicit OK:
  * LVTS, MT6363 (+&spmi parent), MT6375 charger/gauge, BQ28Z610
    and both charge pumps stay status = "disabled";
  * all 29 thermal zones stay status = "disabled" (not merely
    sensor-less): a later LVTS flip must not silently arm zones,
    the 119000 mC critical trip included;
  * zero regulator-always-on / regulator-boot-on, zero cooling-maps
    / #cooling-cells, zero *-supply = <&mt6363_*/&mt6368_*> wiring
    in DTS code (comments stripped before searching).
Usage: check-rodin-power-failclosed.py [tree-root]
Exit: 0 PASS, 1 blocked, 2 unreadable.
"""
import pathlib
import re
import sys

DTS = "arch/arm64/boot/dts/mediatek"
FILES = ("mt6899.dtsi", "mt6899-mt6363.dtsi",
         "mt6899-charger-battery.dtsi")
FORBIDDEN = ("regulator-always-on", "regulator-boot-on",
             "cooling-maps", "#cooling-cells")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def node_body(code, label_re):
    m = re.search(label_re + r"\s*\{", code)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(code) and depth:
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        i += 1
    return code[m.end():i - 1] if depth == 0 else None


def main():
    root = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        pathlib.Path(__file__).resolve().parent.parent
    errors = []
    code = {}
    for name in FILES:
        try:
            code[name] = strip_comments(
                (root / DTS / name).read_text(encoding="utf-8"))
        except OSError as exc:
            print(f"ILEGIVEL:{name}:{exc.__class__.__name__}")
            return 2
    all_code = "\n".join(code.values())
    for tok in FORBIDDEN:
        if tok in all_code:
            errors.append(f"PROIBIDO:{tok}")
    if re.search(r"-supply\s*=\s*<&mt636[38]_", all_code):
        errors.append("SUPPLY_MT6363_MT6368_LIGADO")
    # DT: "ok" tambem habilita e o espacamento e livre; overlay
    # posterior (&label { status = "ok"; }) sobrescreve o disabled
    # original sem mudar a contagem de disabled. Fail-closed: todo
    # status em codigo (comentarios ja removidos) == "disabled", e
    # /delete-property/ status (apaga o disabled = habilita) e
    # proibido.
    for value in re.findall(r'status\s*=\s*"([^"]*)"', all_code):
        if value != "disabled":
            errors.append(f"STATUS_NAO_DISABLED:{value}")
    if re.search(r"/delete-property/\s*status\s*;", all_code):
        errors.append("DELETE_PROPERTY_STATUS")

    soc = code["mt6899.dtsi"]
    for label, pat in (("lvts", r"lvts:\s*thermal-sensor@10315000"),
                       ("spmi", r"spmi:\s*spmi@1cc04000")):
        body = node_body(soc, pat)
        if body is None or 'status = "disabled"' not in body.split("{")[0]:
            errors.append(f"NAO_DISABLED:{label}")

    zones = node_body(soc, r"thermal-zones")
    if zones is None:
        errors.append("THERMAL_ZONES_AUSENTE")
    else:
        chans = [int(c) for c in
                 re.findall(r"thermal-sensors\s*=\s*<&lvts\s+(\d+)>", zones)]
        if chans != list(range(29)):
            errors.append(f"CANAIS_LVTS!={chans}")
        # Each zone = chunk before its trips block.
        heads = re.findall(r"(?m)^\t\t[\w-]+\s*\{(.*?)\t\t\ttrips\s*\{",
                           zones, flags=re.S)
        if len(heads) != 29:
            errors.append(f"ZONAS!={len(heads)}")
        for i, head in enumerate(heads):
            if 'status = "disabled"' not in head:
                errors.append(f"ZONA_SEM_DISABLED:ch{i}")
        if zones.count("temperature = <119000>") != 29 or \
                zones.count('type = "critical"') != 1:
            errors.append("TRIPS_DIVERGENTES")

    pmic = node_body(code["mt6899-mt6363.dtsi"], r"mt6363:\s*main-pmic@4")
    if pmic is None or 'status = "disabled"' not in pmic.split("regulators")[0]:
        errors.append("NAO_DISABLED:mt6363")
    if len(re.findall(r'regulator-name\s*=\s*"mt6363_', pmic or "")) != 36:
        errors.append("RAILS_MT6363!=36")

    chg = code["mt6899-charger-battery.dtsi"]
    for compat in ("mediatek,mt6375\"", "mediatek,mt6375-chg",
                   "mediatek,mt6375-gauge", "ti,bq28z610",
                   "ti,bq25985", "sc,sc858x-standalone"):
        if compat not in chg:
            errors.append(f"CHARGER_AUSENTE:{compat}")
    if chg.count('status = "disabled"') != 6:
        errors.append("CHARGER_DISABLED!=6")

    if errors:
        print("FAIL power-failclosed: " + " ".join(errors))
        return 1
    print("PASS power-failclosed: lvts/spmi/mt6363(36 rails)/charger(6)"
          "/29 zonas disabled, zero always-on/boot-on/cooling/supply")
    return 0


if __name__ == "__main__":
    sys.exit(main())
