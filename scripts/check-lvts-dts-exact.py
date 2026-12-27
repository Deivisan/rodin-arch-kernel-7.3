#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed exact-DTS checker: MT6899 LVTS (rodin, 7.3).

NAO-FLASHABLE, HW=0, authorizes_flip sempre false. Somente
leitura. Complementa check-lvts-mt6899.py fechando dois furos
dele: (1) reg/interrupts/#thermal-sensor-cells do no lvts nao
eram conferidos -- mutar endereco ou SPI passava; (2) props
de provider nao provadas (clocks/resets/nvmem-cells/
power-domains) no no geravam so warning, nao erro.
Aqui: qualquer divergencia do no descrito em mt6899.dtsi
(4 reg windows, SPIs 892/893/290/656, cells=1, disabled,
canais 0..28, zero cooling) e erro. Tambem exige o gate de
identidade (mt6899-lvts-gate.h) sem caminho de sucesso e o
driver sem tokens de acesso HW (lista expandida).
Uso: check-lvts-dts-exact.py --dts FILE --gate FILE [--driver FILE]
Exit: 0 PASS estrutural, 1 bloqueado, 2 ilegivel.
"""
import argparse
import json
import re
import sys
from pathlib import Path

REG_WINDOWS = ("0x10315000", "0x10316000", "0x19004000", "0x13ff0000")
SPIS = (892, 893, 290, 656)
PROVIDER_PROPS = ("clocks", "resets", "nvmem-cells", "nvmem-cell-names",
                  "power-domains", "cooling-cells")
FORBIDDEN_DRIVER = (
    "ioremap", "of_iomap", "platform_get_resource", "readl", "writel",
    "ioread", "iowrite", "regmap_", "devm_clk", "clk_get",
    "devm_reset", "reset_control", "request_irq", "devm_request",
    "nvmem_cell_read", "nvmem_cell_get", "thermal_zone_device_register",
    "thermal_of_zone_register", "thermal_cooling_device_register",
    "devm_thermal", "regulator_get", "pm_runtime", "get_temp",
)


def strip_c_comments(text):
    """Remove comentarios sem apagar codigo entre aspas falsas:
    "/*" dentro de string nao abre comentario (senao return 0
    entre duas strings some do checker mas compila)."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            out.append(" ")
        elif text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif text[i] in "\"'":
            q, j = text[i], i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == q:
                    j += 1
                    break
                if text[j] == "\n" and q == "'":
                    break
                j += 1
            out.append(text[i:j])
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def check_dts(dts_raw):
    errors = []
    dts = strip_c_comments(dts_raw)
    if dts.count('"mediatek,mt6899-lvts"') != 1:
        errors.append("DTS_NO_LVTS!=1")
    node = re.search(r"lvts:\s*thermal-sensor@10315000\s*\{(.*?)\n\t\t\};",
                     dts, re.S)
    if not node:
        return errors + ["DTS_NO_LVTS_NAO_ENCONTRADO"]
    body = node.group(1)
    # Exatamente um status, disabled: um segundo status="okay"
    # no no (ou lista) nao pode passar atras do disabled.
    statuses = re.findall(r'(?<![\w-])status\s*=\s*"([^"]*)"', body)
    if statuses != ["disabled"] or len(
            re.findall(r"(?<![\w-])status\s*=", body)) != 1 \
            or "/delete-" in body:
        errors.append(f"DTS_LVTS_STATUS!=[disabled]:{statuses}")
    # Override &lvts { status="okay"; clocks=...; } fora do no
    # habilita sem tocar o corpo conferido. So refs de canal
    # thermal-sensors = <&lvts N> sao legitimas.
    refs = re.sub(r"thermal-sensors\s*=\s*<&lvts\s+\d+>", "", dts)
    if "&lvts" in refs:
        errors.append("DTS_LVTS_OVERRIDE")
    if "#thermal-sensor-cells = <1>" not in body:
        errors.append("DTS_CELLS!=1")
    regs = re.findall(r"<0\s+(0x[0-9a-fA-F]+)\s+0\s+0x1000>", body)
    if tuple(r.lower() for r in regs) != REG_WINDOWS:
        errors.append(f"DTS_REG_WINDOWS_DIVERGENTES:{regs}")
    spis = [int(n) for n in
            re.findall(r"GIC_SPI\s+(\d+)\s+IRQ_TYPE_LEVEL_HIGH", body)]
    if tuple(spis) != SPIS:
        errors.append(f"DTS_SPIS_DIVERGENTES:{spis}")
    for prop in PROVIDER_PROPS:
        if re.search(rf"(?<![\w-]){re.escape(prop)}\s*=", body):
            errors.append(f"DTS_PROP_NAO_PROVADA:{prop}")
    chans = [int(n) for n in
             re.findall(r"thermal-sensors\s*=\s*<&lvts\s+(\d+)>", dts)]
    if sorted(chans) != list(range(29)):
        errors.append(f"DTS_CANAIS!=0..28:{sorted(chans)}")
    if "cooling-maps" in dts or "#cooling-cells" in dts:
        errors.append("DTS_COOLING_INVENTADO")
    return errors


