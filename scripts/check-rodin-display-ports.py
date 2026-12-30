#!/usr/bin/env python3
"""Lane 50 checker: display pipeline ports vs series 0119-0121.

Fail-closed, source-real: asserts the binding + shape DTS
carry exactly the compatibles/reg/IRQ/clock/power/iommu/
larb values of patches 0119-0121 (nothing invented, no
rdma/color/aal/gamma/merge/dither), every node disabled,
and the ports graph ovl -> dsc -> dsi -> panel reciprocal.
Mutex has no ports; dsc has no power-domains (0120 shape).
check_texts() is pure so negative tests mutate in memory.

Noite-1109-c3 lane06: substring solta nao prova nada. Antes,
`&ovl { status = "ok"; }` (alias DT de enabled) e
`/delete-property/ status` flipavam no com checker verde
(so "okay" era banido e os 5 disabled originais contavam),
trocar os destinos de dois remote-endpoint preservava o
multiset de strings com o grafo nao-reciproco, e needle
EXACT/binding so em comentario contava. Agora o shape e
conferido sem comentarios, toda atribuicao de status tem
que ser "disabled" (exatamente 7: os 5 do pipeline mais os
stubs hfrpsys/dsiphy0 do lote B, cada um provado no proprio
bloco, sem delete-property/delete-node), cada endpoint e
extraido com brace-match e
o remote-endpoint dele tem que ser o par reciproco, e as
needles do binding rodam sem comentarios YAML.

Lote 0392: presenca nao basta contra merge do DT. Reabrir
no por label (`&disp_ovl0_2l { reg = <...dead>; }`), um 2o
root `/ { disp-ovl0-2l@... { reg = ...; }; }`, duplicar
`reg` dentro do no ou somar propriedade inventada passava
verde (EXACT/contagens antigas intactos) e o ultimo valor
vencia no DT compilado. Agora o shape inteiro e allowlist
exata: multiset de nos, de atribuicoes e de booleanas ==
pristine, e a unica diretiva /.../ e /dts-v1/ (sem
/include/, /plugin/, /memreserve/ nem delete-*).

Lote 0417: contagem/presenca nao amarra valor ao dono.
Trocar compatible+reg entre ovl e dsc preservava
allowlist, EXACT, multiset de clock/IRQ e os 7 disabled,
com o checker verde e cada driver casando o MMIO do
outro; trocar os blocos endpoint inteiros entre
port@0/port@1 do dsc idem (reciprocidade por label
intacta, semantica de port invertida). Agora as
propriedades diretas de cada no nomeado (e da raiz) sao
exatas por dono, a sequencia port->endpoint e a do
shape pristine e reg de port == unit-address.
"""
import argparse
import collections
import pathlib
import re
import sys

COMPATS = ["mediatek,mt6899-disp-mutex",
           "mediatek,mt6899-disp-ovl",
           "mediatek,mt6899-disp-dsc"]
ALLOWED_COMPATS = set(COMPATS + ["mediatek,mt6899-dsi",
                                 "xiaomi,rodin-o10-42-02-0a"])
