#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Checker proprio da celula charger:doc do rodin 7.3 (fail-closed).

Nao substitui scripts/check-rodin-doc-cells.py (compartilhado): valida
que docs/subsystems/charger.md descreve a arvore real -- MFDs
mt6363/mt6375, charger mt6363-charger-rodin.c, binding/DT disabled,
defconfig/frags, objetos do mini-build e gate sem playback/flash.
Referencia quebrada, flip de status/defconfig, escrita de hardware
nos esqueletos ou doc template = FAIL rc=1. NAO-FLASHABLE, HW=0.
Status e ancorado no proprio no (propriedade direta, fora de
filhos/comentarios): no sem status reprova mesmo com vizinho
disabled. Binding exige required exato [compatible, status]:
sem isso, no sem status passaria no dtbs_check apesar do const.
"""
import pathlib, re, sys

DOC = "docs/subsystems/charger.md"
REQUIRED_FILES = (
    DOC,
    "drivers/mfd/mt6363-rodin.c", "drivers/mfd/mt6375-rodin.c",
    "drivers/power/supply/mt6363-charger-rodin.c",
    "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-rodin-charger-onda5.dtsi",
    "Documentation/devicetree/bindings/power/supply/mediatek,mt6363-charger.yaml",
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/rodin-73-charger-battery.config",
    "arch/arm64/configs/rodin-73-charger-onda5.config",
    "scripts/ci/mini-build.sh", "scripts/ci/dt-binding-expected.txt",
    "scripts/ci/dt-binding-exceptions.txt",
    "scripts/check-rodin-mt6363-consumers.py",
    "tests/test_mt6363_charger_rodin.py",
    "tests/test_mt6375_rodin_charger.py",
)
# Toda referencia canonica tem de aparecer verbatim no doc.
DOC_REFS = REQUIRED_FILES[1:] + (
    "mediatek,mt6363", "mediatek,mt6375", "mediatek,mt6375-chg",
    "mediatek,mt6375-gauge", "mediatek,mt6363-charger",
    "ti,bq28z610", "ti,bq25985", "sc,sc858x-standalone",
    "rodin,charger-onda5-disabled",
    "CONFIG_MFD_MT6375_RODIN=m",
    "# CONFIG_MFD_MT6363_RODIN is not set",
    "# CONFIG_CHARGER_MT6363_RODIN is not set",
    "# CONFIG_BATTERY_MT6899_CHARGER is not set",
    "# CONFIG_CHARGER_MANAGER is not set",
    "drivers/mfd/mt6363-rodin.o", "drivers/mfd/mt6375-rodin.o",
    "drivers/power/supply/mt6363-charger-rodin.o",
    "scripts/ci/check-rodin-charger-doc.py",
    "tests/test_rodin_charger_doc_cells.py",
    "NAO-FLASHABLE", "HW=0",
    # formato exato do checker compartilhado check-rodin-doc-cells.py:
    # sem estas 3 linhas ele reprova charger (ci-guardas/doc-cells)
    "compatible: `mediatek,mt6375-chg`",
    "defconfig: `CONFIG_MFD_MT6375_RODIN=m`",
    "teste: `tests/test_mt6375_rodin_charger.py`",
)
DEFCONFIG_LINES = (
    "CONFIG_MFD_MT6375_RODIN=m",
    "# CONFIG_MFD_MT6363_RODIN is not set",
    "# CONFIG_CHARGER_MT6363_RODIN is not set",
    "# CONFIG_BATTERY_MT6899_CHARGER is not set",
    "# CONFIG_CHARGER_MANAGER is not set",
)
# compatible -> arquivo DTS onde o no tem de estar disabled
DT_DISABLED = {
    "mediatek,mt6375": "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
    "mediatek,mt6375-chg": "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
    "mediatek,mt6375-gauge": "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
    "ti,bq28z610": "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
    "ti,bq25985": "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
    "sc,sc858x-standalone": "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
    "mediatek,mt6363": "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi",
    "rodin,charger-onda5-disabled": "arch/arm64/boot/dts/mediatek/mt6899-rodin-charger-onda5.dtsi",
}
DRIVERS = {
    "drivers/mfd/mt6363-rodin.c": ("mediatek,mt6363", "-ENODEV"),
    "drivers/mfd/mt6375-rodin.c": ("mediatek,mt6375", "mediatek,mt6375-chg",
                                    "mediatek,mt6375-gauge", "-ENODEV"),
    "drivers/power/supply/mt6363-charger-rodin.c":
        ("mediatek,mt6363-charger", "-ENODEV"),
}
WRITE_APIS = ("regmap_write", "regmap_update_bits", "i2c_smbus_write",
              "i2c_master_send", "spmi_ext_register_writel",
              "power_supply_register", "set_property")
# Limites de carga/bateria inventados sem prova HW (charger HW
# quebrado, HW=0): mesmo em no disabled, prop de limite/policy
# e meio caminho p/ atuacao quando o flip vier. MT6368 e codec/
# rails, nao charger: compatible mt6368-charger e invencao.
FORBIDDEN_CHARGE_PROPS = (
    "monitored-battery", "constant-charge-current-max-microamp",
    "constant-charge-voltage-max-microvolt",
    "input-current-limit-microamp", "precharge-current-microamp",
    "charge-term-current-microamp", "voltage-min-design-microvolt",
    "voltage-max-design-microvolt",
    "charge-full-design-microamp-hours",
    "energy-full-design-microwatt-hours",
    "trickle-charge-current-microamp",
    "charge-restart-voltage-microvolt",
    "system-minimum-voltage-microvolt", "mediatek,mt6368-charger",
)
FORBIDDEN_DOC = ("TODO", "TBD", "placeholder", "lorem",
                 "HW provado", "flash autorizado", "carga validada")

def required_items(text):
    """Itens do bloco required: de topo de um binding YAML."""
    items, inside = [], False
    for ln in text.splitlines():
        if re.match(r"required:\s*$", ln):
            inside = True; continue
        if inside:
            m = re.match(r"\s+-\s+(\S+)\s*$", ln)
            if m: items.append(m.group(1)); continue
            if ln.strip(): break
    return items

def node_own_status(text, compat):
    """Status direto do no com esse compatible, ou None.

    Remove comentarios, casa chaves p/ achar o corpo do no e
    ignora propriedades de nos filhos: o status de um vizinho/
    filho nao cobre no sem status (fail-closed). Exige tambem
    exatamente 1 no com o compatible.
    """
    code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    code = re.sub(r"//[^\n]*", "", code)
    hits = list(re.finditer(r'compatible\s*=\s*"' +
                            re.escape(compat) + r'"\s*;', code))
    if len(hits) != 1:
        return f"<{len(hits)} nos>"
    pos = hits[0].start()
    stack, spans = [], []
    for m in re.finditer(r"[{}]", code):
        if m.group() == "{":
            stack.append(m.start())
        elif stack:
            spans.append((stack.pop(), m.start()))
    own = min((s for s in spans if s[0] < pos < s[1]),
              key=lambda s: s[1] - s[0], default=None)
    if own is None:
        return None
    body = code[own[0] + 1:own[1]]
    # apaga corpos de nos filhos (chaves aninhadas) do texto
    out, depth = [], 0
    for ch in body:
        if ch == "{": depth += 1; continue
        if ch == "}": depth -= 1; continue
        if depth == 0: out.append(ch)
    m = re.search(r'status\s*=\s*"(\w+)"\s*;', "".join(out))
    return m.group(1) if m else None

def main(root):
    root = pathlib.Path(root); errs = []
    def read(rel):
        p = root / rel
        if not p.is_file() or p.stat().st_size == 0:
            errs.append(f"ausente/vazio: {rel}"); return ""
        return p.read_text(errors="ignore")
    texts = {rel: read(rel) for rel in REQUIRED_FILES}
    doc = texts[DOC]
    if len(doc.splitlines()) < 60:
        errs.append(f"doc template/curto: {len(doc.splitlines())} linhas (<60)")
    for ref in DOC_REFS:
        if ref not in doc:
            errs.append(f"doc sem referencia canonica: {ref}")
    for bad in FORBIDDEN_DOC:
        if re.search(r"\b" + re.escape(bad) + r"\b", doc, re.I):
            errs.append(f"doc com termo proibido: {bad}")
    for gate in ("sem playback", "sem flash", "sem escrita em UFS",
                 "authorizes-flash", "authorizes-load"):
        if gate not in doc:
            errs.append(f"doc sem gate: {gate}")
    for line in DEFCONFIG_LINES:
        if line not in texts["arch/arm64/configs/rodin_defconfig"].splitlines():
            errs.append(f"defconfig sem linha exata: {line}")
    if "CONFIG_MFD_MT6375_RODIN=m" not in texts[
            "arch/arm64/configs/rodin-73-charger-battery.config"]:
        errs.append("frag charger-battery sem MT6375=m")
    # fragmentos nao ligam charger/PD/TCPC (claim do doc): onda5 pina
    # os not-set e nenhum frag habilita simbolo de atuacao
    onda_cfg = texts["arch/arm64/configs/rodin-73-charger-onda5.config"]
    for line in ("# CONFIG_CHARGER_MANAGER is not set",
                 "# CONFIG_BATTERY_MT6899_CHARGER is not set"):
        if line not in onda_cfg.splitlines():
            errs.append(f"frag onda5 sem linha exata: {line}")
    for rel in ("arch/arm64/configs/rodin-73-charger-battery.config",
                "arch/arm64/configs/rodin-73-charger-onda5.config"):
        for m in re.finditer(
                r"^(CONFIG_(?:CHARGER[A-Z0-9_]*|BATTERY_MT6899[A-Z0-9_]*|"
                r"MFD_MT6363[A-Z0-9_]*|TYPEC_TCPCI[A-Z0-9_]*))=[ym]$",
                texts[rel], re.M):
            errs.append(f"{rel} liga atuacao: {m.group(1)}")
    onda = texts["arch/arm64/boot/dts/mediatek/mt6899-rodin-charger-onda5.dtsi"]
    for prop in re.findall(r"(rodin,[a-z-]+)\s*=\s*<([^>]*)>", onda):
        if prop[1].strip() != "0":
            errs.append(f"onda5 {prop[0]} != <0>: <{prop[1]}>")
    if len(re.findall(r"rodin,[a-z-]+\s*=\s*<0>", onda)) < 10:
        errs.append("onda5 com menos de 10 props <0> (gate enfraquecido)")
    for compat, rel in DT_DISABLED.items():
        st = node_own_status(texts[rel], compat)
        if st != "disabled":
            errs.append(f"DT {compat} status proprio={st!r} "
                        f"(esperado 'disabled') em {rel}")
    if 'status = "okay"' in texts[
            "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi"]:
        errs.append("charger-battery.dtsi com status okay")
    # nos 3 DTS do gate, nao so charger-battery: limite no
    # onda5/mt6363 tambem e policy sem prova. Lookbehind exclui
    # rodin,input-current-limit-microamp=<0> do onda5 (prefixado,
    # inerte); prop padrao sem prefixo reprova em qualquer um.
    for rel in sorted(set(DT_DISABLED.values())):
        cb = re.sub(r"/\*.*?\*/", "", texts[rel], flags=re.S)
        cb = re.sub(r"//[^\n]*", "", cb)
        for prop in FORBIDDEN_CHARGE_PROPS:
            if re.search(r"(?<![\w,-])" + re.escape(prop) +
                         r"(?![\w-])", cb):
                errs.append(f"{rel} com limite/policy "
                            f"sem prova HW: {prop}")
    bind = texts["Documentation/devicetree/bindings/power/supply/"
                 "mediatek,mt6363-charger.yaml"]
    for needle in ("const: mediatek,mt6363-charger", "const: disabled",
                   "unevaluatedProperties: false"):
        if needle not in bind:
            errs.append(f"binding mt6363-charger sem: {needle}")
    if required_items(bind) != ["compatible", "status"]:
        errs.append("binding mt6363-charger required != "
                    f"[compatible, status]: {required_items(bind)}")
    if "power/supply/mediatek,mt6363-charger.yaml" not in texts[
            "scripts/ci/dt-binding-expected.txt"]:
        errs.append("binding fora de dt-binding-expected.txt")
    if "mt6363-charger" in texts["scripts/ci/dt-binding-exceptions.txt"]:
        errs.append("binding mt6363-charger em exceptions (excecao proibida)")
    for rel, needles in DRIVERS.items():
        for needle in needles:
            if needle not in texts[rel]:
                errs.append(f"{rel} sem: {needle}")
        for api in WRITE_APIS:
            # comentario que declara ausencia nao conta; chamada conta
            # (sem lookbehind: devm_power_supply_register( tambem conta)
            if re.search(api + r"\s*\(", texts[rel]):
                errs.append(f"{rel} com escrita/atuacao: {api}(")
        # atribuicao .set_property = conta; comentario ".set_property
        # ausente" (sem =) nao conta
        if re.search(r"\.set_property\s*=", texts[rel]):
            errs.append(f"{rel} com escrita/atuacao: .set_property =")
    mini = texts["scripts/ci/mini-build.sh"]
    for obj in ("drivers/mfd/mt6363-rodin.o", "drivers/mfd/mt6375-rodin.o",
                "drivers/power/supply/mt6363-charger-rodin.o",
                "mt6363-charger-rodin.ko", "mt6375-rodin.ko"):
        if obj not in mini:
            errs.append(f"mini-build sem objeto: {obj}")
    for rel in ("tests/test_mt6363_charger_rodin.py",
                "tests/test_mt6375_rodin_charger.py"):
        if "assert" not in texts[rel] and "def test" not in texts[rel]:
            errs.append(f"teste sem assert/def test: {rel}")
    if errs:
        print("FAIL check-rodin-charger-doc:")
        for e in errs: print(" -", e)
        return 1
    print(f"PASS check-rodin-charger-doc: {len(DOC_REFS)} refs, "
          f"{len(DT_DISABLED)} nos DT disabled, HW=0 NAO-FLASHABLE")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "."))
