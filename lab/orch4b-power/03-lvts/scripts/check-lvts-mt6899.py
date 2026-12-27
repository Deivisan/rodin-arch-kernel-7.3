#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed checker: MT6899 LVTS skeleton (rodin, Linux 7.3).

NAO-FLASHABLE, HW=0. PASS estrutural NUNCA autoriza flip/flash:
authorizes_flip e sempre false. Somente leitura.

Invariantes (fonte: mt6899.dtsi main cce2bc1 + este staging):
  - driver .c/.h: compatible exato mediatek,mt6899-lvts, guard
    retorna -ENODEV, gates hw_validated/calibration/providers/
    cooling todos false, 4 reg windows, 29 canais;
  - zero acesso HW/registro: sem ioremap/readl/writel/regmap/
    devm_clk/reset/irq/nvmem read/thermal zone/cooling no codigo
    (comentarios removidos antes de procurar);
  - Kconfig sem default y/m, Makefile so o objeto do simbolo;
  - config fragment: simbolo + EMULATION + GOV_USER_SPACE off,
    sem duplicada/malformada (ex. ="false");
  - binding: additionalProperties false, sem clocks/resets/
    nvmem-cells/power-domains definidos;
  - se --dts dado: exatamente 1 no lvts, status="disabled",
    29 thermal-sensors &lvts 0..28, zero cooling-maps reais.
