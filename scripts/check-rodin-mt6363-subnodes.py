#!/usr/bin/env python3
# Fail closed: censo de subnos diretos do MT6363 (main-pmic@4).
# Adjacente aos gates existentes (disabled/regulator-binding pinam
# rails, status e shape do adc): aqui o contrato e DTS == binding
# == driver sobre QUAIS filhos existem. Na main sao exatamente 2:
# regulators@30 (reg <0x30>) e adc (auxadc, sem reg/interrupts,
# #io-channel-cells=<1>, nenhum canal io-channels declarado).
# Nao existe subno typec/led/charger do mt6363: inventar um (mesmo
# sem status, que passava nos gates de status) ou dar reg/IRQ ao
# adc sobrepondo regulators@30/pai tem de falhar aqui.
# NAO-FLASHABLE, HW=0: nada aqui energiza rail nem flipa status.
#
# Usage: check-rodin-mt6363-subnodes.py [fragment.dtsi]
#        [binding.yaml] [driver.c] [driver.h] | --self-test
# Defaults: caminhos in-tree relativos a este script (scripts/).
import pathlib
import re
import sys

EXPECTED = {"regulators@30": "mediatek,mt6363-regulator",
            "adc": "mediatek,mt6363-auxadc"}


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def block(text, start):
    """Return (body, end) for the {...} whose '{' is at/after start."""
    i = text.index("{", start)
    depth = 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j], j
    raise ValueError("unbalanced braces")


def direct_children(body):
    """[(label, name, child_body)] at depth 1; props are skipped."""
    out, i, depth = [], 0, 0
    head = re.compile(r"(?:(\w+):\s*)?([\w@,.\-]+)\s*\{")
    while i < len(body):
        c = body[i]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif depth == 0:
            m = head.match(body, i)
            if m and (i == 0 or body[i - 1] in " \t\n;}"):
                child, end = block(body, i)
                out.append((m.group(1), m.group(2), child))
                i = end
        i += 1
    return out


def prop(body, name):
    m = re.search(r"(?<![\w-])" + re.escape(name) + r"\s*=\s*([^;]+);",
                  body)
    return m.group(1).strip() if m else None


def cells(value):
    if value is None:
        return None
    m = re.fullmatch(r"<([\w\s]+)>", value)
    return [int(x, 0) for x in m.group(1).split()] if m else "bad"


def check(dtsi, binding, driver_c, driver_h):
    fails = []
    code = strip_comments(dtsi)
    m = re.search(r"mt6363:\s*main-pmic@4\s*\{", code)
    if not m:
        return ["main-pmic@4 (label mt6363) nao encontrado"]
    try:
        pmic, _ = block(code, m.start())
    except ValueError:
        return ["main-pmic@4: chaves desbalanceadas"]
    if cells(prop(pmic, "interrupts")) != [4, 0, 4]:
        fails.append("pai: interrupts != <4 0 4> (unica IRQ do PMIC)")

    kids = direct_children(pmic)
    names = [n for _, n, _ in kids]
    if sorted(names) != sorted(EXPECTED) or len(names) != len(set(names)):
        fails.append(f"filhos diretos {names} != {sorted(EXPECTED)} "
                     "(sem typec/led/charger inventado, sem duplicata)")
    labels = [lbl for lbl, _, _ in kids if lbl]
    if len(labels) != len(set(labels)):
        fails.append(f"labels de filhos duplicados: {labels}")

    regs = []
    for label, name, body in kids:
        compat = prop(body, "compatible")
        want = EXPECTED.get(name)
        if want and compat != f'"{want}"':
            fails.append(f"{name}: compatible {compat} != {want}")
        if prop(body, "status") != '"disabled"':
            fails.append(f"{name}: status != disabled")
        if prop(body, "interrupts") is not None or \
                "interrupt-parent" in body:
            fails.append(f"{name}: interrupts proprio sobrepoe a "
                         "IRQ unica do pai <4 0 4>")
        reg = cells(prop(body, "reg"))
        if reg is not None:
            if reg == "bad" or len(reg) != 1:
                fails.append(f"{name}: reg nao e 1 celula: {reg}")
            else:
                regs.append((name, reg[0]))
                unit = name.rsplit("@", 1)[-1]
                if "@" not in name or int(unit, 16) != reg[0]:
                    fails.append(f"{name}: unit-address != reg {reg}")
    if len([r for _, r in regs]) != len(set(r for _, r in regs)):
        fails.append(f"reg de filhos sobreposto/duplicado: {regs}")
    if regs != [("regulators@30", 0x30)]:
        fails.append(f"reg de filhos {regs} != [(regulators@30, 0x30)]")

    adc = next((b for _, n, b in kids if n == "adc"), None)
    if adc is not None:
        props = sorted(re.findall(r"([#a-z][\w-]*)\s*=", adc))
        if props != ["#io-channel-cells", "compatible", "status"]:
            fails.append(f"adc: props {props} (sem reg/canal/IRQ; "
                         "canal novo exige lane com tabela de ids)")
        if cells(prop(adc, "#io-channel-cells")) != [1]:
            fails.append("adc: #io-channel-cells != <1>")
        if [lbl for lbl, n, _ in kids if n == "adc"] != ["auxadc_mt6363"]:
            fails.append("adc: label != auxadc_mt6363")
    if re.search(r"io-channels\s*=\s*<&\s*auxadc_mt6363", code):
        fails.append("consumidor io-channels do auxadc sem tabela "
                     "de canais declarada")

    for child, ref in (("regulators@30", "mediatek,mt6363-regulator"),
                       ("adc", "mediatek,mt6359-auxadc")):
        if not re.search(r"(?m)^  \"?" + re.escape(child) + r"\"?:\n"
                         r"(?:.*\n)*?\s*\$ref: /schemas/\S*" +
                         re.escape(ref) + r"\.yaml#", binding):
            fails.append(f"binding: filho {child} sem $ref {ref}")
        if not re.search(r"(?m)^  - " + re.escape(child) + r"$",
                         binding):
            fails.append(f"binding: {child} fora de required")
    if "unevaluatedProperties: false" not in binding:
        fails.append("binding: sem unevaluatedProperties: false")
    if re.search(r"(?m)^  (typec|led|charger)[\w@-]*:", binding):
        fails.append("binding: filho typec/led/charger inventado")

    for compat in EXPECTED.values():
        if f'"{compat}"' not in driver_c:
            fails.append(f"driver nao reconhece filho {compat}")
    for needle in ("child_count != 2U", "regulators_child_count != 1U",
                   "auxadc_child_count != 1U"):
        if needle not in driver_h:
            fails.append(f"driver.h: sem trava {needle}")
    return fails