# Exact source strings: (patch index, needle in patch,
# needle in shape). Patch lines carry a leading '+'.
EXACT = [
    (1, "disp1_mutex0: disp1-mutex0@14201000"),
    (1, "reg = <0x0 0x14001000 0x0 0x1000>"),
    (1, "<0x0 0x14201000 0x0 0x1000>"),
    (1, "<0x0 0x14401000 0x0 0x1000>"),
    (1, "interrupts = <0 475 4>, <0 442 4>, <0 678 4>"),
    (1, "clocks = <&dispsys_config_clk 3>"),
    (1, "<&dispsys1_config_clk 3>"),
    (1, "<&ovlsys_config_clk 7>"),
    (1, "power-domains = <&hfrpsys 21>"),
    (1, "disp_ovl0_2l: disp-ovl0-2l@14402000"),
    (1, "reg = <0x0 0x14402000 0x0 0x1000>"),
    (1, "interrupts = <0 679 4>"),
    (1, "clocks = <&ovlsys_config_clk 9>"),
    (1, "power-domains = <&hfrpsys 22>"),
    (1, "iommus = <&disp_iommu 1>, <&disp_iommu 0>"),
    (1, "mediatek,larb = <&smi_larb0 1>, <&smi_larb1 32>"),
    (1, "disp_dsc_wrap0: disp1-dsc-wrap0@14206000"),
    (1, "reg = <0x0 0x14206000 0x0 0x1000>"),
    (1, "interrupts = <0 481 4>"),
    (1, "clocks = <&dispsys1_config_clk 21>"),
    (2, "interrupts = <0 488 4>"),
    (2, "clocks = <&dispsys1_config_clk 29>"),
    (2, "<&dispsys1_config_clk 53>, <&dsiphy0>"),
    (2, 'clock-names = "engine", "digital", "hs"'),
    (2, 'phys = <&dsiphy0>; phy-names = "dphy"'),
    (2, "dvdd-gpios = <&pio 72 0>"),
    (2, "vio18-supply = <&mt6368_vio28>"),
    (2, "vibr30-supply = <&mt6368_vibr>"),
]
# Reciprocal endpoint pairs, chain order ovl->dsc->dsi->panel.
PAIRS = [("ovl_out", "dsc_in"), ("dsc_out", "dsi_in"),
         ("dsi_out", "panel_in")]
BANNED_BLOCKS = ["disp-rdma", "disp-color", "disp-aal",
                 "disp-gamma", "disp-merge", "disp-dither",
                 "mt6899-disp-rdma", "mt6899-disp-color"]
# Allowlist exata do shape pristine (lote 0392): qualquer
# no/atribuicao/booleana a mais ou a menos reprova, entao
# override por reabertura de label, 2o root, propriedade
# duplicada ou inventada nao tem onde se esconder.
SHAPE_NODES = {
    "disp-ovl0-2l@14402000": 1, "disp1-dsc-wrap0@14206000": 1,
    "disp1-mutex0@14201000": 1, "dsi@1420a000": 1,
    "endpoint": 6, "interrupt-controller": 1, "iommu": 1,
    "larb0": 1, "larb1": 1, "panel@0": 1, "phy": 1,
    "pinctrl": 1, "port@0": 4, "port@1": 2, "ports": 4,
    "power-controller": 1, "regulator-vibr": 1,
    "regulator-vio28": 1, "syscon-mmsys0": 1,
    "syscon-mmsys1": 1, "syscon-ovlsys": 1}
SHAPE_PROPS = {
    "#address-cells": 6, "#clock-cells": 4, "#gpio-cells": 1,
    "#interrupt-cells": 1, "#iommu-cells": 1,
    "#mediatek,larb-cells": 2, "#phy-cells": 1,
    "#power-domain-cells": 1, "#size-cells": 6,
    "clock-names": 1, "clocks": 4, "compatible": 5,
    "dvdd-gpios": 1, "enable-gpios": 1, "interrupt-parent": 1,
    "interrupts": 4, "iommus": 1, "mediatek,larb": 1,
    "phy-names": 1, "phys": 1, "power-domains": 2, "reg": 11,
    "regulator-name": 2, "remote-endpoint": 6,
    "reset-gpios": 1, "status": 7, "vibr30-supply": 1,
    "vio18-supply": 1}
SHAPE_BOOLS = {"gpio-controller": 1, "interrupt-controller": 1}


def strip_dts_comments(text):
    """Remove /* */ e // preservando strings (compatibles)."""
    # Splice do cpp (fase 2) some antes de tokenizar:
    # status<BS><NL>= "okay" apos o disabled do ovl
    # ligava o no sem contar na allowlist nem nos 7
    # status. Juntar os splices primeiro expoe a
    # atribuicao e mantem splice em // como comentario.
    text = text.replace("\\\r\n", "").replace("\\\n", "")
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                break
            out.append("\n" * text[i:j].count("\n"))
            i = j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            if j < 0:
                break
            i = j
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def strip_yaml_comments(text):
    """Remove comentarios # de linha inteira/fim de linha."""
    return re.sub(r"(?m)(^|\s)#[^\n]*", r"\1", text)


