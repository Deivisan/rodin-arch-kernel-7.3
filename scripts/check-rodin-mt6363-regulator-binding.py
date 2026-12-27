#!/usr/bin/env python3
# Fail closed: contrato binding<->DTS do MT6363 (main PMIC SPMI USID 4).
# O binding mfd/mediatek,mt6363.yaml tem de pinar compatible/status,
# NAO declarar interrupt-parent (meta-schema interrupts.yaml proibe:
# dtbs_check reprova "False schema does not allow True"; a prop do
# DTS e comum e nao precisa declaracao), exigir o filho
# regulators@30 exacto (nao regulators@<hex qualquer>) e pinar
# reg=<0x4 0>/interrupts=<4 0 4> por const (senao USID 5 do mt6368
# valida sob compatible mt6363). O DTS tem de casar: main e
# regulators@30 disabled, 36 rails com regulator-name==label,
# regulator-compatible unico, min<=max (isink_load sem min/max
# vendor), zero regulator-always-on/boot-on. NAO-FLASHABLE, HW=0:
# nada aqui energiza rail nem autoriza flip de status.
#
# Usage: check-rodin-mt6363-regulator-binding.py [binding.yaml]
#        [fragment.dtsi] [tree-root]
# Defaults: caminhos in-tree relativos a este script (scripts/).
# tree-root (opcional) so avisa (WARN, nao FAIL) se o alvo do $ref
# regulator ainda nao existe na arvore esparsa: e binding upstream
# mergeado que entra no rebase; inventar copia local divergiria.
import pathlib
import re
import sys

import yaml

REF = "/schemas/regulator/mediatek,mt6363-regulator.yaml#"


def const_items(prop):
    items = (prop or {}).get("items") or []
    # HEAD aninha: items: [{items: [{const: 4}, {const: 0}]}]
    if len(items) == 1 and isinstance(items[0], dict) \
            and isinstance(items[0].get("items"), list):
        items = items[0]["items"]
    return [i.get("const") if isinstance(i, dict) else None
            for i in items]


def check_binding(path, fails, warns, tree):
    if not path.is_file():
        fails.append(f"binding missing: {path}")
        return
    doc = yaml.safe_load(path.read_text())
    props = doc.get("properties") or {}
    if (props.get("compatible") or {}).get("const") != "mediatek,mt6363":
        fails.append("binding compatible const != mediatek,mt6363")
    if (props.get("status") or {}).get("const") != "disabled":
        fails.append("binding status const != disabled (flip sem prova)")
    if doc.get("additionalProperties") is not False and \
            doc.get("unevaluatedProperties") is not False:
        fails.append("binding sem additional/unevaluatedProperties:false")
    if "interrupt-parent" in props:
        fails.append("binding declara interrupt-parent (meta-schema "
                     "interrupts proibe; dtbs_check reprova)")
    if const_items(props.get("reg")) != [4, 0]:
        fails.append("binding reg sem items const [4, 0] "
                     "(USID alheio valida sob mt6363)")
    if const_items(props.get("interrupts")) != [4, 0, 4]:
        fails.append("binding interrupts sem items const [4, 0, 4]")
    required = doc.get("required") or []
    child = props.get("regulators@30")
    if child is None:
        fails.append("binding sem properties.regulators@30 exacto "
                     "(pattern regulators@<hex> aceita base falsa)")
    elif child.get("$ref") != REF:
        fails.append(f"regulators@30 $ref != {REF}")
    if "regulators@30" not in required:
        fails.append("regulators@30 nao esta em required "
                     "(MFD sem provider regulator valida)")
    for pat in (doc.get("patternProperties") or {}):
        if "regulators" in pat:
            fails.append(f"patternProperties regulators frouxo: {pat}")
    if tree is not None:
        target = (tree / "Documentation/devicetree/bindings"
                  / "regulator/mediatek,mt6363-regulator.yaml")
        if not target.is_file():
            warns.append("$ref regulator ausente na arvore "
                         "(upstream mergeado, entra no rebase; "
                         "rails sem validacao de schema ate la)")


def check_dts(path, fails):
    if not path.is_file():
        fails.append(f"fragment missing: {path}")
        return
    code = re.sub(r"/\*.*?\*/", "", path.read_text(), flags=re.S)
    code = re.sub(r"//[^\n]*", "", code)
    for pat, what in [
            (r'compatible = "mediatek,mt6363";', "compatible main"),
            (r"reg = <0x4 0>;", "reg <0x4 0>"),
            (r"interrupt-parent = <&spmi>;\s*interrupts = <4 0 4>;",
             "interrupt-parent/interrupts <4 0 4>"),
            (r'regulators@30 \{\s*compatible = '
             r'"mediatek,mt6363-regulator";\s*reg = <0x30>;\s*'
             r'status = "disabled";', "regulators@30 disabled")]:
        if not re.search(pat, code):
            fails.append(f"DTS sem {what}")
    statuses = re.findall(r'status = "([^"]+)";', code)
    if statuses != ["disabled", "disabled", "disabled"]:
        fails.append(f"DTS statuses {statuses}, want 3x disabled "
                     "(main + regulators@30 + adc)")
    for bad in ("regulator-always-on", "regulator-boot-on"):
        if bad in code:
            fails.append(f"DTS com {bad} proibido")
    rails, compats = {}, []
    for m in re.finditer(r"(mt6363_\w+): ([\w-]+) \{([^}]*)\};", code):
        lbl, _node, body = m.groups()
        g = lambda p: (re.search(p, body).group(1)
                       if re.search(p, body) else None)
        if lbl in rails:
            fails.append(f"rail duplicado {lbl}")
        rails[lbl] = body
        if g(r'regulator-name = "([^"]+)"') != lbl:
            fails.append(f"{lbl}: regulator-name != label")
        comp = g(r'regulator-compatible = "([^"]+)"')
        if not comp:
            fails.append(f"{lbl}: sem regulator-compatible")
        compats.append(comp)
        lo = g(r"regulator-min-microvolt = <(\d+)>")
        hi = g(r"regulator-max-microvolt = <(\d+)>")
        if lbl == "mt6363_isink_load":
            if lo is not None or hi is not None:
                fails.append("isink_load com min/max inventado "
                             "(vendor nao tem)")
        elif lo is None or hi is None:
            fails.append(f"{lbl}: sem regulator-min/max-microvolt")
        elif int(lo) > int(hi):
            fails.append(f"{lbl}: min {lo} > max {hi}")
    if len(rails) != 36:
        fails.append(f"rails={len(rails)}, want 36")
    if len(set(compats)) != len(compats):
        fails.append("regulator-compatible duplicado entre rails")
    return len(rails)


def main(argv):
    here = pathlib.Path(__file__).resolve()
    root = here.parent.parent if here.parent.name == "scripts" else here.parent
    binding = pathlib.Path(argv[1]) if len(argv) > 1 else (
        root / "Documentation/devicetree/bindings/mfd"
        / "mediatek,mt6363.yaml")
    frag = pathlib.Path(argv[2]) if len(argv) > 2 else (
        root / "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi")
    tree = pathlib.Path(argv[3]) if len(argv) > 3 else None
    fails, warns = [], []
    check_binding(binding, fails, warns, tree)
    n = check_dts(frag, fails)
    for w in warns:
        print(f"WARN: {w}")
    for f in fails:
        print(f"FAIL: {f}")
    if fails:
        return 1
    print(f"PASS: mt6363 binding pinado (compatible/status/reg/"
          f"interrupts/regulators@30) + DTS disabled, rails={n}/36 "
          f"name/min/max ok, zero always-on/boot-on "
          f"(NAO-FLASHABLE HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