FIXTURE_DTSI = """
&spmi { mt6363: main-pmic@4 {
    compatible = "mediatek,mt6363"; reg = <0x4 0>;
    interrupts = <4 0 4>; status = "disabled";
    regulators@30 { compatible = "mediatek,mt6363-regulator";
        reg = <0x30>; status = "disabled";
        vs2 { regulator-name = "mt6363_vs2"; }; };
    auxadc_mt6363: adc { compatible = "mediatek,mt6363-auxadc";
        #io-channel-cells = <1>; status = "disabled"; };
}; };
"""
FIXTURE_BINDING = """properties:
  regulators@30:
    type: object
    $ref: /schemas/regulator/mediatek,mt6363-regulator.yaml#
  adc:
    type: object
    $ref: /schemas/iio/adc/mediatek,mt6359-auxadc.yaml#
required:
  - regulators@30
  - adc
unevaluatedProperties: false
"""
FIXTURE_C = ('"mediatek,mt6363-regulator" "mediatek,mt6363-auxadc"')
FIXTURE_H = ("child_count != 2U regulators_child_count != 1U "
             "auxadc_child_count != 1U")


def self_test():
    base = (FIXTURE_DTSI, FIXTURE_BINDING, FIXTURE_C, FIXTURE_H)
    mutants = {
        "led-sem-status": FIXTURE_DTSI.replace(
            "auxadc_mt6363: adc",
            'led@40 { compatible = "mediatek,mt6363-led"; };\n'
            "auxadc_mt6363: adc"),
        "adc-reg-sobreposto": FIXTURE_DTSI.replace(
            "#io-channel-cells", "reg = <0x30>;\n#io-channel-cells"),
        "adc-irq": FIXTURE_DTSI.replace(
            "#io-channel-cells", "interrupts = <4 1 4>;\n"
            "#io-channel-cells"),
        "adc-duplicado": FIXTURE_DTSI.replace(
            "};\n}; };", '}; adc2: adc { compatible = '
            '"mediatek,mt6363-auxadc"; #io-channel-cells = <1>; '
            'status = "disabled"; }; }; };'),
        "canal-sem-tabela": FIXTURE_DTSI + "\nx { io-channels = "
            "<&auxadc_mt6363 3>; };",
    }
    if check(*base):
        print(f"FAIL self-test fixture: {check(*base)}")
        return 1
    for name, dtsi in mutants.items():
        if not check(dtsi, *base[1:]):
            print(f"FAIL self-test mutante passou: {name}")
            return 1
    print(f"self-test OK: fixture PASS, {len(mutants)} mutantes FAIL")
    return 0


def main():
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    root = pathlib.Path(__file__).resolve().parent.parent
    defaults = [root / "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi",
                root / "Documentation/devicetree/bindings/mfd"
                / "mediatek,mt6363.yaml",
                root / "drivers/mfd/mt6363-rodin.c",
                root / "drivers/mfd/mt6363-rodin.h"]
    paths = [pathlib.Path(a) for a in sys.argv[1:]] or defaults
    if len(paths) != 4 or not all(p.is_file() for p in paths):
        print(f"FAIL: entradas ausentes: {paths}")
        return 1
    fails = check(*[p.read_text() for p in paths])
    for f in fails:
        print(f"FAIL: {f}")
    if fails:
        return 1
    print("verify OK: mt6363 subnos = regulators@30<0x30> + "
          "adc(auxadc sem reg/IRQ/canal), sem typec/led/charger, "
          "DTS==binding==driver, tudo disabled (HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