def endpoint_body(shape, label):
    """Corpo (brace-matched) de `label: endpoint { ... }`.

    Return (count, body): count != 1 ou body None = fail-closed.
    """
    matches = list(re.finditer(rf"\b{label}:\s*endpoint\s*\{{", shape))
    if len(matches) != 1:
        return len(matches), None
    depth, i = 1, matches[0].end()
    while i < len(shape) and depth:
        depth += {"{": 1, "}": -1}.get(shape[i], 0)
        i += 1
    return 1, shape[matches[0].end():i - 1] if not depth else None


# Nos com status proprio no shape (lote B): 5 do pipeline +
# stubs hfrpsys (power-controller) e dsiphy0 (phy), que
# ganharam status="disabled" explicito. Cada um e provado no
# proprio bloco (status direto, nao de filho aninhado):
# trocar/remover o disabled de qualquer um, ou somar um 8o
# status em qualquer lugar, reprova.
STATUS_NODES = [
    ("hfrpsys", r"hfrpsys:\s*power-controller\s*\{"),
    ("dsiphy0", r"dsiphy0:\s*phy\s*\{"),
    ("disp1_mutex0", r"disp1_mutex0:\s*disp1-mutex0@14201000\s*\{"),
    ("disp_ovl0_2l", r"disp_ovl0_2l:\s*disp-ovl0-2l@14402000\s*\{"),
    ("disp_dsc_wrap0",
     r"disp_dsc_wrap0:\s*disp1-dsc-wrap0@14206000\s*\{"),
    ("dsi0", r"dsi0:\s*dsi@1420a000\s*\{"),
    ("panel@0", r"panel@0\s*\{"),
]


def brace_body(shape, header_re):
    """Corpo brace-matched do unico no que casa header_re.

    Return (count, body): count != 1 ou body None = fail-closed.
    """
    matches = list(re.finditer(header_re, shape))
    if len(matches) != 1:
        return len(matches), None
    depth, i = 1, matches[0].end()
    while i < len(shape) and depth:
        depth += {"{": 1, "}": -1}.get(shape[i], 0)
        i += 1
    return 1, shape[matches[0].end():i - 1] if not depth else None


def direct_statuses(body):
    """Valores de status no nivel direto do bloco (filho nao conta).

    panel@0 e filho de dsi0: o status dele nao pode mascarar
    a ausencia/flip do status direto do dsi0, e vice-versa.
    """
    out, depth = [], 0
    for m in re.finditer(r'[{}]|\bstatus\s*=\s*"([^"]*)"\s*;', body):
        tok = m.group(0)
        if tok == "{":
            depth += 1
        elif tok == "}":
            depth -= 1
        elif depth == 0:
            out.append(m.group(1))
    return out


