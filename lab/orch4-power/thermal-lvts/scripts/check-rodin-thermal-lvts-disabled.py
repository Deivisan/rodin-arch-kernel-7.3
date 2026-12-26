#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed checker: rodin (MT6899) thermal/LVTS na consolidacao 7.3.

NAO-FLASHABLE, HW=0. PASS estrutural NUNCA autoriza flip/flash:
authorizes_flip e sempre false. Somente leitura dos arquivos dados.

Invariantes (fonte: arch/arm64/boot/dts/mediatek/mt6899.dtsi +
mt6899-rodin.dts + arch/arm64/configs/rodin_defconfig, HEAD e2325e3):
  - exatamente 1 no mediatek,mt6899-lvts, status="disabled",
    #thermal-sensor-cells=<1>, 4 regs vendor, SPIs 892/893/290/656;
  - thermal-zones: 29 zonas, canais LVTS 0..28 unicos, nomes vendor,
    trip unico 119000 mC / histerese 2000 mC, polling 0/0,
    1 critical (soc-max) + 28 passive -- nenhum trip inventado;
  - zero cooling-maps / cooling-device / #cooling-cells no DTS
    (comentarios removidos antes de procurar);
  - thermal-sensors so referencia &lvts N;
  - exatamente 1 status="okay" em todo o diretorio DTS: &uart0;
  - defconfig: THERMAL_EMULATION e THERMAL_GOV_USER_SPACE desligados
    (superficie de escrita userspace com HW=0 e zona critical descrita);
    linha de config duplicada/malformada bloqueia.
Avisos (nao bloqueiam): MTK_LVTS_THERMAL=m sem compatible upstream
mediatek,mt6899-lvts (driver lvts_thermal cobre mt8186/8188/8192/8195/
8196/7987/7988 e mt6983 em review; mt6899 nao) e no sem
clocks/resets/nvmem-cells (placeholder descritivo, nao probe-ready).

