#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gates do charger MT6363/MT6375 + onda5: <0>/disabled, anti-decoy.

HW=0, NAO-FLASHABLE, zero atuacao de carga. Os checkers por substring
aceitam decoy: `status = "disabled"` / `rodin,charge-enable = <0>` /
`.limits_validated = 0` dentro de comentario conta como gate, e um
flip real escrito `status="okay";` (sem espacos) escapa da busca
literal. Este checker parseia de verdade:

- comentarios /* */ e // sao removidos (strings preservadas no DTS,
  esvaziadas no C) antes de qualquer pin: decoy em comentario nao
  conta nem a favor nem contra;
- nos/propriedades sao extraidos por brace-matching, so propriedades
  diretas do no contam (filho nao empresta status ao pai);
- propriedade duplicada no mesmo no, label duplicado, compatible com
  fallback, celula extra (<0 1>), /delete-*/overlay e flip do barramento
  pai (&i2c5/&i2c10/&spmi ganhando propriedade) reprovam;
- onda5: conjunto exato de propriedades, 13 gates rodin,* = <0>
  (celula unica zero), status disabled, sem reg/filhos;
- MT6375 pmic@34 + charger/gauge, fuel-gauge e charge-pumps, e
  MT6363 main-pmic@4 + regulators + auxadc: compatible/reg exatos e
  status disabled; todo status dos 3 fragmentos e "disabled";
