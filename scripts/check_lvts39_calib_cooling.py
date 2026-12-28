#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Lane 39: gate anti-flip LVTS MT6899 (calibracao + cooling).

NAO-FLASHABLE, HW=0. Delta sobre a lane 08 estrutural: a forma
vendor da calibracao ja documentada no repo (fonte-interna-nao-publica
docs/arch1-lvts-{thermal-audit,shape-and-math}.md) e exigida
EXATA numa eventual prova -- 9 celulas lvts_e_data1..9 do
provider mediatek,devinfo (efuse@11f10000), comprimentos
52,8,4,12,20,4,4,8,4 bytes = 116 bytes / 29 words, fallback
de coeficientes default INATIVO. Comprimento redistribuido
com o mesmo total, celula parcial, provider trocado ou
fallback ativo reprovam: o parser vendor concatena words e
um bloco curto desloca todos os coeficientes seguintes, e
temperatura plausivel via fallback nao prova die calibrado.
Nenhum valor de eFuse e lido, pedido ou aceito aqui.

Cooling: vendor ships ZERO cooling-maps e nenhum
#cooling-cells de CPU (auditoria + DTS 7.3). Nenhum mapa e
inventado nesta lane; qualquer cooling-map/#cooling-cells/
cooling-device, status="okay", config =y/=m, gate true,
default y/m ou binding abrindo clocks/resets/nvmem-cells/
power-domains/cooling e FLIP e so passa estruturalmente com
prova completa simultanea (calibracao exata HW-validada +
cooler HW-validado == alvo do mapa + OK do Deivison).
Mesmo assim authorizes_flip e SEMPRE false e o driver
esqueleto segue -ENODEV: isto e guarda, nao autorizacao.

Prova --proof (JSON, tipos estritos; 1/"true" nao valem):
  {"calibration": {"efuse_cells": ["lvts_e_data1",...,"lvts_e_data9"],
                   "cell_lengths": [52,8,4,12,20,4,4,8,4],
                   "total_bytes": 116, "words": 29,
                   "provider": "mediatek,devinfo",
                   "fallback_active": false,
                   "hw_validated": true, "source": "<ref>",
                   "sha256": "<64 hex>"},
   "cooler": {"label": "<label DTS>", "hw_validated": true,
              "source": "<ref>", "sha256": "<64 hex>"},
   "deivison_ok": true}

Uso: check_lvts39_calib_cooling.py --staging DIR [--dts FILE]
     [--proof FILE]
