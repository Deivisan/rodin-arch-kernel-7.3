#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Checker fail-closed LVTS MT6899: gates efuse/canal (rodin 7.3).

NAO-FLASHABLE, HW=0, authorizes_flip sempre false. Somente leitura.

Fecha lacunas dos checkers anteriores, sem inventar cooling:
  - canal: as 29 zonas sao parseadas por chaves (brace-aware),
    nome->canal exato 0..28, um unico thermal-sensors decimal
    <&lvts N> por zona (hex/celula extra/outro sensor reprova),
    1 trip/zona 119000/2000, soc-max critical + 28 passive,
    polling 0/0; zona extra/ausente/duplicada reprova;
  - efuse: nvmem-cells OU nvmem-cell-names no no lvts (ou via
    overlay &lvts) reprova nesta lane, mesmo com os 9 nomes
    exatos lvts_e_data1..9 -- nome certo nao prova provider,
    conteudo nem conversao; parcial/duplicado/reordenado idem;
  - overlay: &lvts { status = "okay"/"ok"; } ou acrescentando
    clocks/resets/power-domains/nvmem* em qualquer --dts reprova;
  - cooling: cooling-maps/#cooling-cells/cooling-device em
    qualquer --dts reprova (zero cooling inventado);
  - driver: gates false, channel/efuse gate sem caminho de
    sucesso (-EINVAL fora, -ENODEV dentro/exato), tabela efuse
    exata, zero acesso HW/registro/cooling no codigo;
  - binding fechado com reg/interrupts minItems=maxItems=4;
  - config fragment com os 3 simbolos off, sem duplicada.