Uso: check-lvts-mt6899.py --staging DIR [--dts FILE]
Exit: 0 PASS estrutural, 1 bloqueado (multi-erro), 2 ilegivel.
"""
import argparse
import json
import re
import sys
from pathlib import Path

FORBIDDEN_CODE = (
    "ioremap", "readl", "writel", "readb", "writeb", "regmap_",
    "devm_clk", "clk_get", "devm_reset", "reset_control",
    "request_irq", "devm_request", "nvmem_cell_read",
    "nvmem_cell_get", "thermal_zone_device_register",
    "thermal_of_zone_register", "thermal_cooling_device_register",
    "of_thermal_get_zone_by_name", "power_supply_register",
    "regulator_get", "gpio", "pm_runtime",
    "ioread", "iowrite", "of_iomap", "clk_prepare", "clk_enable",
    "regulator_enable", "regulator_disable", "of_thermal",
    "thermal_zone_device_update",
)
OFF_SYMBOLS = ("CONFIG_MTK_MT6899_LVTS_THERMAL",
               "CONFIG_THERMAL_EMULATION",
               "CONFIG_THERMAL_GOV_USER_SPACE")


def strip_c_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def read(path, errors):
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"ILEGIVEL:{path.name}:{exc.__class__.__name__}")
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--staging", required=True)
    ap.add_argument("--dts")
    args = ap.parse_args()
    root = Path(args.staging)
    errors, warnings = [], []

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
        print(json.dumps({"ok": False, "authorizes_flip": False,
                          "errors": errors}))
        return 2

    code = strip_c_comments(text["c"] + "\n" + text["h"])
    if code.count('"mediatek,mt6899-lvts"') < 2:
        errors.append("COMPATIBLE_AUSENTE_OU_DIVERGENTE")
    if "mt6899_lvts_probe_guard" not in code or "-ENODEV" not in code:
        errors.append("GUARD_ENODEV_AUSENTE")
    for gate in ("hw_validated", "calibration_described",
                 "providers_described", "cooling_allowed"):
        if not re.search(rf"\.{gate}\s*=\s*false", code):
            errors.append(f"GATE_NAO_FALSE:{gate}")
        if re.search(rf"\b{gate}\s*=\s*true", code):
            errors.append(f"GATE_TRUE:{gate}")
    for field, want in (("num_reg_windows", "4"),
                        ("num_channels", "29")):
        vals = re.findall(rf"\.{field}\s*=\s*(\d+)", code)
        if vals != [want]:
            errors.append(f"{field.upper()}!={want}:{vals}")
    for tok in FORBIDDEN_CODE:
        if tok in code:
            errors.append(f"ACESSO_PROIBIDO:{tok}")
    # Probe so pode inspecionar existencia de propriedade no DT.
    if "of_property_present" not in code:
        warnings.append("PROBE_SEM_INSPECAO_DT")

    if "config MTK_MT6899_LVTS_THERMAL" not in text["kconfig"]:
        errors.append("KCONFIG_SIMBOLO_AUSENTE")
    if re.search(r"^\s*default\s+[ym]\b", text["kconfig"], re.M):
        errors.append("KCONFIG_DEFAULT_ON")
    if re.search(r"^\s*(select|imply)\s+MTK_MT6899_LVTS_THERMAL\b",
                 text["kconfig"], re.M) or \
            re.search(r"^\s*def_bool\s+[ym]\b", text["kconfig"], re.M):
        errors.append("KCONFIG_SELECT_FORCA_SIMBOLO")
    if "obj-$(CONFIG_MTK_MT6899_LVTS_THERMAL)" not in text["makefile"] \
            or "mt6899-lvts.o" not in text["makefile"]:
        errors.append("MAKEFILE_FRAGMENTO_DIVERGENTE")
    for line in text["makefile"].splitlines():
        if "mt6899-lvts.o" in line and not line.strip().startswith(
                "obj-$(CONFIG_MTK_MT6899_LVTS_THERMAL)"):
            errors.append(f"MAKEFILE_OBJ_INCONDICIONAL:{line.strip()}")

    seen = {}
    for line in text["config"].splitlines():
        line = line.strip()
        m = re.match(r"^(CONFIG_[A-Z0-9_]+)=(.*)$", line)
        m_off = re.match(r"^# (CONFIG_[A-Z0-9_]+) is not set$", line)
        sym = (m or m_off).group(1) if (m or m_off) else None
        if sym:
            if sym in seen:
                errors.append(f"CONFIG_DUPLICADA:{sym}")
            seen[sym] = line
            if m and m.group(2) not in ("y", "m", "n"):
                errors.append(f"CONFIG_MALFORMADA:{line}")
    for sym in OFF_SYMBOLS:
        if seen.get(sym) != f"# {sym} is not set":
            errors.append(f"CONFIG_NAO_OFF:{sym}={seen.get(sym)}")

    binding = text["binding"]
    if "additionalProperties: false" not in binding or \
            "additionalProperties: true" in binding:
        errors.append("BINDING_ADDITIONAL_PROPERTIES_NAO_FALSE")
    if "const: mediatek,mt6899-lvts" not in binding:
        errors.append("BINDING_COMPATIBLE_DIVERGENTE")
    for prop in ("clocks:", "resets:", "nvmem-cells:",
                 "power-domains:", "cooling"):
        if re.search(rf"^\s+[\"']?{re.escape(prop.rstrip(':'))}[\"']?\s*:",
                     binding, re.M):
            errors.append(f"BINDING_PROP_NAO_PROVADA:{prop}")

    zones = None
    if args.dts:
        dts_raw = read(Path(args.dts), errors)
        if dts_raw is None:
            print(json.dumps({"ok": False, "authorizes_flip": False,
                              "errors": errors}))
            return 2
        dts = strip_c_comments(dts_raw)
        if dts.count('"mediatek,mt6899-lvts"') != 1:
            errors.append("DTS_NO_LVTS!=1")
        node = re.search(r"lvts:\s*thermal-sensor@10315000\s*\{(.*?)\};",
                         dts, re.S)
        if not node:
            errors.append("DTS_NO_LVTS_NAO_ENCONTRADO")
        else:
            body = node.group(1)
            if 'status = "disabled"' not in body:
                errors.append("DTS_LVTS_NAO_DISABLED")
            for prop in ("clocks", "resets", "nvmem-cells",
                         "power-domains"):
                if re.search(rf"\b{prop}\s*=", body):
                    warnings.append(f"DTS_LVTS_TEM_{prop.upper()}")
        chans = [int(n) for n in
                 re.findall(r"thermal-sensors\s*=\s*<&lvts\s+(\d+)>", dts)]
        zones = len(chans)
        if sorted(chans) != list(range(29)):
            errors.append(f"DTS_CANAIS!=0..28:{sorted(chans)}")
        if "cooling-maps" in dts or "#cooling-cells" in dts:
            errors.append("DTS_COOLING_INVENTADO")

    ok = not errors
    print(json.dumps({"ok": ok, "authorizes_flip": False,
                      "zones": zones, "errors": errors,
                      "warnings": warnings}, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
