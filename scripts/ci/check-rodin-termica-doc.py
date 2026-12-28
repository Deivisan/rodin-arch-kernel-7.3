#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Checker fail-closed da celula termica-lvts:doc (rodin 7.3).

O doc-cells compartilhado valida so 3 referencias por subsistema;
um template de 13 linhas passava. Este checker especifico exige
que docs/subsystems/termica-lvts.md seja documento completo e que
cada afirmacao dele (caminho, numero, estado) exista na arvore
real: driver mt6899-lvts.c/.h, binding yaml, mt6899.dtsi,
rodin_defconfig + fragmento LVTS, mini-build compile-only, serie
de patches e wiring de CI. Doc afirmando o que a arvore nao tem,
ou arvore mudando sem o doc acompanhar, reprova (rc=1).

Somente leitura. NAO-FLASHABLE, HW=0: PASS aqui nao autoriza
flip de simbolo/status nem flash/reboot/UFS.
Uso: check-rodin-termica-doc.py [--root DIR]
"""

import argparse
import pathlib
import re
import sys

FILES = {
    "doc": "docs/subsystems/termica-lvts.md",
    "c": "drivers/thermal/mt6899-lvts.c",
    "h": "drivers/thermal/mt6899-lvts.h",
    "kconfig": "drivers/thermal/Kconfig.mt6899-lvts",
    "makefile": "drivers/thermal/Makefile.mt6899-lvts",
    "binding": "Documentation/devicetree/bindings/thermal"
               "/mediatek,mt6899-lvts.yaml",
    "dtsi": "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
    "defconfig": "arch/arm64/configs/rodin_defconfig",
    "fragment": "arch/arm64/configs/rodin-73-lvts.config",
    "minibuild": "scripts/ci/mini-build.sh",
    "series": "patches/rodin/series",
    "guardas": ".github/workflows/ci-guardas.yml",
    "lane_tests": "scripts/ci/run-lane-tests.sh",
}

DOC_SECTIONS = ("## Estado", "## Device tree", "## Driver",
                "## Binding", "## Defconfig",
                "## Build compile-only", "## Checker e testes",
                "## O que falta para hardware", "## Travas")
DOC_PATHS = (
    "drivers/thermal/mt6899-lvts.c",
    "drivers/thermal/mt6899-lvts.h",
    "drivers/thermal/Kconfig.mt6899-lvts",
    "drivers/thermal/Makefile.mt6899-lvts",
    "Documentation/devicetree/bindings/thermal"
    "/mediatek,mt6899-lvts.yaml",
    "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/rodin-73-lvts.config",
    "scripts/ci/mini-build.sh",
    "scripts/check-lvts-mt6899.py",
    "scripts/ci/check-rodin-termica-doc.py",
    "tests/test_lvts_mt6899.py",
    "tests/test_rodin_termica_doc_cells.py",
    "patches/rodin/0063-dt-bindings-thermal-phy-MT6899-LVTS"
    "-ranges-and-UFS-m.patch",
)
OFF_SYMBOLS = ("CONFIG_MTK_MT6899_LVTS_THERMAL",
               "CONFIG_MTK_LVTS_THERMAL",
               "CONFIG_THERMAL_EMULATION",
               "CONFIG_THERMAL_GOV_USER_SPACE")
PLACEHOLDER = re.compile(r"\b(TODO|TBD|FIXME|XXX|placeholder)\b", re.I)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def check_texts(text):
    """text: {chave FILES: conteudo} -> lista de erros (vazia=PASS)."""
    errors = []
    doc = text["doc"]

    # --- doc completo, nao template ---------------------------------
    lines = [ln for ln in doc.splitlines() if ln.strip()]
    if len(lines) < 60:
        errors.append(f"DOC_TEMPLATE:{len(lines)} linhas uteis (<60)")
    for section in DOC_SECTIONS:
        if section not in doc:
            errors.append(f"DOC_SECAO_AUSENTE:{section}")
    for marker in ("NAO-FLASHABLE", "HW=0", "-ENODEV",
                   "29 thermal-zones", "lvts_e_data1",
                   "lvts_e_data9", "119000",
                   'zonas\n  tambem estao com `status = "disabled"`'):
        if marker not in doc:
            errors.append(f"DOC_SEM_MARCADOR:{marker}")
    if PLACEHOLDER.search(doc):
        errors.append("DOC_PLACEHOLDER")
    # referencias canonicas do doc-cells, formato exato
    for ref in ("compatible: `mediatek,mt6899-lvts`",
                "defconfig: `# CONFIG_MTK_MT6899_LVTS_THERMAL"
                " is not set`",
                "teste: `tests/test_lvts_mt6899.py`"):
        if ref not in doc:
            errors.append(f"DOC_REF_CANONICA_AUSENTE:{ref}")
    for path in DOC_PATHS:
        if path not in doc:
            errors.append(f"DOC_NAO_CITA:{path}")

    # --- driver ------------------------------------------------------
    code = strip_comments(text["c"] + "\n" + text["h"])
    if code.count('"mediatek,mt6899-lvts"') < 2:
        errors.append("DRIVER_COMPATIBLE_AUSENTE")
    if "mt6899_lvts_probe_guard" not in code or "-ENODEV" not in code:
        errors.append("DRIVER_GUARD_ENODEV_AUSENTE")
    for gate in ("hw_validated", "calibration_described",
                 "providers_described", "cooling_allowed"):
        if not re.search(rf"\.{gate}\s*=\s*false", code):
            errors.append(f"DRIVER_GATE_NAO_FALSE:{gate}")
        if gate not in doc:
            errors.append(f"DOC_NAO_CITA_GATE:{gate}")
    if not re.search(r"#define\s+MT6899_LVTS_NUM_CHANNELS\s+29U\b",
                     code):
        errors.append("DRIVER_NUM_CHANNELS!=29")
    if not re.search(r"\.num_reg_windows\s*=\s*4\b", code):
        errors.append("DRIVER_NUM_REG_WINDOWS!=4")

    # --- Kconfig / Makefile fragmento --------------------------------
    if "config MTK_MT6899_LVTS_THERMAL" not in text["kconfig"]:
        errors.append("KCONFIG_SIMBOLO_AUSENTE")
    if re.search(r"^\s*default\s+[ym]\b", text["kconfig"], re.M):
        errors.append("KCONFIG_DEFAULT_ON")
    if "obj-$(CONFIG_MTK_MT6899_LVTS_THERMAL)" not in text["makefile"] \
            or "mt6899-lvts.o" not in text["makefile"]:
        errors.append("MAKEFILE_FRAGMENTO_DIVERGENTE")

    # --- binding ------------------------------------------------------
    binding = text["binding"]
    if "const: mediatek,mt6899-lvts" not in binding:
        errors.append("BINDING_COMPATIBLE_DIVERGENTE")
    if not re.search(r"^  status:\n    const: disabled$",
                     binding, re.M) \
            or not re.search(r"^  - status$", binding, re.M):
        errors.append("BINDING_STATUS_NAO_PINADO_DISABLED")
    if len(re.findall(r"^unevaluatedProperties: false$",
                      binding, re.M)) != 1:
        errors.append("BINDING_UNEVALUATED_NAO_EXATO")
    allowed = {"compatible", "reg", "interrupts",
               "#thermal-sensor-cells", "status"}
    # Comentario YAML (  # ...) nao e prop e "prop: false" e
    # denylist meta-schema, nao prop provada (parser antigo
    # lia os dois como properties e reprovava o binding).
    props_blk = re.search(
        r"^properties:\n(.*?)^(?:propertyNames|required):",
                          binding, re.M | re.S)
    entries = re.findall(
        r'^  (?=\S)(?!# )"?([^"\n:]+)"?:[ \t]*(\S.*)?$',
        props_blk.group(1), re.M) if props_blk else []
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
    if binding.count("minItems: 4") != 2 \
            or binding.count("maxItems: 4") != 2:
        errors.append("BINDING_REG_IRQ_NAO_4")

    # --- DT ------------------------------------------------------------
    dts = strip_comments(text["dtsi"])
    if dts.count('"mediatek,mt6899-lvts"') != 1:
        errors.append("DTS_NO_LVTS!=1")
    node = re.search(r"lvts:\s*thermal-sensor@10315000\s*\{(.*?)\};",
                     dts, re.S)
    if not node:
        errors.append("DTS_NO_LVTS_NAO_ENCONTRADO")
    elif 'status = "disabled"' not in node.group(1):
        errors.append("DTS_LVTS_NAO_DISABLED")
    chans = [int(n) for n in
             re.findall(r"thermal-sensors\s*=\s*<&lvts\s+(\d+)>", dts)]
    if sorted(chans) != list(range(29)):
        errors.append(f"DTS_CANAIS!=0..28:{sorted(chans)}")
    if "cooling-maps" in dts or "#cooling-cells" in dts:
        errors.append("DTS_COOLING_INVENTADO")
    # 3a trava: as 29 zonas tambem disabled (doc afirma; flip do
    # sensor nao pode armar zona em silencio) + trip vendor pinado
    zone_status = re.findall(
        r'status = "(disabled|okay)";\s*polling-delay', dts)
    if zone_status != ["disabled"] * 29:
        errors.append(f"DTS_ZONAS_NAO_DISABLED:{zone_status}")
    if dts.count("temperature = <119000>") != 29 \
            or dts.count('type = "critical"') != 1 \
            or dts.count('type = "passive"') != 28:
        errors.append("DTS_TRIP_VENDOR_DIVERGENTE")

    # --- defconfig + fragmento: off verbatim, sem flip ----------------
    for label in ("defconfig", "fragment"):
        cfg_lines = {ln.strip() for ln in text[label].splitlines()}
        for sym in OFF_SYMBOLS:
            if label == "fragment" and sym == "CONFIG_MTK_LVTS_THERMAL":
                continue  # fragmento nao toca o upstream (doc diz isso)
            if f"# {sym} is not set" not in cfg_lines:
                errors.append(f"{label.upper()}_NAO_OFF:{sym}")
            if any(ln.startswith(f"{sym}=") for ln in cfg_lines):
                errors.append(f"{label.upper()}_FLIP:{sym}")
            if f"# {sym} is not set" not in doc:
                errors.append(f"DOC_NAO_CITA_OFF:{sym}")

    # --- build compile-only --------------------------------------------
    minibuild = text["minibuild"]
    if "\tdrivers/thermal/mt6899-lvts.o\n" not in minibuild:
        errors.append("BUILD_OBJETO_LVTS_FORA_DE_OBJECTS")
    for hdr in ("mt6899-lvts-gate.h", "mt6899-lvts-calib.h",
                "mt6899-lvts-convert.h"):
        if f"drivers/thermal/{hdr}" not in minibuild:
            errors.append(f"BUILD_HEADER_NAO_COPIADO:{hdr}")
    # guardas DTB que o doc afirma: compatible presente e zero
    # celula de calibracao/efuse vazando para o DTB decompilado
    if 'compatible = "mediatek,mt6899-lvts"' not in minibuild \
            or "lvts_e_data" not in minibuild \
            or "nvmem-cell" not in minibuild:
        errors.append("BUILD_GUARDA_DTB_LVTS_AUSENTE")
    if 'mt6899_lvts_probe\\$' not in minibuild \
            or 'find "$OUT" -name "mt6899-lvts.ko"' not in minibuild:
        errors.append("BUILD_GUARDA_POS_IMAGE_AUSENTE")

    # --- serie + wiring de CI (checker orfao nao prova celula) ---------
    if "0063-dt-bindings-thermal-phy-MT6899-LVTS" \
            "-ranges-and-UFS-m.patch" not in text["series"]:
        errors.append("SERIE_SEM_PATCH_0063")
    if "python3 scripts/ci/check-rodin-termica-doc.py" \
            not in text["guardas"]:
        errors.append("CI_GUARDAS_NAO_INVOCA_CHECKER")
    if "python3 scripts/check-lvts-mt6899.py" not in text["guardas"]:
        errors.append("CI_GUARDAS_NAO_INVOCA_CHECK_LVTS")
    for test in ("tests/test_rodin_termica_doc_cells.py",
                 "tests/test_lvts_mt6899.py"):
        if test not in text["lane_tests"]:
            errors.append(f"RUN_LANE_TESTS_SEM:{test}")
    return errors


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root",
                    default=str(pathlib.Path(__file__).resolve()
                                .parent.parent.parent),
                    help="raiz da arvore (default: 3 niveis acima)")
    args = ap.parse_args()
    root = pathlib.Path(args.root)
    text, errors = {}, []
    for key, rel in FILES.items():
        try:
            text[key] = (root / rel).read_text(encoding="utf-8")
        except OSError as exc:
            errors.append(f"ILEGIVEL:{rel}:{exc.__class__.__name__}")
    if errors:
        for err in errors:
            print(f"FAIL termica-doc: {err}", file=sys.stderr)
        return 1
    errors = check_texts(text)
    if errors:
        for err in errors:
            print(f"FAIL termica-doc: {err}", file=sys.stderr)
        print(f"termica-lvts:doc FAIL ({len(errors)} erros)",
              file=sys.stderr)
        return 1
    print("PASS termica-lvts:doc (doc completo x driver/binding/DT/"
          "defconfig/build/CI, NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