Uso: check-lvts-efuse-canal.py --staging DIR --dts FILE [--dts FILE...]
Exit: 0 PASS estrutural, 1 bloqueado (multi-erro), 2 ilegivel.
"""
import argparse
import json
import re
import sys
from pathlib import Path

EFUSE = [f"lvts_e_data{i}" for i in range(1, 10)]
ZONES = [
    ("soc-max", 0), ("cpu-little-core0", 1), ("cpu-little-core1", 2),
    ("cpu-little-core2", 3), ("cpu-little-core3", 4),
    ("cpu-medium-core4-0", 5), ("cpu-medium-core4-1", 6),
    ("cpu-medium-core5-0", 7), ("cpu-medium-core5-1", 8),
    ("cpu-medium-core6-0", 9), ("cpu-medium-core6-1", 10),
    ("cpu-big-core7-0", 11), ("cpu-big-core7-1", 12),
    ("cpu-dsu0", 13), ("cpu-dsu1", 14), ("cpu-dsu2", 15),
    ("cpu-dsu3", 16), ("soc-top0", 17), ("soc-top1", 18),
    ("soc-top2", 19), ("soc-top3", 20), ("soc-bot0", 21),
    ("soc-bot1", 22), ("soc-bot2", 23), ("soc-bot3", 24),
    ("apu-a0", 25), ("gpu0", 26), ("gpu1", 27), ("gpu2", 28),
]
REG = ["0x10315000", "0x10316000", "0x19004000", "0x13ff0000"]
SPI = [892, 893, 290, 656]
FORBIDDEN = (
    "ioremap", "readl", "writel", "readb", "writeb", "regmap_",
    "devm_clk", "clk_get", "devm_reset", "reset_control",
    "request_irq", "devm_request", "nvmem_cell_read",
    "nvmem_cell_get", "thermal_zone_device_register",
    "thermal_of_zone_register", "thermal_cooling_device_register",
    "devm_thermal", "of_thermal_get_zone_by_name", "regulator_get",
    "pm_runtime", "gpio",
)
OFF = ("CONFIG_MTK_MT6899_LVTS_THERMAL", "CONFIG_THERMAL_EMULATION",
       "CONFIG_THERMAL_GOV_USER_SPACE")
PROVIDER_PROPS = ("clocks", "resets", "power-domains",
                  "nvmem-cells", "nvmem-cell-names")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def read(path, errors):
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"ILEGIVEL:{path.name}:{exc.__class__.__name__}")
        return None


def node_body(text, pattern):
    """Body of first node matching pattern, brace-matched."""
    m = re.search(pattern + r"\s*\{", text)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(text) and depth:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
        i += 1
    return text[m.end():i - 1] if depth == 0 else None


def children(body):
    """Direct child nodes [(name, body)] of a DTS node body."""
    out, i = [], 0
    while True:
        m = re.search(r"([A-Za-z0-9_,.@-]+)\s*\{", body[i:])
        if not m:
            return out
        name = m.group(1)
        start = i + m.end()
        depth, j = 1, start
        while j < len(body) and depth:
            if body[j] == "{":
                depth += 1
            elif body[j] == "}":
                depth -= 1
            j += 1
        out.append((name, body[start:j - 1]))
        i = j


def check_driver(root, errors):
    files = {
        "c": root / "drivers/thermal/mt6899-lvts.c",
        "h": root / "drivers/thermal/mt6899-lvts.h",
        "kconfig": root / "drivers/thermal/Kconfig.mt6899-lvts",
        "makefile": root / "drivers/thermal/Makefile.mt6899-lvts",
        "config": root / "arch/arm64/configs/rodin-73-lvts.config",
        "binding": root / "Documentation/devicetree/bindings/thermal"
                          "/mediatek,mt6899-lvts.yaml",
    }
    text = {k: read(p, errors) for k, p in files.items()}
    if any(v is None for v in text.values()):
        return False
    code = strip_comments(text["c"] + "\n" + text["h"])
    if code.count('"mediatek,mt6899-lvts"') < 2:
        errors.append("COMPATIBLE_AUSENTE_OU_DIVERGENTE")
    for gate in ("hw_validated", "calibration_described",
                 "providers_described", "cooling_allowed"):
        # Ancorado: falsehood/isca em string nao casa prefixo;
        # duplicado false+true (ultimo vence) reprova.
        if len(re.findall(rf"(?m)^\s*\.{gate}\s*=\s*false\s*[,}}]",
                          code)) != 1 \
                or re.search(rf"\.{gate}\s*=\s*(?:true|1)\b", code):
            errors.append(f"GATE_NAO_FALSE:{gate}")
    # Ancorado fim-de-linha: 29U<<1 (=58), 29ULL e isca em
    # string casavam o prefixo 29U; define duplicado idem.
    if len(re.findall(r"(?m)^\s*#define\s+"
                      r"MT6899_LVTS_NUM_CHANNELS\s+29U\s*$",
                      code)) != 1 \
            or len(re.findall(r"(?m)^\s*#define\s+"
                              r"MT6899_LVTS_NUM_CHANNELS\b",
                              code)) != 1:
        errors.append("NUM_CHANNELS_DEFINE!=29")
    if len(re.findall(r"(?m)^\s*#define\s+"
                      r"MT6899_LVTS_NUM_EFUSE_CELLS\s+9U\s*$",
                      code)) != 1 \
            or len(re.findall(r"(?m)^\s*#define\s+"
                              r"MT6899_LVTS_NUM_EFUSE_CELLS\b",
                              code)) != 1:
        errors.append("NUM_EFUSE_DEFINE!=9")
    for fn in ("mt6899_lvts_probe_guard", "mt6899_lvts_channel_gate",
               "mt6899_lvts_efuse_names_gate"):
        if fn not in code:
            errors.append(f"GATE_AUSENTE:{fn}")
    if code.count("return -ENODEV") < 5 or \
            code.count("return -EINVAL") < 3:
        errors.append("GATES_SEM_ENODEV_EINVAL")
    if re.search(r"return\s+0\s*;", code):
        errors.append("GATE_COM_SUCESSO:return-0")
    names = re.findall(r'"(lvts_e_data\d+)"', code)
    if names != EFUSE:
        errors.append(f"TABELA_EFUSE!=lvts_e_data1..9:{names}")
    for tok in FORBIDDEN:
        if tok in code:
            errors.append(f"ACESSO_PROIBIDO:{tok}")
    if "of_property_count_strings" not in code or \
            "of_property_read_string_index" not in code:
        errors.append("PROBE_SEM_INSPECAO_NOMES_EFUSE")
    if re.search(r"^\s*default\s+[ym]\b", text["kconfig"], re.M):
        errors.append("KCONFIG_DEFAULT_ON")
    if "obj-$(CONFIG_MTK_MT6899_LVTS_THERMAL)" not in \
            text["makefile"]:
        errors.append("MAKEFILE_FRAGMENTO_DIVERGENTE")
    seen = {}
    for line in text["config"].splitlines():
        line = line.strip()
        m = re.match(r"^(CONFIG_[A-Z0-9_]+)=(.*)$", line)
        mo = re.match(r"^# (CONFIG_[A-Z0-9_]+) is not set$", line)
        sym = (m or mo).group(1) if (m or mo) else None
        if sym:
            if sym in seen:
                errors.append(f"CONFIG_DUPLICADA:{sym}")
            seen[sym] = line
            if m and m.group(2) not in ("y", "m", "n"):
                errors.append(f"CONFIG_MALFORMADA:{line}")
    for sym in OFF:
        if seen.get(sym) != f"# {sym} is not set":
            errors.append(f"CONFIG_NAO_OFF:{sym}={seen.get(sym)}")
    binding = text["binding"]
    if "additionalProperties: false" not in binding and \
            "unevaluatedProperties: false" not in binding:
        errors.append("BINDING_ADDITIONAL_PROPERTIES_NAO_FALSE")
    for prop in ("reg", "interrupts"):
        if not re.search(rf"^\s+{prop}:\s*\n\s+minItems: 4\s*\n"
                         rf"\s+maxItems: 4", binding, re.M):
            errors.append(f"BINDING_{prop.upper()}_MINMAX!=4")
    # Denylist meta-schema: "prop: false" PROIBE a prop (binding
    # fechado); so valor != false abre provider/cooling sem
    # calibracao provada. Parser antigo lia a denylist como
    # abertura e reprovava o positivo real. Mesma forma do
    # flip gate (fixer B8): denylist exata exigida uma vez;
    # abertura, remocao ou duplicata = prop nao provada.
    denied_exact = {"clocks", "clock-names", "resets",
                    "reset-names", "power-domains", "nvmem-cells",
                    "nvmem-cell-names", "cooling-maps",
                    "#cooling-cells"}
    denied = {}
    for name, value in re.findall(
            r'^\s+"?(#[\w-]+|[\w-]+)"?\s*:\s*(\S*)\s*$',
            binding, re.M):
        if name not in denied_exact and "cooling" not in name:
            continue
        if value == "false" and name in denied_exact:
            denied[name] = denied.get(name, 0) + 1
        else:
            errors.append(f"BINDING_PROP_NAO_PROVADA:{name}:")
    for prop in sorted(denied_exact):
        if denied.get(prop, 0) != 1:
            errors.append(
                f"BINDING_DENYLIST:{prop}:x{denied.get(prop, 0)}")
    return True


def check_dts(path, errors, primary):
    raw = read(path, errors)
    if raw is None:
        return None
    dts = strip_comments(raw)
    for tok in ("cooling-maps", "#cooling-cells", "cooling-device"):
        if tok in dts:
            errors.append(f"DTS_COOLING_INVENTADO:{tok}:{path.name}")
    # Overlay &lvts em qualquer arquivo: flip/provider/efuse.
    for m in re.finditer(r"&lvts\s*\{", dts):
        body = node_body(dts[m.start():], r"&lvts")
        if body is None:
            errors.append(f"DTS_OVERLAY_LVTS_ILEGIVEL:{path.name}")
            continue
        if re.search(r'status\s*=\s*"(okay|ok)"', body):
            errors.append(f"DTS_OVERLAY_LVTS_OKAY:{path.name}")
        for prop in PROVIDER_PROPS:
            if re.search(rf"\b{re.escape(prop)}\s*=", body):
                errors.append(
                    f"DTS_OVERLAY_LVTS_PROP_SEM_PROVA:{prop}")
    if not primary:
        if '"mediatek,mt6899-lvts"' in dts:
            errors.append(f"DTS_NO_LVTS_EXTRA:{path.name}")
        return None
    if dts.count('"mediatek,mt6899-lvts"') != 1:
        errors.append("DTS_NO_LVTS!=1")
    body = node_body(dts, r"lvts:\s*thermal-sensor@10315000")
    if body is None:
        errors.append("DTS_NO_LVTS_NAO_ENCONTRADO")
        return None
    statuses = re.findall(r'status\s*=\s*"([^"]+)"', body)
    if statuses != ["disabled"]:
        errors.append(f"DTS_LVTS_NAO_DISABLED:{statuses}")
    for prop in PROVIDER_PROPS:
        if re.search(rf"\b{re.escape(prop)}\s*=", body):
            names = re.findall(r'"(lvts_e_data\d+)"', body)
            errors.append(f"DTS_LVTS_PROP_SEM_PROVA:{prop}:"
                          f"nomes={names}")
    if not re.search(r"#thermal-sensor-cells\s*=\s*<1>\s*;", body):
        errors.append("DTS_THERMAL_SENSOR_CELLS!=1")
    regs = re.findall(r"<0\s+(0x[0-9a-fA-F]+)\s+0\s+0x1000>", body)
    if regs != REG:
        errors.append(f"DTS_REG!=4_JANELAS_PROVADAS:{regs}")
    spis = [int(n) for n in
            re.findall(r"GIC_SPI\s+(\d+)\s+IRQ_TYPE_LEVEL_HIGH", body)]
    if spis != SPI:
        errors.append(f"DTS_SPI!=892/893/290/656:{spis}")
    zones_body = node_body(dts, r"thermal-zones")
    if zones_body is None:
        errors.append("DTS_THERMAL_ZONES_AUSENTE")
        return None
    zones = children(zones_body)
    if [(n, None) for n, _ in zones] != [(n, None) for n, _ in ZONES]:
        errors.append("DTS_ZONAS_NOMES_ORDEM!=29_PROVADAS:"
                      f"{[n for n, _ in zones]}")
    for (name, zbody), (exp_name, exp_chan) in zip(zones, ZONES):
        if name != exp_name:
            continue
        sensors = re.findall(r"thermal-sensors\s*=\s*([^;]+);", zbody)
        if sensors != [f"<&lvts {exp_chan}>"]:
            errors.append(f"DTS_ZONA_SENSOR:{name}={sensors}"
                          f"esperado=<&lvts {exp_chan}>")
        for prop in ("polling-delay", "polling-delay-passive"):
            vals = re.findall(rf"\b{prop}\s*=\s*<([^>]*)>\s*;",
                              zbody)
            if vals != ["0"]:
                errors.append(f"DTS_ZONA_POLLING:{name}:{prop}={vals}")
        trips = children(node_body(zbody, r"trips") or "")
        if len(trips) != 1:
            errors.append(f"DTS_ZONA_TRIPS:{name}={len(trips)}!=1")
            continue
        tbody = trips[0][1]
        exp_type = "critical" if name == "soc-max" else "passive"
        # Exactly once each: a duplicated prop after the good
        # one (temperature/hysteresis/type) must not sail past
        # a first-match search.
        temps = re.findall(r"temperature\s*=\s*<([^>]*)>\s*;", tbody)
        if temps != ["119000"]:
            errors.append(f"DTS_ZONA_TRIP_TEMP:{name}={temps}")
        hysts = re.findall(r"hysteresis\s*=\s*<([^>]*)>\s*;", tbody)
        if hysts != ["2000"]:
            errors.append(f"DTS_ZONA_TRIP_HYST:{name}={hysts}")
        types = re.findall(r'type\s*=\s*"([^"]*)"\s*;', tbody)
        if types != [exp_type]:
            errors.append(f"DTS_ZONA_TRIP_TIPO:{name}={types}")
    return len(zones)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--staging", required=True)
    ap.add_argument("--dts", action="append", required=True,
                    help="primeiro = dtsi principal; demais = overlays")
    args = ap.parse_args()
    errors = []
    if not check_driver(Path(args.staging), errors):
        print(json.dumps({"ok": False, "authorizes_flip": False,
                          "hw": 0, "flashable": False,
                          "errors": errors}, ensure_ascii=False))
        return 2
    zones = None
    for i, dts in enumerate(args.dts):
        got = check_dts(Path(dts), errors, primary=(i == 0))
        if i == 0:
            zones = got
    ok = not errors
    print(json.dumps({"ok": ok, "authorizes_flip": False, "hw": 0,
                      "flashable": False, "zones": zones,
                      "channels": "0..28" if ok else None,
                      "efuse_cells_described": 0,
                      "cooling_maps": 0, "errors": errors},
                     ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