- C: limits_validated=0 unico e real (MT6363), probe_gate terminal
  -ENODEV (MT6375, macros ENODEV/EINVAL pinadas sem #undef/redefine:
  redefinir ENODEV=0 antes do gate faria o texto identico retornar
  0/bind), sem set_property/registro/write de carga;
  func_body so aceita definicao real unica ancorada (decoy em
  #if 0/macro antes do corpo real reprova, nao valida o decoy).

Uso: check-rodin-charger-gates-anti-decoy.py [tree-root]
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    pathlib.Path(__file__).resolve().parents[1]

DTSI = {
    "onda5": "arch/arm64/boot/dts/mediatek/mt6899-rodin-charger-onda5.dtsi",
    "charger": "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi",
    "mt6363": "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi",
}
GATES = [
    "rodin,charge-enable", "rodin,input-current-limit-microamp",
    "rodin,charge-current-microamp", "rodin,charge-voltage-microvolt",
    "rodin,precharge-current-microamp", "rodin,termination-current-microamp",
    "rodin,pd-enable", "rodin,pps-enable", "rodin,otg-enable",
    "rodin,jeita-enable", "rodin,authorizes-load",
    "rodin,authorizes-flash", "rodin,prova-hw",
]
# label: (fragmento, nome do no, compatible, reg ou None, props exatas ou None)
NODES = {
    "rodin_charger_onda5": ("onda5", "charger-onda5",
                            "rodin,charger-onda5-disabled", None,
                            {"compatible", "status", *GATES}),
    "mt6375": ("charger", "pmic@34", "mediatek,mt6375", "<0x34>",
               {"compatible", "reg", "status"}),
    "mt6375_chg": ("charger", "charger", "mediatek,mt6375-chg", None,
                   {"compatible", "status"}),
    "mt6375_gauge": ("charger", "gauge", "mediatek,mt6375-gauge", None,
                     {"compatible", "status"}),
    "fuel_gauge": ("charger", "fuel-gauge@55", "ti,bq28z610", "<0x55>",
                   {"compatible", "reg", "status"}),
    "charge_pump_bq25985": ("charger", "charge-pump@6e", "ti,bq25985",
                            "<0x6e>", {"compatible", "reg", "status"}),
    "charge_pump_sc858x": ("charger", "charge-pump@6f",
                           "sc,sc858x-standalone", "<0x6f>",
                           {"compatible", "reg", "status"}),
    "mt6363": ("mt6363", "main-pmic@4", "mediatek,mt6363", "<0x4 0>", None),
    "auxadc_mt6363": ("mt6363", "adc", "mediatek,mt6363-auxadc", None, None),
}
ZERO = re.compile(r"^<\s*(0|0[xX]0+)\s*>$")
ERRS = []


def err(msg):
    ERRS.append(msg)


def desplice(text):
    # Fase 2 do C/cpp (e do dtc): backslash-newline SOME, nao vira
    # espaco -- "ret\<newline>urn" e "return" pro compilador.
    # Trocar por espaco partia o token e escondia gate/atuacao
    # spliced (.limits_vali\<newline>dated = 1 passava como [0]).
    return text.replace("\\\r\n", "").replace("\\\n", "")


def strip_comments(text, keep_strings):
    """Remove comentarios; falha fechado em comentario/string aberto."""
    out, i, n = [], 0, len(text)
    while i < n:
        two = text[i:i + 2]
        if two == "/*":
            j = text.find("*/", i + 2)
            if j < 0:
                err("comentario /* sem fechar")
                return "".join(out)
            out.append(" ")
            i = j + 2
        elif two == "//":
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text[i] in "\"'":
            q, j = text[i], i + 1
            while j < n and text[j] != q:
                j += 2 if text[j] == "\\" else 1
            if j >= n:
                err("string sem fechar")
                return "".join(out)
            out.append(text[i:j + 1] if keep_strings else q + q)
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


class Node:
    def __init__(self, header):
        self.header = " ".join(header.split())
        self.labels = re.findall(r"([A-Za-z_][\w-]*)\s*:", self.header)
        self.name = self.header.split()[-1] if self.header.split() else ""
        self.props = []      # (nome, valor normalizado ou None)
        self.children = []

    def prop(self, name):
        vals = [v for k, v in self.props if k == name]
        return vals[0] if len(vals) == 1 else None


def parse_dts(text, frag):
    """Arvore de nos por brace-matching fora de strings."""
    root, stack, buf, i, n = Node(""), [], [], 0, len(text)
    stack.append(root)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            buf.append(text[i:j + 1])
            i = j + 1
            continue
        if c == "{":
            node = Node("".join(buf))
            buf = []
            stack[-1].children.append(node)
            stack.append(node)
        elif c == "}":
            if "".join(buf).strip():
                err(f"{frag}: lixo antes de }}: {''.join(buf).strip()!r}")
            buf = []
            if len(stack) == 1:
                err(f"{frag}: }} a mais")
            else:
                stack.pop()
        elif c == ";":
            stmt = " ".join("".join(buf).split())
            buf = []
            if stmt and not stmt.startswith("/dts-v1/"):
                if "=" in stmt:
                    name, _, val = stmt.partition("=")
                    stack[-1].props.append((name.strip(), val.strip()))
                else:
                    stack[-1].props.append((stmt, None))
        else:
            buf.append(c)
        i += 1
    if len(stack) != 1:
        err(f"{frag}: {{ sem fechar")
    return root


def walk(node):
    yield node
    for child in node.children:
        yield from walk(child)


def check_dts():
    trees = {}
    for frag, rel in DTSI.items():
        path = ROOT / rel
        if not path.exists():
            err(f"{rel}: ausente")
            continue
        raw = desplice(path.read_text(errors="replace"))
        clean = strip_comments(raw, keep_strings=True)
        for tok in ("/delete-node/", "/delete-property/", "__overlay__",
                    "fragment@", "/plugin/"):
            if tok in clean:
                err(f"{frag}: {tok} proibido (flip por overlay/delete)")
        trees[frag] = parse_dts(clean, frag)

    labels = {}
    for frag, tree in trees.items():
        for node in walk(tree):
            names = [k for k, _ in node.props]
            if len(names) != len(set(names)):
                err(f"{frag}/{node.name}: propriedade duplicada {names}")
            for label in node.labels:
                if label in labels:
                    err(f"label duplicado {label} ({labels[label]} e {frag})")
                labels[label] = (frag, node)
            for name, val in node.props:
                if name == "status" and val != '"disabled"':
                    err(f"{frag}/{node.name}: status={val} != disabled")
                if name.startswith("rodin,"):
                    if frag != "onda5" or not (val and ZERO.match(val)):
                        err(f"{frag}/{node.name}: {name}={val} fora da "
                            "onda5 ou != <0>")
                if name in ("regulator-always-on", "regulator-boot-on"):
                    err(f"{frag}/{node.name}: {name} arma rail sem HW")
            if node.name.startswith("&") and node.props:
                err(f"{frag}/{node.name}: referencia de barramento com "
                    f"propriedade direta {node.props} (flip do pai?)")

    for label, (frag, name, compat, reg, exact) in NODES.items():
        if label not in labels:
            err(f"{frag}: no {label} ausente (decoy em comentario nao conta)")
            continue
        got_frag, node = labels[label]
        if got_frag != frag or node.name != name:
            err(f"{label}: em {got_frag}/{node.name}, esperado {frag}/{name}")
        if node.prop("compatible") != f'"{compat}"':
            err(f"{label}: compatible={node.prop('compatible')} "
                f"!= \"{compat}\" (fallback/decoy?)")
        if node.prop("status") != '"disabled"':
            err(f"{label}: status direto != disabled")
        if reg is not None and \
                " ".join((node.prop("reg") or "").split()) != reg:
            err(f"{label}: reg={node.prop('reg')} != {reg}")
        if exact is not None and {k for k, _ in node.props} != exact:
            err(f"{label}: props {sorted(k for k, _ in node.props)} "
                f"!= {sorted(exact)}")

    if "rodin_charger_onda5" in labels:
        node = labels["rodin_charger_onda5"][1]
        if node.children:
            err("onda5: filho inesperado")
        for gate in GATES:
            if not (node.prop(gate) and ZERO.match(node.prop(gate))):
                err(f"onda5: {gate}={node.prop(gate)} != <0> celula unica")
    if "mt6375" in labels:
        kids = [c.labels[0] if c.labels else c.name
                for c in labels["mt6375"][1].children]
        if sorted(kids) != ["mt6375_chg", "mt6375_gauge"]:
            err(f"mt6375: filhos {kids} != charger+gauge exatos")
    if "mt6363" in labels:
        node = labels["mt6363"][1]
        regs = [c for c in node.children if c.name == "regulators@30"]
        if len(regs) != 1 or regs[0].prop("compatible") != \
                '"mediatek,mt6363-regulator"' or \
                regs[0].prop("status") != '"disabled"':
            err("mt6363: regulators@30 ausente/nao-disabled")
        for name, _ in node.props:
            if name.endswith("-supply"):
                err(f"mt6363: {name} direto sem provider provado")
    # Nenhum no charger MT6363 solto: provider nao existe (HW=0).
    for frag, tree in trees.items():
        for node in walk(tree):
            if node.prop("compatible") == '"mediatek,mt6363-charger"':
                err(f"{frag}/{node.name}: no mt6363-charger sem provider")


def func_body(code, name):
    # So definicao real conta: inicio de linha + tipo/qualificador
    # antes do nome (decoy em macro/chamada nao casa) e definicao
    # UNICA -- decoy em #if 0 + corpo real sao 2 definicoes e
    # reprovam (None), em vez de validar a 1a e ignorar a real.
    pat = re.compile(
        rf"(?m)^[ \t]*(?:(?:static|inline|const|unsigned|signed|long|"
        rf"short|int|void|bool|char|struct[ \t]+\w+|enum[ \t]+\w+)"
        rf"(?:[ \t]+|\n[ \t]*))+{name}[ \t]*\([^;{{}}]*\)[ \t\n]*\{{")
    hits = list(pat.finditer(code))
    if len(hits) != 1:
        return None
    m = hits[0]
    depth, i = 1, m.end()
    while i < len(code) and depth:
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        i += 1
    return code[m.end():i - 1] if depth == 0 else None


def check_c():
    def load(rel):
        path = ROOT / rel
        if not path.exists():
            err(f"{rel}: ausente")
            return ""
        return strip_comments(desplice(path.read_text(errors="replace")),
                              keep_strings=False)

    chg = load("drivers/power/supply/mt6363-charger-rodin.c")
    vals = re.findall(r"\.limits_validated\s*=\s*([^,;]+)", chg)
    if [v.strip() for v in vals] != ["0"]:
        err(f"mt6363-charger: limits_validated={vals} != [0] real unico")
    for tok in (".set_property", "power_supply_register", "regmap_write",
                "i2c_master_send", "i2c_smbus_write"):
        if tok in chg:
            err(f"mt6363-charger: {tok} = atuacao sem limites provados")
    body = func_body(chg, "mt6363_charger_probe") or ""
    if "return -EOPNOTSUPP;" not in body or re.search(r"return\s+0\s*;", body):
        err("mt6363-charger: probe sem -EOPNOTSUPP terminal ou com return 0")

    hdr = load("drivers/mfd/mt6375-rodin.h")
    # O texto do gate nao prova o valor: #undef + #define
    # MT6375_RODIN_ENODEV 0 antes dele mantem
    # `return -MT6375_RODIN_ENODEV;` e retorna 0 (bind). Pinar as
    # duas definicoes exatas, sem undef/redefine em nenhum ponto.
    macros = [(kind, name, val.strip()) for kind, name, val in
              re.findall(r"(?m)^[ \t]*#[ \t]*(define|undef)[ \t]+"
                         r"MT6375_RODIN_(ENODEV|EINVAL)\b[ \t]*([^\n]*)",
                         hdr)]
    if macros != [("define", "EINVAL", "22"), ("define", "ENODEV", "19")]:
        err(f"mt6375: macros ENODEV/EINVAL={macros} != pinadas 19/22 "
            "sem undef/redefine")
    gate = " ".join((func_body(hdr, "mt6375_rodin_probe_gate") or "").split())
    if gate != "return -MT6375_RODIN_ENODEV;":
        err(f"mt6375: probe_gate={gate!r} != -ENODEV terminal unico")
    val = " ".join((func_body(hdr, "mt6375_rodin_validate") or "").split())
    if "if (!c->has_charger_child || !c->has_gauge_child) " \
            "return -MT6375_RODIN_ENODEV;" not in val or \
            val.count("return -MT6375_RODIN_EINVAL;") < 2:
        err("mt6375: validate sem -ENODEV/-EINVAL do contrato")
    drv = load("drivers/mfd/mt6375-rodin.c")
    for fn in ("mt6375_probe", "mt6375_child_probe"):
        body = func_body(drv, fn) or ""
        if not body or re.search(r"return\s+0\s*;", body):
            err(f"mt6375: {fn} ausente ou com return 0")
    for tok in ("power_supply_register", "regmap_write",
                "i2c_master_send", "i2c_smbus_write"):
        if tok in drv:
            err(f"mt6375: {tok} = atuacao sem provider provado")


def main():
    check_dts()
    check_c()
    for e in ERRS:
        print("FAIL", e)
    print("OK charger gates <0>/disabled anti-decoy (HW=0)"
          if not ERRS else f"{len(ERRS)} falhas")
    return 1 if ERRS else 0


if __name__ == "__main__":
    raise SystemExit(main())