Uso: check-rodin-thermal-lvts-disabled.py --dts-dir DIR --defconfig FILE
Exit: 0 PASS estrutural, 1 bloqueado (multi-erro), 2 entrada ilegivel.
"""
import argparse
import json
import re
import sys
from pathlib import Path

EXPECTED_ZONES = [
    "soc-max", "cpu-little-core0", "cpu-little-core1", "cpu-little-core2",
    "cpu-little-core3", "cpu-medium-core4-0", "cpu-medium-core4-1",
    "cpu-medium-core5-0", "cpu-medium-core5-1", "cpu-medium-core6-0",
    "cpu-medium-core6-1", "cpu-big-core7-0", "cpu-big-core7-1",
    "cpu-dsu0", "cpu-dsu1", "cpu-dsu2", "cpu-dsu3",
    "soc-top0", "soc-top1", "soc-top2", "soc-top3",
    "soc-bot0", "soc-bot1", "soc-bot2", "soc-bot3",
    "apu-a0", "gpu0", "gpu1", "gpu2",
]
EXPECTED_REGS = ["0x10315000", "0x10316000", "0x19004000", "0x13ff0000"]
EXPECTED_SPIS = [892, 893, 290, 656]
FORBIDDEN_CONFIG_ON = ("CONFIG_THERMAL_EMULATION", "CONFIG_THERMAL_GOV_USER_SPACE")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def block_after(text, start):
    """Return brace-balanced block content starting at first '{' >= start."""
    i = text.index("{", start)
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j]
    raise ValueError("unbalanced braces")


def check(dts_dir, defconfig):
    blockers, warnings = [], []
    dts_files = sorted(Path(dts_dir).glob("*.dts*"))
    if not dts_files:
        return None  # ilegivel
    raw = {}
    for f in dts_files:
        raw[f.name] = strip_comments(f.read_text(errors="strict"))
    soc = raw.get("mt6899.dtsi", "")
    board = raw.get("mt6899-rodin.dts", "")
    if not soc or not board:
        return None

    # --- LVTS node ---
    if soc.count('"mediatek,mt6899-lvts"') != 1:
        blockers.append("LVTS_COMPAT_COUNT")
    m = re.search(r"lvts:\s*thermal-sensor@10315000\s*\{", soc)
    if not m:
        blockers.append("LVTS_NODE_AUSENTE")
        lvts = ""
    else:
        lvts = block_after(soc, m.start())
    if lvts:
        if not re.search(r'status\s*=\s*"disabled"\s*;', lvts):
            blockers.append("LVTS_NAO_DISABLED")
        if not re.search(r"#thermal-sensor-cells\s*=\s*<1>\s*;", lvts):
            blockers.append("LVTS_CELLS")
        regs = re.findall(r"<0\s+(0x[0-9a-fA-F]+)\s+0\s+0x1000>", lvts)
        if [r.lower() for r in regs] != EXPECTED_REGS:
            blockers.append("LVTS_REGS_DIVERGENTES:%s" % regs)
        spis = [int(x) for x in re.findall(r"GIC_SPI\s+(\d+)", lvts)]
        if spis != EXPECTED_SPIS:
            blockers.append("LVTS_SPIS_DIVERGENTES:%s" % spis)
        for prop in ("clocks", "resets", "nvmem-cells"):
            if not re.search(r"\b%s\s*=" % prop, lvts):
                warnings.append("LVTS_SEM_%s_NAO_PROBE_READY" % prop.upper())

    # --- thermal zones ---
    zm = re.search(r"\bthermal-zones\s*\{", soc)
    if not zm:
        blockers.append("THERMAL_ZONES_AUSENTE")
        zones = ""
    else:
        zones = block_after(soc, zm.start())
    names = re.findall(r"^\s{2}([\w-]+)\s*\{", zones, flags=re.M)
    if names != EXPECTED_ZONES:
        blockers.append("ZONAS_DIVERGENTES:%d" % len(names))
    channels = [int(c) for c in re.findall(r"thermal-sensors\s*=\s*<&lvts\s+(\d+)>", zones)]
    if channels != list(range(29)):
        blockers.append("CANAIS_DIVERGENTES:%s" % channels)
    if sorted(set(re.findall(r"temperature\s*=\s*<(\d+)>", zones))) != ["119000"]:
        blockers.append("TRIP_TEMP_NAO_VENDOR")
    if sorted(set(re.findall(r"hysteresis\s*=\s*<(\d+)>", zones))) != ["2000"]:
        blockers.append("TRIP_HYST_NAO_VENDOR")
    types = re.findall(r'type\s*=\s*"(\w+)"', zones)
    if types.count("critical") != 1 or types.count("passive") != 28 or len(types) != 29:
        blockers.append("TRIP_TYPES_DIVERGENTES")
    if not re.search(r"soc-max\s*\{.*?type\s*=\s*\"critical\"", zones, flags=re.S):
        blockers.append("SOC_MAX_NAO_CRITICAL")
    if sorted(set(re.findall(r"polling-delay(?:-passive)?\s*=\s*<(\d+)>", zones))) != ["0"]:
        blockers.append("POLLING_NAO_ZERO")

    # --- cooling / sensor refs em todo o DTS ---
    for name, text in raw.items():
        for token in ("cooling-maps", "cooling-device", "#cooling-cells"):
            if token in text:
                blockers.append("COOLING_PRESENTE:%s:%s" % (name, token))
        for ref in re.findall(r"thermal-sensors\s*=\s*<([^>]+)>", text):
            if not re.fullmatch(r"&lvts\s+\d+", ref.strip()):
                blockers.append("SENSOR_REF_ESTRANHA:%s:%s" % (name, ref.strip()))

    # --- exatamente 1 okay: uart0 ---
    okays = [(n, len(re.findall(r'status\s*=\s*"okay"', t))) for n, t in raw.items()]
    if sum(c for _, c in okays) != 1:
        blockers.append("OKAY_COUNT:%s" % [o for o in okays if o[1]])
    if not re.search(r"&uart0\s*\{\s*status\s*=\s*\"okay\"\s*;", board):
        blockers.append("UART0_NAO_E_O_OKAY")

    # --- defconfig ---
    cfg_text = Path(defconfig).read_text(errors="strict")
    seen = {}
    for line in cfg_text.splitlines():
        line = line.strip()
        mm = re.match(r"(CONFIG_\w+)=(.*)$", line)
        off = re.match(r"#\s*(CONFIG_\w+) is not set$", line)
        if mm:
            key, val = mm.group(1), mm.group(2).strip()
            if key in seen:
                blockers.append("CONFIG_DUPLICADA:%s" % key)
            seen[key] = val
            if val in ('"false"', '"true"', "false", "true", ""):
                blockers.append("CONFIG_VALOR_MALFORMADO:%s=%s" % (key, val))
        elif off:
            if off.group(1) in seen:
                blockers.append("CONFIG_DUPLICADA:%s" % off.group(1))
            seen[off.group(1)] = "n"
    for key in FORBIDDEN_CONFIG_ON:
        if seen.get(key) in ("y", "m"):
            blockers.append("CONFIG_ESCRITA_USERSPACE_ON:%s=%s" % (key, seen[key]))
    if seen.get("CONFIG_MTK_LVTS_THERMAL") in ("y", "m"):
        warnings.append("MTK_LVTS_THERMAL_SEM_COMPAT_MT6899_UPSTREAM")
    if seen.get("CONFIG_THERMAL_GOV_POWER_ALLOCATOR") == "y":
        warnings.append("GOV_POWER_ALLOCATOR_SEM_COOLER_DESCRITO")

    return {
        "structural_ok": not blockers,
        "blockers": blockers,
        "warnings": warnings,
        "zones": len(names),
        "channels": channels,
        "authorizes_flip": False,
        "hw_prova": 0,
        "nao_flashable": True,
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dts-dir", required=True)
    ap.add_argument("--defconfig", required=True)
    args = ap.parse_args(argv)
    try:
        result = check(args.dts_dir, args.defconfig)
    except (OSError, ValueError, UnicodeDecodeError) as exc:
        print(json.dumps({"structural_ok": False, "blockers": ["ILEGIVEL:%s" % exc],
                          "authorizes_flip": False}))
        return 2
    if result is None:
        print(json.dumps({"structural_ok": False, "blockers": ["ILEGIVEL:arquivos_ausentes"],
                          "authorizes_flip": False}))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["structural_ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
