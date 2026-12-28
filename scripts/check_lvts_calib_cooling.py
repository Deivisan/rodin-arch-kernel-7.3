#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Checker fail-closed LVTS MT6899 (rodin, Linux 7.3, lane 08).

NAO-FLASHABLE, HW=0. Estado provado hoje: no lvts disabled, 29
zonas inertes (canais 0..28, trip vendor 119000 mC / histerese
2000 mC, polling 0, 1 critical + 28 passive), ZERO cooling-maps,
ZERO cooler, ZERO calibracao efuse descrita (lvts_e_data1..9 nao
referenciadas), driver esqueleto que sempre retorna -ENODEV.
Logo: NAO ha protecao termica; zona passiva sem cooling-map nao
mitiga nada e o trip critical nao dispara sem sensor real.

Regra central: qualquer FLIP (status="okay", config =y/=m, gate
true, Kconfig default y/m, binding abrindo clocks/resets/nvmem/
power-domains/cooling) ou qualquer COOLING-MAP / #cooling-cells
e REPROVADO salvo prova estrita simultanea de (a) calibracao
efuse completa e validada em HW e (b) cooler provado em HW que
seja exatamente o alvo do mapa, mais OK explicito do Deivison
no manifesto. Sintaxe perfeita nao e prova. Mesmo com manifesto
valido, authorizes_flip e SEMPRE false: isto e guarda estrutural,
nao autorizacao de flash/flip; o driver continua fail-closed
(sem acesso a registrador, sem zona/cooling registrados) ate uma
mudanca revisada separada.

Manifesto --proof (JSON, tipos estritos; "false"/1 nao valem):
  {"calibration": {"efuse_cells": ["lvts_e_data1",...,"lvts_e_data9"],
                   "hw_validated": true, "source": "<ref>",
                   "sha256": "<64 hex>"},
   "cooler": {"label": "<label DTS>", "hw_validated": true,
              "source": "<ref>", "sha256": "<64 hex>"},
   "deivison_ok": true}
Chaves extras/ausentes, celula parcial/duplicada, sha malformado
ou cooler != alvo do cooling-map => prova invalida => reprova.

Uso: check_lvts_calib_cooling.py --staging DIR [--dts FILE]
     [--proof FILE]
