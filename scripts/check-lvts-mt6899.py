#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed checker: MT6899 LVTS skeleton (rodin, Linux 7.3).

NAO-FLASHABLE, HW=0. PASS estrutural NUNCA autoriza flip/flash:
authorizes_flip e sempre false. Somente leitura.
Lane 27-placar4: logica extraida p/ check_texts() (negativos em
memoria, sem copytree da arvore); CLI e invariantes identicos ao
checker creditado em termica-lvts/checker (lane 05/20):
  - driver .c/.h: compatible exato, guard -ENODEV, gates false,
    4 reg windows, 29 canais, zero acesso HW/registro;
  - Kconfig sem default y/m; fragmento com simbolos off;
  - binding additionalProperties false, sem props nao provadas;
  - calibracao no binding: properties/required sao allowlist
    exata (5 props) e nao ha composicao (allOf/$ref/
    patternProperties/additionalProperties) -- senao nvmem
    (lvts_e_data1..9) entra avaliado por schema composto ou
    por prop nova (nvmem-cell-names, mediatek,*) sem a lista
    de props proibidas perceber, e o no parece probe-ready;
  - --dts: 1 no lvts disabled, canais 0..28, zero cooling.
  - build compile-only: mt6899-lvts.o em OBJECTS do mini-build,
    gate.h copiado no overlay e guardas pos-Image (sem probe no
    System.map, sem .ko); simbolo segue off, compilar != habilitar;
  - log de recusa do probe: formato dev_err com calib-gate,
    provider-gate, arm-gate, trip-armed e cooling-armed, nº de
    conversoes == nº de argumentos e os cinco ultimos argumentos
    nessa ordem (placeholder sem arg =
    leitura varargs indefinida e gate logado como lixo).
Uso: check-lvts-mt6899.py --staging DIR [--dts FILE]
Exit: 0 PASS estrutural, 1 bloqueado, 2 ilegivel.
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
)
OFF_SYMBOLS = ("CONFIG_MTK_MT6899_LVTS_THERMAL",
               "CONFIG_THERMAL_EMULATION",
               "CONFIG_THERMAL_GOV_USER_SPACE")
FILES = {
    "c": "drivers/thermal/mt6899-lvts.c",
    "h": "drivers/thermal/mt6899-lvts.h",
    "kconfig": "drivers/thermal/Kconfig.mt6899-lvts",
    "makefile": "drivers/thermal/Makefile.mt6899-lvts",
    "config": "arch/arm64/configs/rodin-73-lvts.config",
    "binding": "Documentation/devicetree/bindings/thermal"
               "/mediatek,mt6899-lvts.yaml",
    "minibuild": "scripts/ci/mini-build.sh",
}


def strip_c_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def read(path, errors):
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        errors.append(f"ILEGIVEL:{path.name}:{exc.__class__.__name__}")
        return None