Exit: 0 PASS estrutural, 1 bloqueado, 2 ilegivel/malformado.
"""
import argparse
import json
import re
import sys
from pathlib import Path

EFUSE = [f"lvts_e_data{i}" for i in range(1, 10)]
CELL_LENGTHS = [52, 8, 4, 12, 20, 4, 4, 8, 4]
TOTAL_BYTES = 116
WORDS = 29
PROVIDER = "mediatek,devinfo"
FORBIDDEN_CODE = (
    "ioremap", "readl", "writel", "readb", "writeb", "regmap_",
    "devm_clk", "clk_get", "devm_reset", "reset_control",
    "request_irq", "devm_request", "nvmem_cell_read",
    "nvmem_cell_get", "thermal_zone_device_register",
    "thermal_of_zone_register", "thermal_cooling_device_register",
    "devm_thermal", "of_thermal_get_zone_by_name", "regulator_get",
    "pm_runtime",
)
OFF_SYMBOLS = ("CONFIG_MTK_MT6899_LVTS_THERMAL",
               "CONFIG_THERMAL_EMULATION",
               "CONFIG_THERMAL_GOV_USER_SPACE")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def read(path, errors):
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"ILEGIVEL:{path.name}:{exc.__class__.__name__}")
        return None


def _sha_ok(v):
    return isinstance(v, str) and bool(SHA_RE.match(v))


def _src_ok(v):
    return isinstance(v, str) and bool(v.strip())


def valid_proof(path, errors):
    """Return (calib_ok, cooler_label_or_None). Strict types."""
    if path is None:
        return False, None
    raw = read(Path(path), errors)
    if raw is None:
        return False, None
    try:
        doc = json.loads(raw)
    except ValueError:
        errors.append("PROOF_JSON_MALFORMADO")
        return False, None
    if not isinstance(doc, dict) or set(doc) != {
            "calibration", "cooler", "deivison_ok"}:
        errors.append("PROOF_CHAVES_INVALIDAS")
        return False, None
    if doc["deivison_ok"] is not True:
        errors.append("PROOF_SEM_OK_DEIVISON")
        return False, None
    calib, cooler = doc["calibration"], doc["cooler"]

    calib_ok = True
    if not isinstance(calib, dict) or set(calib) != {
            "efuse_cells", "cell_lengths", "total_bytes", "words",
            "provider", "fallback_active", "hw_validated",
            "source", "sha256"}:
        errors.append("CALIBRACAO_CHAVES_INVALIDAS")
        calib_ok = False
    else:
        if calib["efuse_cells"] != EFUSE:
            errors.append("CALIBRACAO_CELULAS!=lvts_e_data1..9")
            calib_ok = False
        # Exact per-cell lengths: same-total redistribution shifts
        # every following coefficient in the vendor parser.
        if calib["cell_lengths"] != CELL_LENGTHS:
            errors.append(
                f"CALIBRACAO_COMPRIMENTOS!={CELL_LENGTHS}:"
                f"{calib['cell_lengths']}")
            calib_ok = False
        if calib["total_bytes"] != TOTAL_BYTES or \
                isinstance(calib["total_bytes"], bool):
            errors.append("CALIBRACAO_TOTAL_BYTES!=116")
            calib_ok = False
        if calib["words"] != WORDS or \
                isinstance(calib["words"], bool):
            errors.append("CALIBRACAO_WORDS!=29")
            calib_ok = False
        if calib["provider"] != PROVIDER:
            errors.append(
                f"CALIBRACAO_PROVIDER!={PROVIDER}:"
                f"{calib['provider']!r}")
            calib_ok = False
        if calib["fallback_active"] is not False:
            errors.append(
                "CALIBRACAO_FALLBACK_NAO_DESPROVADO:"
                "coeficiente default nao prova calibracao")
            calib_ok = False
        if calib["hw_validated"] is not True:
            errors.append("CALIBRACAO_SEM_HW_VALIDATED")
            calib_ok = False
        if not _src_ok(calib["source"]) or \
                re.search(r"fallback|default\s+coef",
                          str(calib["source"]), re.I):
            errors.append("CALIBRACAO_SOURCE_INVALIDA_OU_FALLBACK")
            calib_ok = False
        if not _sha_ok(calib["sha256"]):
            errors.append("CALIBRACAO_SHA256_INVALIDO")
            calib_ok = False

    cooler_label = None
    cooler_ok = (
        isinstance(cooler, dict)
        and set(cooler) == {"label", "hw_validated", "source",
                            "sha256"}
        and isinstance(cooler["label"], str)
        and bool(re.fullmatch(r"[A-Za-z_][\w-]*", cooler["label"]))
        and cooler["hw_validated"] is True
        and _src_ok(cooler["source"])
        and _sha_ok(cooler["sha256"]))
    if cooler_ok:
        cooler_label = cooler["label"]
    else:
        errors.append("COOLER_NAO_PROVADO:"
                      "exige label+hw_validated+source+sha256")
    return calib_ok, cooler_label


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--staging", required=True)
    ap.add_argument("--dts")
    ap.add_argument("--proof")
    args = ap.parse_args()
    root = Path(args.staging)
    errors, warnings = [], []
    calib_ok, cooler_label = valid_proof(args.proof, errors)
    proof_ok = calib_ok and cooler_label is not None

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
    dts_path = Path(args.dts) if args.dts else (
        root / "arch/arm64/boot/dts/mediatek/mt6899.dtsi")
    dts_raw = read(dts_path, errors) if dts_path.exists() else None
    if any(v is None for v in text.values()):
        print(json.dumps({"ok": False, "authorizes_flip": False,
                          "hw": 0, "flashable": False,
                          "errors": errors, "warnings": warnings}))
        return 2

    flips = []

    # --- driver: esqueleto fail-closed, zero HW/cooling ---------
    code = strip_comments(text["c"] + "\n" + text["h"])
    if code.count('"mediatek,mt6899-lvts"') < 2:
        errors.append("COMPATIBLE_AUSENTE_OU_DIVERGENTE")
    if "mt6899_lvts_probe_guard" not in code or \
            code.count("return -ENODEV") < 3:
        errors.append("GUARD_ENODEV_INCONDICIONAL_AUSENTE")
    for gate in ("hw_validated", "calibration_described",
                 "providers_described", "cooling_allowed"):
        if re.search(rf"\.{gate}\s*=\s*true", code):
            flips.append(f"gate:{gate}")
        elif not re.search(rf"\.{gate}\s*=\s*false", code):
            errors.append(f"GATE_NAO_FALSE:{gate}")
    if not re.search(r"\.num_reg_windows\s*=\s*4\b", code):
        errors.append("NUM_REG_WINDOWS!=4")
    if not re.search(r"\.num_channels\s*=\s*29\b", code):
        errors.append("NUM_CHANNELS!=29")
    for tok in FORBIDDEN_CODE:
        if tok in code:
            errors.append(f"ACESSO_PROIBIDO:{tok}")

    # --- Kconfig/Makefile/config --------------------------------
    if "config MTK_MT6899_LVTS_THERMAL" not in text["kconfig"]:
        errors.append("KCONFIG_SIMBOLO_AUSENTE")
    if re.search(r"^\s*default\s+[ym]\b", text["kconfig"], re.M):
        flips.append("kconfig:default")
    if "obj-$(CONFIG_MTK_MT6899_LVTS_THERMAL)" not in \
            text["makefile"] or "mt6899-lvts.o" not in \
            text["makefile"]:
        errors.append("MAKEFILE_FRAGMENTO_DIVERGENTE")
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
            flips.append(f"config:{sym}={seen.get(sym)}")

    # --- binding fechado -----------------------------------------
    binding = text["binding"]
    if "additionalProperties: false" not in binding:
        flips.append("binding:additionalProperties")
    if "const: mediatek,mt6899-lvts" not in binding:
        errors.append("BINDING_COMPATIBLE_DIVERGENTE")
    for prop in ("clocks:", "resets:", "nvmem-cells:",
                 "power-domains:", "cooling"):
        if re.search(rf"^\s+{re.escape(prop)}", binding, re.M):
            flips.append(f"binding:{prop}")

    # --- DTS: 29 zonas inertes, trip vendor, zero cooling -------
    zones = None
    cooling_targets = []
    if dts_raw is not None:
        dts = strip_comments(dts_raw)
        if dts.count('"mediatek,mt6899-lvts"') != 1:
            errors.append("DTS_NO_LVTS!=1")
        node = re.search(
            r"lvts:\s*thermal-sensor@10315000\s*\{(.*?)\n\t\t\};",
            dts, re.S) or re.search(
            r"lvts:\s*thermal-sensor@10315000\s*\{(.*?)\};",
            dts, re.S)
        if not node:
            errors.append("DTS_NO_LVTS_NAO_ENCONTRADO")
        else:
            body = node.group(1)
            if 'status = "okay"' in body or \
                    'status = "ok"' in body:
                flips.append("dts:status-okay")
            elif 'status = "disabled"' not in body:
                errors.append("DTS_LVTS_SEM_STATUS_DISABLED")
            for prop in ("clocks", "resets", "power-domains"):
                if re.search(rf"\b{prop}\s*=", body):
                    flips.append(f"dts:{prop}")
            if re.search(r"\bnvmem-cells\s*=", body):
                names = re.findall(r'"(lvts_e_data\d+)"', body)
                if names != EFUSE:
                    errors.append(
                        "DTS_NVMEM_CELLS!=lvts_e_data1..9:"
                        f"{names}")
                else:
                    flips.append("dts:nvmem-cells")
        chans = [int(n) for n in re.findall(
            r"thermal-sensors\s*=\s*<&lvts\s+(\d+)>", dts)]
        zones = len(chans)
        if sorted(chans) != list(range(29)):
            errors.append(f"DTS_CANAIS!=0..28:{sorted(chans)}")
        temps = re.findall(r"temperature\s*=\s*<(\d+)>", dts)
        if temps != ["119000"] * 29:
            errors.append(
                f"DTS_TRIP!=119000x29:{len(temps)}:"
                f"{sorted(set(temps))}")
        hyst = re.findall(r"hysteresis\s*=\s*<(\d+)>", dts)
        if hyst != ["2000"] * 29:
            errors.append(f"DTS_HISTERESIS!=2000x29:{len(hyst)}")
        types = re.findall(r'type\s*=\s*"(\w+)"', dts)
        if types.count("critical") != 1 or \
                types.count("passive") != 28:
            errors.append(
                f"DTS_TIPOS!=1critical+28passive:{types}")
        polls = re.findall(
            r"polling-delay(?:-passive)?\s*=\s*<(\d+)>", dts)
        if any(p != "0" for p in polls):
            errors.append(f"DTS_POLLING!=0:{sorted(set(polls))}")
        cooling_targets = re.findall(
            r"cooling-device\s*=\s*<&([\w-]+)", dts)
        has_map = bool(re.search(r"cooling-maps\s*\{", dts))
        has_cells = "#cooling-cells" in dts
        if has_map or has_cells or cooling_targets:
            if not calib_ok:
                errors.append(
                    "COOLING_MAP_SEM_CALIBRACAO_EXATA_PROVADA")
            if cooler_label is None:
                errors.append("COOLING_MAP_SEM_COOLER_PROVADO")
            elif cooling_targets and \
                    set(cooling_targets) != {cooler_label}:
                errors.append(
                    "COOLING_MAP_ALVO!=COOLER_PROVADO:"
                    f"{sorted(set(cooling_targets))}!={cooler_label}")
            if has_cells and not cooling_targets:
                errors.append("COOLING_CELLS_SEM_ALVO_PROVADO")
            if proof_ok and cooling_targets and \
                    set(cooling_targets) == {cooler_label}:
                warnings.append(
                    "COOLING_COM_PROVA_ESTRUTURAL:"
                    "flip/flash seguem nao autorizados")

    # --- flip: so com calibracao exata + cooler provados --------
    if flips:
        if not calib_ok:
            errors.append(
                "FLIP_SEM_CALIBRACAO_EXATA_PROVADA:"
                + ",".join(flips))
        if cooler_label is None:
            errors.append("FLIP_SEM_COOLER_PROVADO:"
                          + ",".join(flips))
        if proof_ok:
            warnings.append(
                "FLIP_COM_PROVA_ESTRUTURAL:"
                + ",".join(flips)
                + ":driver segue -ENODEV, flip/flash nao "
                  "autorizados")

    ok = not errors
    print(json.dumps({
        "ok": ok, "authorizes_flip": False, "hw": 0,
        "flashable": False, "zones": zones,
        "trip_mc": 119000, "cooling_targets": cooling_targets,
        "calibration_proven": calib_ok,
        "calibration_shape": {
            "efuse_cells": EFUSE, "cell_lengths": CELL_LENGTHS,
            "total_bytes": TOTAL_BYTES, "words": WORDS,
            "provider": PROVIDER},
        "cooler_proven": cooler_label,
        "errors": errors, "warnings": warnings},
        ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