Exit: 0 PASS estrutural, 1 bloqueado, 2 ilegivel/malformado.
"""
import argparse
import json
import re
import sys
from pathlib import Path

EFUSE = [f"lvts_e_data{i}" for i in range(1, 10)]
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
    calib_ok = (
        isinstance(calib, dict)
        and set(calib) == {"efuse_cells", "hw_validated",
                           "source", "sha256"}
        and calib["efuse_cells"] == EFUSE
        and calib["hw_validated"] is True
        and isinstance(calib["source"], str)
        and bool(calib["source"].strip())
        and isinstance(calib["sha256"], str)
        and bool(SHA_RE.match(calib["sha256"])))
    if not calib_ok:
        errors.append("CALIBRACAO_EFUSE_NAO_PROVADA:"
                      "exige lvts_e_data1..9+hw_validated+source+sha256")
    cooler_label = None
    cooler_ok = (
        isinstance(cooler, dict)
        and set(cooler) == {"label", "hw_validated", "source",
                            "sha256"}
        and isinstance(cooler["label"], str)
        and bool(re.fullmatch(r"[A-Za-z_][\w-]*", cooler["label"]))
        and cooler["hw_validated"] is True
        and isinstance(cooler["source"], str)
        and bool(cooler["source"].strip())
        and isinstance(cooler["sha256"], str)
        and bool(SHA_RE.match(cooler["sha256"])))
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
    if args.proof and not proof_ok:
        # Manifesto apresentado mas invalido nunca vira passe.
        pass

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
    # header usa macro (MT6899_LVTS_NUM_CHANNELS 29U), igual ao
    # check-lvts-mt6899.py: exigir macro exata + atribuicao via
    # macro; literal 29 tambem aceito. Mudar valor reprova.
    if not (re.search(r"\.num_channels\s*=\s*29\b", code)
            or (re.search(r"#define\s+MT6899_LVTS_NUM_CHANNELS\s+29U\b",
                          code)
                and re.search(
                    r"\.num_channels\s*=\s*MT6899_LVTS_NUM_CHANNELS\b",
                    code))):
        errors.append("NUM_CHANNELS!=29")
    for tok in FORBIDDEN_CODE:
        if tok in code:
            errors.append(f"ACESSO_PROIBIDO:{tok}")
    if "of_property_present" not in code:
        warnings.append("PROBE_SEM_INSPECAO_DT")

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
    # Binding real fechou com unevaluatedProperties (fase B); o
    # literal additionalProperties ficou obsoleto e reprovava o
    # positivo. Exigir o fechamento ancorado no topo do schema.
    if not re.search(r"^unevaluatedProperties:\s*false\s*$",
                     binding, re.M):
        flips.append("binding:unevaluatedProperties")
    if "const: mediatek,mt6899-lvts" not in binding:
        errors.append("BINDING_COMPATIBLE_DIVERGENTE")
    # Denylist meta-schema: "prop: false" PROIBE a prop (binding
    # fechado, fase B); so valor != false abre provider/cooling
    # sem calibracao/cooler provados. Parser antigo lia a
    # denylist como abertura e reprovava o positivo real.
    # Espelha denied_exact de check-lvts-mt6899.py: denylist
    # exata exigida, remocao/abertura/duplicata = flip.
    denied_exact = {"clocks", "clock-names", "resets",
                    "reset-names", "power-domains", "nvmem-cells",
                    "nvmem-cell-names", "cooling-maps",
                    "#cooling-cells"}
    denied = set()
    for name, value in re.findall(
            r'^\s+"?(#[\w-]+|[\w-]+)"?\s*:\s*(\S*)\s*$',
            binding, re.M):
        if name not in denied_exact and "cooling" not in name:
            continue
        if value == "false" and name in denied_exact:
            denied.add(name)
        else:
            flips.append(f"binding:{name}:")
    if denied != denied_exact:
        flips.append("binding:denylist:"
                     + ",".join(sorted(denied_exact - denied)))

    # --- DTS: 29 zonas inertes, trip vendor, zero cooling -------
    zones = None
    cooling_targets = []
    if args.dts:
        dts_raw = read(Path(args.dts), errors)
        if dts_raw is None:
            print(json.dumps({"ok": False,
                              "authorizes_flip": False,
                              "errors": errors,
                              "warnings": warnings}))
            return 2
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
        if polls != ["0"] * 58:
            errors.append(f"DTS_POLLING_AUSENTE:{len(polls)}!=58")
        # Zonas disabled (lane07): flip/omissao de status de zona
        # nao pode armar protecao sem calibracao (ausente = okay
        # no DT). Escopo = bloco thermal-zones (brace-match), nao
        # ate EOF: no de cooler/cooling apos as zonas nao e zona.
        if "thermal-zones {" not in dts:
            errors.append("DTS_SEM_THERMAL_ZONES")
        else:
            start = dts.index("thermal-zones {")
            depth, end = 0, len(dts)
            for i in range(start, len(dts)):
                if dts[i] == "{":
                    depth += 1
                elif dts[i] == "}":
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
            tz = dts[start:end]
            st = re.findall(r'status\s*=\s*"(\w+)"', tz)
            if st != ["disabled"] * 29:
                errors.append(f"DTS_ZONAS_STATUS!=29disabled:{st}")
        for prop in ("thermal-governor", "sustainable-power"):
            if re.search(rf"\b{prop}\s*=", dts):
                errors.append(f"DTS_GOVERNOR_SEM_CALIBRACAO:{prop}")
        # Cooling: qualquer presenca exige prova completa.
        cooling_targets = re.findall(
            r"cooling-device\s*=\s*<&([\w-]+)", dts)
        has_map = bool(re.search(r"cooling-maps\s*\{", dts))
        has_cells = "#cooling-cells" in dts
        if has_map or has_cells or cooling_targets:
            if not calib_ok:
                errors.append(
                    "COOLING_MAP_SEM_CALIBRACAO_EFUSE_PROVADA")
            if cooler_label is None:
                errors.append("COOLING_MAP_SEM_COOLER_PROVADO")
            elif cooling_targets and \
                    set(cooling_targets) != {cooler_label}:
                errors.append(
                    "COOLING_MAP_ALVO!=COOLER_PROVADO:"
                    f"{sorted(set(cooling_targets))}!={cooler_label}")
            if has_cells and not cooling_targets:
                errors.append(
                    "COOLING_CELLS_SEM_ALVO_PROVADO")
            if proof_ok and cooling_targets and \
                    set(cooling_targets) == {cooler_label}:
                warnings.append(
                    "COOLING_COM_PROVA_ESTRUTURAL:"
                    "flip/flash seguem nao autorizados")

    # --- flip: so com calibracao + cooler provados ---------------
    if flips:
        if not calib_ok:
            errors.append(
                "FLIP_SEM_CALIBRACAO_EFUSE_PROVADA:"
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
        "cooler_proven": cooler_label,
        "errors": errors, "warnings": warnings},
        ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