def check_texts(text, dts_raw=None):
    """text: {chave FILES: conteudo} -> (errors, warnings, zones)."""
    errors, warnings, zones = [], [], None
    code = strip_c_comments(text["c"] + "\n" + text["h"])
    if code.count('"mediatek,mt6899-lvts"') < 2:
        errors.append("COMPATIBLE_AUSENTE_OU_DIVERGENTE")
    if "mt6899_lvts_probe_guard" not in code or "-ENODEV" not in code:
        errors.append("GUARD_ENODEV_AUSENTE")
    for gate in ("hw_validated", "calibration_described",
                 "providers_described", "cooling_allowed"):
        if not re.search(rf"\.{gate}\s*=\s*false", code):
            errors.append(f"GATE_NAO_FALSE:{gate}")
    if not re.search(r"\.num_reg_windows\s*=\s*4\b", code):
        errors.append("NUM_REG_WINDOWS!=4")
    # header usa macro (MT6899_LVTS_NUM_CHANNELS 29U); exigir macro
    # exata + atribuicao via macro: mudar valor/nome reprova.
    if not re.search(r"#define\s+MT6899_LVTS_NUM_CHANNELS\s+29U\b", code) \
            or not re.search(
                r"\.num_channels\s*=\s*MT6899_LVTS_NUM_CHANNELS\b", code):
        errors.append("NUM_CHANNELS!=29")
    for tok in FORBIDDEN_CODE:
        if tok in code:
            errors.append(f"ACESSO_PROIBIDO:{tok}")
    if "of_property_present" not in code:
        warnings.append("PROBE_SEM_INSPECAO_DT")
    # Log de recusa: cada gate calculado tem que ser o argumento
    # do seu placeholder. Sem paridade formato/args o dev_err le
    # varargs alem do passado (UB) e o provider-gate vira lixo,
    # escondendo justamente a recusa que o log existe p/ nomear.
    log = re.search(r'dev_err\(dev,\s*"([^"]*)"\s*,(.*?)\);',
                    strip_c_comments(text["c"]), re.S)
    if not log or "calib-gate=%d" not in log.group(1) \
            or "provider-gate=%d" not in log.group(1) \
            or "arm-gate=%d" not in log.group(1) \
            or "trip-armed=%d" not in log.group(1) \
            or "cooling-armed=%d" not in log.group(1):
        errors.append("LOG_GATE_AUSENTE")
    else:
        conv = len(re.findall(r"%(?!%)", log.group(1)))
        args, depth, cur = [], 0, ""
        for ch in log.group(2):
            if ch in "([{":
                depth += 1
            elif ch in ")]}":
                depth -= 1
            if ch == "," and depth == 0:
                args.append(cur.strip())
                cur = ""
            else:
                cur += ch
        if cur.strip():
            args.append(cur.strip())
        if conv != len(args):
            errors.append(
                f"LOG_FMT_ARGS_DIVERGENTE:{conv}!={len(args)}")
        elif args[-5:] != ["calib_gate", "provider_gate",
                           "arm_gate", "arm_state.trip_armed",
                           "arm_state.cooling_armed"]:
            errors.append(f"LOG_GATE_ARGS_ORDEM:{args[-5:]}")
    if "config MTK_MT6899_LVTS_THERMAL" not in text["kconfig"]:
        errors.append("KCONFIG_SIMBOLO_AUSENTE")
    if re.search(r"^\s*default\s+[ym]\b", text["kconfig"], re.M):
        errors.append("KCONFIG_DEFAULT_ON")
    if "obj-$(CONFIG_MTK_MT6899_LVTS_THERMAL)" not in text["makefile"] \
            or "mt6899-lvts.o" not in text["makefile"]:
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
            errors.append(f"CONFIG_NAO_OFF:{sym}={seen.get(sym)}")
    binding = text["binding"]
    if "additionalProperties: false" not in binding and \
            "unevaluatedProperties: false" not in binding:
        errors.append("BINDING_ADDITIONAL_PROPERTIES_NAO_FALSE")
    if "const: mediatek,mt6899-lvts" not in binding:
        errors.append("BINDING_COMPATIBLE_DIVERGENTE")
    # status opcional = "okay" por omissao em DT: exigir pin
    # const disabled + required, senao apagar a linha habilita.
    if not re.search(r"^  status:\n    const: disabled$",
                     binding, re.M) \
            or not re.search(r"^  - status$", binding, re.M):
        errors.append("BINDING_STATUS_NAO_PINADO_DISABLED")
    if "mt6899_lvts_efuse_presence_gate" not in text["h"] \
            or "mt6899_lvts_efuse_presence_gate(" not in text["c"]:
        errors.append("EFUSE_PRESENCE_GATE_AUSENTE")
    # Entradas de properties: comentario YAML (  # ...) nao e
    # prop; "prop: false" e denylist explicita (meta-schema),
    # nao prop provada -- o parser antigo lia os dois como
    # properties e reprovava o binding correto.
    props_blk0 = re.search(
        r"^properties:\n(.*?)^(?:propertyNames|required):",
        binding, re.M | re.S)
    entries = re.findall(
        r'^  (?=\S)(?!# )"?([^"\n:]+)"?:[ \t]*(\S.*)?$',
        props_blk0.group(1), re.M) if props_blk0 else []
    for prop, val in entries:
        if val == "false":
            continue
        if prop in ("clocks", "resets", "nvmem-cells",
                    "power-domains") or prop.startswith("cooling"):
            errors.append(f"BINDING_PROP_NAO_PROVADA:{prop}")
    # Calibracao nao entra pela porta dos fundos: a lista acima
    # e denylist e nao via nvmem-cell-names nem mediatek,*;
    # patternProperties avalia qualquer mediatek,*; allOf/$ref
    # compoe schema que avalia nvmem-cells/clocks (o binding
    # avisa: unevaluatedProperties ve o allOf adjacente e
    # aceita); additionalProperties ao lado muda a semantica.
    # Chaves YAML ancoradas no inicio da linha: a prosa da
    # description cita esses nomes e nao pode reprovar.
    for key in ("allOf", "anyOf", "oneOf", "patternProperties",
                "additionalProperties"):
        if re.search(rf"^{key}:", binding, re.M):
            errors.append(f"BINDING_COMPOSICAO_NAO_PROVADA:{key}")
    if re.search(r"^\s*\$ref:", binding, re.M):
        errors.append("BINDING_COMPOSICAO_NAO_PROVADA:$ref")
    if len(re.findall(r"^unevaluatedProperties: false$",
                      binding, re.M)) != 1:
        errors.append("BINDING_UNEVALUATED_NAO_EXATO")
    # Allowlist exata: prop nova (calibracao ou nao) e mudanca
    # de binding revisada com fonte vendor, nunca edicao muda.
    allowed = {"compatible", "reg", "interrupts",
               "#thermal-sensor-cells", "status"}
    props = {n for n, v in entries if v != "false"}
    denied = {n for n, v in entries if v == "false"}
    denied_exact = {"clocks", "clock-names", "resets",
                    "reset-names", "power-domains", "nvmem-cells",
                    "nvmem-cell-names", "cooling-maps",
                    "#cooling-cells"}
    if props != allowed or denied != denied_exact:
        errors.append(
            f"BINDING_PROPERTIES_FORA_ALLOWLIST:{sorted(props)}"
            f" denylist={sorted(denied)}")
    req_blk = re.search(r"^required:\n(.*?)^unevaluatedProperties:",
                        binding, re.M | re.S)
    req = set(re.findall(r'^  - "?([^"\n]+)"?$',
                         req_blk.group(1), re.M)) \
        if req_blk else set()
    if req != allowed:
        errors.append(f"BINDING_REQUIRED_FORA_ALLOWLIST:{sorted(req)}")
    # Build compile-only (E-LVTS): sem objeto em OBJECTS o CI verde
    # nao prova compilacao; sem cp do gate.h o .o nem compila
    # (mt6899-lvts.h o inclui); sem guarda pos-Image, compilar
    # poderia virar linkar/habilitar em silencio.
    minibuild = text["minibuild"]
    if "\tdrivers/thermal/mt6899-lvts.o\n" not in minibuild:
        errors.append("BUILD_OBJETO_LVTS_FORA_DE_OBJECTS")
    if "drivers/thermal/mt6899-lvts-gate.h" not in minibuild:
        errors.append("BUILD_GATE_H_NAO_COPIADO_NO_OVERLAY")
    if 'mt6899_lvts_probe\\$' not in minibuild \
            or 'find "$OUT" -name "mt6899-lvts.ko"' not in minibuild:
        errors.append("BUILD_GUARDA_POS_IMAGE_AUSENTE")
    if dts_raw is not None:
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
    return errors, warnings, zones


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--staging", required=True)
    ap.add_argument("--dts")
    args = ap.parse_args()
    root = Path(args.staging)
    errors = []
    text = {k: read(root / rel, errors) for k, rel in FILES.items()}
    if any(v is None for v in text.values()):
        print(json.dumps({"ok": False, "authorizes_flip": False,
                          "errors": errors}))
        return 2
    dts_raw = None
    if args.dts:
        dts_raw = read(Path(args.dts), errors)
        if dts_raw is None:
            print(json.dumps({"ok": False, "authorizes_flip": False,
                              "errors": errors}))
            return 2
    errors, warnings, zones = check_texts(text, dts_raw)
    ok = not errors
    print(json.dumps({"ok": ok, "authorizes_flip": False,
                      "zones": zones, "errors": errors,
                      "warnings": warnings}, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