# Propriedades diretas exatas por dono (lote 0417):
# nome -> (header, {prop: valor normalizado ou None p/
# booleana}). Swap de valor entre nos preserva contagem
# e multiset global, entao so o dono prova a fonte.
DIRECT_PROPS = {
    "/": (r"(?m)^/\s*\{", {
        "#address-cells": "<2>", "#size-cells": "<2>",
        "interrupt-parent": "<&gic>"}),
    "gic": (r"gic:\s*interrupt-controller\s*\{", {
        "#interrupt-cells": "<3>",
        "interrupt-controller": None}),
    "dispsys_config_clk": (r"dispsys_config_clk:\s*syscon-mmsys0\s*\{",
                           {"#clock-cells": "<1>"}),
    "dispsys1_config_clk": (
        r"dispsys1_config_clk:\s*syscon-mmsys1\s*\{",
        {"#clock-cells": "<1>"}),
    "ovlsys_config_clk": (r"ovlsys_config_clk:\s*syscon-ovlsys\s*\{",
                          {"#clock-cells": "<1>"}),
    "hfrpsys": (r"hfrpsys:\s*power-controller\s*\{", {
        "#power-domain-cells": "<1>", "status": '"disabled"'}),
    "disp_iommu": (r"disp_iommu:\s*iommu\s*\{",
                   {"#iommu-cells": "<1>"}),
    "smi_larb0": (r"smi_larb0:\s*larb0\s*\{",
                  {"#mediatek,larb-cells": "<1>"}),
    "smi_larb1": (r"smi_larb1:\s*larb1\s*\{",
                  {"#mediatek,larb-cells": "<1>"}),
    "dsiphy0": (r"dsiphy0:\s*phy\s*\{", {
        "#phy-cells": "<0>", "#clock-cells": "<0>",
        "status": '"disabled"'}),
    "pio": (r"pio:\s*pinctrl\s*\{", {
        "#gpio-cells": "<2>", "gpio-controller": None}),
    "mt6368_vio28": (r"mt6368_vio28:\s*regulator-vio28\s*\{",
                     {"regulator-name": '"mt6368_vio28"'}),
    "mt6368_vibr": (r"mt6368_vibr:\s*regulator-vibr\s*\{",
                    {"regulator-name": '"mt6368_vibr"'}),
    "disp1_mutex0": (
        r"disp1_mutex0:\s*disp1-mutex0@14201000\s*\{", {
            "compatible": '"mediatek,mt6899-disp-mutex"',
            "reg": "<0x0 0x14001000 0x0 0x1000>, "
                   "<0x0 0x14201000 0x0 0x1000>, "
                   "<0x0 0x14401000 0x0 0x1000>",
            "interrupts": "<0 475 4>, <0 442 4>, <0 678 4>",
            "clocks": "<&dispsys_config_clk 3>, "
                      "<&dispsys1_config_clk 3>, "
                      "<&ovlsys_config_clk 7>",
            "power-domains": "<&hfrpsys 21>",
            "status": '"disabled"'}),
    "disp_ovl0_2l": (
        r"disp_ovl0_2l:\s*disp-ovl0-2l@14402000\s*\{", {
            "compatible": '"mediatek,mt6899-disp-ovl"',
            "reg": "<0x0 0x14402000 0x0 0x1000>",
            "interrupts": "<0 679 4>",
            "clocks": "<&ovlsys_config_clk 9>",
            "power-domains": "<&hfrpsys 22>",
            "iommus": "<&disp_iommu 1>, <&disp_iommu 0>",
            "mediatek,larb": "<&smi_larb0 1>, <&smi_larb1 32>",
            "status": '"disabled"'}),
    "disp_dsc_wrap0": (
        r"disp_dsc_wrap0:\s*disp1-dsc-wrap0@14206000\s*\{", {
            "compatible": '"mediatek,mt6899-disp-dsc"',
            "reg": "<0x0 0x14206000 0x0 0x1000>",
            "interrupts": "<0 481 4>",
            "clocks": "<&dispsys1_config_clk 21>",
            "status": '"disabled"'}),
    "dsi0": (r"dsi0:\s*dsi@1420a000\s*\{", {
        "compatible": '"mediatek,mt6899-dsi"',
        "reg": "<0x0 0x1420a000 0x0 0x1000>",
        "interrupts": "<0 488 4>",
        "clocks": "<&dispsys1_config_clk 29>, "
                  "<&dispsys1_config_clk 53>, <&dsiphy0>",
        "clock-names": '"engine", "digital", "hs"',
        "phys": "<&dsiphy0>", "phy-names": '"dphy"',
        "#address-cells": "<1>", "#size-cells": "<0>",
        "status": '"disabled"'}),
    "panel@0": (r"panel@0\s*\{", {
        "compatible": '"xiaomi,rodin-o10-42-02-0a"',
        "reg": "<0>", "reset-gpios": "<&pio 41 0>",
        "enable-gpios": "<&pio 64 0>",
        "dvdd-gpios": "<&pio 72 0>",
        "vio18-supply": "<&mt6368_vio28>",
        "vibr30-supply": "<&mt6368_vibr>",
        "status": '"disabled"'}),
}


def direct_props(body):
    """(prop, valor) diretos do bloco; filho aninhado nao conta.

    Booleana direta vira (prop, None). Valor com whitespace
    colapsado p/ comparar com DIRECT_PROPS.
    """
    out, depth = [], 0
    for m in re.finditer(
            r'[{}]|([#\w][\w,#-]*)\s*=\s*([^;]+);|([\w-]+)\s*;',
            body):
        tok = m.group(0)
        if tok == "{":
            depth += 1
        elif tok == "}":
            depth -= 1
        elif depth == 0 and m.group(1) is not None:
            out.append((m.group(1), " ".join(m.group(2).split())))
        elif depth == 0:
            out.append((m.group(3), None))
    return out