def check_gate(gate_raw):
    errors = []
    code = strip_c_comments(gate_raw)
    if '"mediatek,mt6899-lvts"' not in code:
        errors.append("GATE_COMPATIBLE_DIVERGENTE")
    if not re.search(r"#define\s+MT6899_LVTS_GATE_NUM_REG_WINDOWS\s+4U\b",
                     code):
        errors.append("GATE_REG_WINDOWS!=4")
    if not re.search(r"#define\s+MT6899_LVTS_GATE_NUM_CHANNELS\s+29U\b",
                     code):
        errors.append("GATE_CHANNELS!=29")
    if "mt6899_lvts_identity_gate" not in code:
        errors.append("GATE_AUSENTE")
    # Fail-closed: todo return do gate e recusa nomeada.
    # return (0)/0x0/!1/variavel = sucesso disfarcado.
    returns = [r.strip() for r in
               re.findall(r"\breturn\s+([^;]+);", code)]
    if not returns or "-ENODEV" not in returns or any(
            r not in ("-EINVAL", "-ENODEV") for r in returns):
        errors.append(f"GATE_RETORNO_NAO_RECUSA:{returns}")
    for tok in FORBIDDEN_DRIVER:
        if tok in code:
            errors.append(f"GATE_ACESSO_PROIBIDO:{tok}")
    return errors


def check_driver(driver_raw):
    errors = []
    code = strip_c_comments(driver_raw)
    for tok in FORBIDDEN_DRIVER:
        if tok in code:
            errors.append(f"DRIVER_ACESSO_PROIBIDO:{tok}")
    for gate in ("hw_validated", "calibration_described",
                 "providers_described", "cooling_allowed"):
        # false presente nao basta: um segundo .gate = true
        # (designated initializer duplicado, ultimo vence) ou
        # ->gate = true depois reabriria o gate em silencio.
        if not re.search(rf"\.{gate}\s*=\s*false", code) \
                or re.search(rf"\b{gate}\s*=\s*(?:true|1)\b",
                             code):
            errors.append(f"DRIVER_GATE_NAO_FALSE:{gate}")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dts", required=True)
    ap.add_argument("--gate", required=True)
    ap.add_argument("--driver")
    args = ap.parse_args()
    errors = []
    texts = {}
    for key, path in (("dts", args.dts), ("gate", args.gate),
                      ("driver", args.driver)):
        if path is None:
            continue
        try:
            texts[key] = Path(path).read_text(encoding="utf-8")
        except OSError as exc:
            errors.append(f"ILEGIVEL:{key}:{exc.__class__.__name__}")
    if errors:
        print(json.dumps({"ok": False, "authorizes_flip": False,
                          "errors": errors}))
        return 2
    errors = check_dts(texts["dts"]) + check_gate(texts["gate"])
    if "driver" in texts:
        errors += check_driver(texts["driver"])
    print(json.dumps({"ok": not errors, "authorizes_flip": False,
                      "errors": errors}, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