def node_block(shape, label):
    """Return text from 'label:' to the next top node label."""
    m = re.search(rf"\b{label}:\s", shape)
    if not m:
        return ""
    rest = shape[m.start():]
    nxt = re.search(r"\n\t\w[\w-]*:\s[\w-]+@", rest[1:])
    return rest[:nxt.start() + 1] if nxt else rest


def check_texts(bind, shape, p119, p120, p121):
    """Return (0, pass-msg) or (1, fail-msg)."""
    patches = [p119, p120, p121]
    # Padding em comentario nao conta: shape/binding sem
    # comentarios p/ toda checagem de presenca/contagem.
    shape = strip_dts_comments(shape)
    bind_code = strip_yaml_comments(bind)
    # Merge/override (lote 0392): so /dts-v1/ de diretiva e
    # allowlist exata de nos/propriedades/booleanas. Sem
    # isso `&label { reg = <dead>; }`, 2o root, `reg`
    # duplicado ou prop inventada venciam no DT com o
    # checker verde, pois EXACT so prova presenca.
    if re.findall(r"/([\w-]+)/", shape) != ["dts-v1"]:
        return 1, "shape: diretiva alem de /dts-v1/ " \
                  "(include/plugin/memreserve/delete-*)"
    for what, pattern, want in (
            ("nos", r"(?<![\w@#-])([\w@-]+)\s*\{", SHAPE_NODES),
            ("propriedades", r"(?<![\w,#-])([#\w][\w,#-]*)\s*=",
             SHAPE_PROPS),
            ("booleanas", r"(?<![\w,#-])([\w-]+)\s*;",
             SHAPE_BOOLS)):
        got = dict(collections.Counter(re.findall(pattern, shape)))
        if got != want:
            extra = {k: got[k] for k in got
                     if got[k] != want.get(k)}
            missing = {k: want[k] for k in want
                       if got.get(k) != want[k]}
            return 1, f"shape {what} fora da allowlist: " \
                      f"extra={extra} esperado={missing}"
    # Providers referenced by the shape exist in 0119.
    for label in ("dispsys_config_clk", "dispsys1_config_clk",
                  "ovlsys_config_clk", "hfrpsys"):
        if f"{label}:" not in p119:
            return 1, f"0119 sem provider {label}"
    for idx, needle in EXACT:
        if needle not in patches[idx]:
            return 1, f"fonte patch {idx} sem {needle!r}"
        # phys line is split in the shape; check both halves.
        if needle.startswith("phys ="):
            ok = "phys = <&dsiphy0>;" in shape and \
                'phy-names = "dphy";' in shape
        else:
            ok = needle in shape
        if not ok:
            return 1, f"shape diverge da fonte: {needle!r}"

    # Fail-closed (lote 0376): TODAS as strings de TODA
    # atribuicao compatible contam. Antes so a 1a string de
    # 'compatible = "a";' era vista, entao um fallback
    # inventado ("mediatek,mt6899-disp-ovl",
    # "mediatek,mt6897-disp-ovl") passava verde e poderia
    # casar driver de outra geracao. Exige exatamente os 5
    # permitidos, uma vez cada, sem forma fora do padrao.
    assigns = re.findall(r"\bcompatible\s*=\s*([^;]+);", shape)
    got = [c for a in assigns for c in re.findall(r'"([^"]+)"', a)]
    if (len(re.findall(r"\bcompatible\b", shape)) != len(assigns)
            or sorted(got) != sorted(ALLOWED_COMPATS)):
        return 1, f"compatibles shape {sorted(got)} != permitido"
    for banned in BANNED_BLOCKS:
        if banned in shape or banned in bind:
            return 1, f"bloco inventado {banned} (ausente em 0120)"
    # Clock ids in shape == ids consumed in 0120/0121.
    ids = sorted(int(i) for i in re.findall(
        r"<&(?:dispsys_config_clk|dispsys1_config_clk|"
        r"ovlsys_config_clk) (\d+)>", shape))
    if ids != [3, 3, 7, 9, 21, 29, 53]:
        return 1, f"clock ids shape {ids} != fonte [3,3,7,9,21,29,53]"
    irqs = sorted(int(i) for i in re.findall(
        r"interrupts = <0 (\d+) 4>", shape) +
        [i for grp in re.findall(r"interrupts = ([^;]+);", shape)
         for i in re.findall(r"<0 (\d+) 4>", grp)[1:]])
    if irqs != [442, 475, 481, 488, 678, 679]:
        return 1, f"IRQs shape {irqs} != fonte"

    # Flip: "ok" e alias de enabled e /delete-property/ status
    # apaga o disabled (sem status = enabled por padrao); a
    # ultima atribuicao vence no DT, entao TODA atribuicao de
    # status no shape tem que ser "disabled", exatamente 7
    # (5 pipeline + stubs hfrpsys/dsiphy0), e cada no nomeado
    # tem que carregar o seu no nivel direto do proprio bloco:
    # contagem global sozinha deixaria um no sem status (=
    # enabled por padrao) mascarado por status extra alheio.
    if "/delete-property/" in shape or "/delete-node/" in shape:
        return 1, "flip detectado (/delete-property/ ou /delete-node/)"
    statuses = re.findall(r'\bstatus\s*=\s*"([^"]*)"\s*;', shape)
    if statuses != ["disabled"] * len(STATUS_NODES):
        return 1, f"shape: status {statuses} != " \
                  f"{len(STATUS_NODES)}x disabled " \
                  "(hfrpsys/dsiphy0/mutex/ovl/dsc/dsi/panel, " \
                  "sem ok/okay/override)"
    for name, header in STATUS_NODES:
        count, body = brace_body(shape, header)
        if count != 1 or body is None:
            return 1, f"no {name} ausente/duplicado/desbalanceado"
        direct = direct_statuses(body)
        if direct != ["disabled"]:
            return 1, f"no {name}: status direto {direct} != " \
                      "['disabled'] (sem status = enabled)"
    # Dono do valor (lote 0417): swap compatible/reg/IRQ/
    # clock/power entre nos preserva allowlist+EXACT+
    # multiset; so a prop direta exata de cada no reprova.
    for name, (header, want) in DIRECT_PROPS.items():
        count, body = brace_body(shape, header)
        if count != 1 or body is None:
            return 1, f"no {name} ausente/duplicado/desbalanceado"
        got_list = direct_props(body)
        got = dict(got_list)
        if len(got) != len(got_list) or got != want:
            extra = {k: got[k] for k in got
                     if got[k] != want.get(k)}
            missing = {k: want[k] for k in want
                       if got.get(k) != want[k]}
            return 1, f"no {name}: props diretas fora da fonte: " \
                      f"extra={extra} esperado={missing}"
    # Cells aninhadas dos 4 ports (fora das props diretas):
    # sequencia exata, raiz 2/2 e ports/dsi 1/0.
    for prop, want in (("#address-cells", ["2"] + ["1"] * 5),
                       ("#size-cells", ["2"] + ["0"] * 5)):
        got = re.findall(rf"{prop}\s*=\s*<(\d+)>", shape)
        if got != want:
            return 1, f"shape {prop} {got} != {want}"
    if re.search(r'\bstatus\s*=\s*"(?:ok|okay)"', bind):
        return 1, "flip detectado (status ok/okay no binding)"
    if 'status = "disabled"' not in bind_code:
        return 1, "binding exemplo sem disabled"

    # Dono do endpoint (lote 0417): trocar os blocos
    # endpoint inteiros entre port@0/port@1 mantem a
    # reciprocidade por label e inverte a semantica do
    # port; a sequencia port->endpoint do shape pristine
    # e fixa, e reg de port tem que ser o unit-address.
    seq = [a or b for a, b in re.findall(
        r"\b(port@\d+)\s*\{|\b(ovl_out|dsc_in|dsc_out|"
        r"dsi_in|dsi_out|panel_in):\s*endpoint\s*\{", shape)]
    want_seq = ["port@0", "ovl_out", "port@0", "dsc_in",
                "port@1", "dsc_out", "port@0", "dsi_in",
                "port@1", "dsi_out", "port@0", "panel_in"]
    if seq != want_seq:
        return 1, f"grafo: endpoint fora do port dono {seq}"
    port_regs = re.findall(
        r"\bport@(\d+)\s*\{\s*reg\s*=\s*<(\d+)>;", shape)
    if port_regs != [("0", "0"), ("0", "0"), ("1", "1"),
                     ("0", "0"), ("1", "1"), ("0", "0")]:
        return 1, f"grafo: reg de port != unit-address {port_regs}"
    # Graph: each endpoint defined once, reciprocal pairs.
    # O destino tem que estar DENTRO do corpo daquele endpoint:
    # trocar destinos preserva o multiset global de strings.
    for a, b in PAIRS:
        for src, dst in ((a, b), (b, a)):
            count, body = endpoint_body(shape, src)
            if count != 1 or body is None:
                return 1, f"endpoint {src} ausente/duplicado/desbalanceado"
            got = re.findall(r"remote-endpoint\s*=\s*<&(\w+)>", body)
            if got != [dst]:
                return 1, f"grafo quebrado: {src} aponta {got} != [{dst}]"
    if shape.count("remote-endpoint") != 6:
        return 1, "shape: esperado 6 remote-endpoint (3 pares)"
    mutex = node_block(shape, "disp1_mutex0")
    if re.search(r"(?m)^\s+ports\s*\{", mutex):
        return 1, "mutex com ports (sync-only, fora do grafo)"
    dsc = node_block(shape, "disp_dsc_wrap0")
    if "power-domains" in dsc:
        return 1, "dsc com power-domains (ausente em 0120)"
    for label, ports in (("disp_ovl0_2l", ["port@0"]),
                         ("disp_dsc_wrap0", ["port@0", "port@1"]),
                         ("dsi0", ["port@0", "port@1"])):
        block = node_block(shape, label)
        for port in ports:
            if f"{port} {{" not in block:
                return 1, f"{label} sem {port}"

    # Forma do meta-schema: compatible items: [- enum: [...]]
    # (enum solto + maxItems mistura escalar/array).
    enum = re.search(r"compatible:\n    items:\n      - enum:\n"
                     r"((?:          - .+\n)+)", bind_code)
    got_enum = re.findall(r"- (\S+)", enum.group(1)) if enum else []
    if got_enum != COMPATS:
        return 1, f"binding enum {got_enum} != {COMPATS}"
    for compat in COMPATS:
        if compat not in p120:
            return 1, f"compatible {compat} fora de 0120"
    if "additionalProperties: true" in bind:
        return 1, "binding aberto (additionalProperties: true)"
    for needle in ("additionalProperties: false",
                   "mediatek,larb", "iommus", "power-domains",
                   '"^port@[0-9]+$"', "remote-endpoint",
                   "ports: false", "power-domains: false",
                   "const: disabled"):
        if needle not in bind_code:
            return 1, f"binding sem {needle!r}"
    return 0, ("display-ports: mutex/ovl/dsc binding+shape, "
               "grafo ovl->dsc->dsi->panel reciproco, "
               "7 disabled (5 pipeline + hfrpsys/dsiphy0), "
               "zero reg/IRQ/clock inventado")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--patches", required=True,
                    help="dir with 0119/0120/0121 patches")
    a = ap.parse_args()
    root, patches = pathlib.Path(a.root), pathlib.Path(a.patches)
    rc, msg = check_texts(
        (root / "Documentation/devicetree/bindings/display/"
         "mediatek,mt6899-disp-pipeline.yaml").read_text(),
        (root / "arch/arm64/boot/dts/mediatek/"
         "mt6899-rodin-display-ports-shape.dts").read_text(),
        next(patches.glob("0119*.patch")).read_text(),
        next(patches.glob("0120*.patch")).read_text(),
        next(patches.glob("0121*.patch")).read_text())
    print(("PASS " if rc == 0 else "FAIL: ") + msg)
    return rc


if __name__ == "__main__":
    sys.exit(main())
