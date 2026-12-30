#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Exact pins: watchdog + RTC MT6685 rodin (MT6899) 7.3, fail-closed.

NAO-FLASHABLE, HW=0. Complementa check-rodin-watchdog-rtc-suspend.py,
que pina por substring ('0x100' casa '0x1000', '0x580' casa '0x5800')
e nao pina interrupt-parent/interrupt-names/#address-cells/
#size-cells do RTC nem a lista exata de compatibles do watchdog
(syscon/simple-mfd). Aqui cada propriedade dos dois nos (e dos
filhos fg-init/fg-soc/ext-32k) e comparada por valor exato, com
allowlist fechada: prop extra, valor alargado ou pai de IRQ trocado
= FAIL. Nao toca HW, nao arma nada.

Lane B7: o pin era so da definicao no .dtsi. Override posterior
(&mt6685_rtc { base = <0x0>; };, &ext_32k { bits = <7 1>; }; na
board/fragmento, ou um 2o no rtc implicito-okay) fundia na arvore
efetiva sem tocar a definicao: o suspend so barra status=okay/
delete/prop armadora no override, e base/bits/reg nao sao nenhuma
delas. Agora override RTC so pode ser exatamente
{ status = "disabled"; } (sem filho), a definicao rtc e unica no
.dtsi e nenhum outro .dts/.dtsi do mediatek define no rtc.

Lane watchdog-aux: o override do watchdog nao tinha o pin acima
(so o RTC tinha): &watchdog/&{/soc/watchdog@1c00b000} com reg
alargado, compatible trocado, clocks ou filho reboot-mode (status
disabled) fundia na arvore efetiva passando aqui e no suspend
(que so barra okay/delete/prop armadora). Agora override watchdog
tambem e exatamente { status = "disabled"; }, a definicao
watchdog@ e unica no .dtsi e nenhum outro .dts/.dtsi a redefine.

Lane overlay-0230: fragment@N { target = <&watchdog>;
__overlay__ { status = "okay"; }; } (ou target-path p/
watchdog@1c00b000 e rtc/filhos) fundia na arvore efetiva sem
casar nenhum padrao &label { / &{path} { acima: o alvo vai
como phandle/string, nao como override. Agora fragmento com
alvo watchdog/RTC so pode ter __overlay__ exatamente
{ status = "disabled"; }, sem filho, igual ao override.

Uso: check-rodin-watchdog-rtc-exact-pins.py [--root DIR | --dtsi FILE|-]
Exit 0=PASS, 1=FAIL, 2=uso/IO.
"""
import argparse
import pathlib
import re
import sys

DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"

WDT_PROPS = {
    "compatible": ["mediatek,mt6899-wdt", "mediatek,mt6589-wdt",
                   "syscon", "simple-mfd"],
    "reg": [0, 0x1C00B000, 0, 0x100],
    "status": ["disabled"],
}
RTC_PROPS = {
    "compatible": ["mediatek,mt6685-rtc"],
    "interrupt-parent": ["&mt6685_mfd"],
    "interrupts": [0x9, 0],
    "interrupt-names": ["rtc"],
    "base": [0x580],
    "#address-cells": [1],
    "#size-cells": [1],
    "status": ["disabled"],
}
RTC_OVERRIDE_LABELS = ("mt6685_rtc", "fg_init", "fg_soc", "ext_32k")
RTC_CHILDREN = {
    "fg-init@0": {"reg": [0, 0x1], "status": ["disabled"]},
    "fg-soc@1": {"reg": [1, 0x1], "status": ["disabled"]},
    "ext-32k@2": {"reg": [2, 0x1], "bits": [6, 1],
                  "status": ["disabled"]},
}
# Lane RTC 2254: cabecalho exato (rotulo + nome@N, nesta ordem) de
# TODOS os filhos diretos do rtc. A lista anterior so enumerava
# filhos com @N: filho extra sem @ (inclusive aninhado dentro de
# fg-init/fg-soc/ext-32k) e rotulo de filho trocado passavam.
RTC_CHILD_HEADERS = ["fg_init: fg-init@0", "fg_soc: fg-soc@1",
                     "ext_32k: ext-32k@2"]


def strip_comments(text):
    """Remove /* */ e // sem comer string (lane8: /* dentro de
    string ou // com chave nao pode esconder/truncar prop)."""
    out, i, state = [], 0, None  # None|'line'|'block'|'str'
    while i < len(text):
        c, nxt = text[i], text[i + 1:i + 2]
        if state == "line":
            if c == "\n":
                state = None
                out.append(c)
            i += 1
            continue
        if state == "block":
            if c == "*" and nxt == "/":
                state = None
                i += 2
                continue
            if c == "\n":
                out.append(c)
            i += 1
            continue
        if state == "str":
            out.append(c)
            if c == "\\" and nxt:
                out.append(nxt)
                i += 2
                continue
            if c == '"':
                state = None
            i += 1
            continue
        if c == "/" and nxt == "*":
            state = "block"
            i += 2
            continue
        if c == "/" and nxt == "/":
            state = "line"
            i += 2
            continue
        if c == '"':
            state = "str"
        out.append(c)
        i += 1
    return "".join(out)


def node_body(text, pattern):
    m = re.search(pattern, text)
    if not m:
        return None
    i = text.index("{", m.start())
    depth, in_str, j = 0, False, i
    while j < len(text):
        c = text[j]
        if in_str:
            if c == "\\":
                j += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j]
        j += 1
    return None


def parse_props(head):
    """Props de um trecho sem filhos: nome -> lista de valores.

    Lane8 (mutantes que sobreviviam aos dois checkers): valor tem
    de ser exatamente uma forma -- lista de strings OU um unico
    grupo <...>. Segundo grupo de celulas (reg/interrupts/base
    alargados), string+celula e expressao viram invalido, nunca
    truncados para o primeiro grupo; prop duplicada (reg largo
    antes do pin) nao e sobrescrita em silencio.
    """
    props = {}
    for stmt in head.split(";"):
        stmt = stmt.strip()
        if not stmt:
            continue
        if "=" not in stmt:
            name, vals = stmt, [True]
        else:
            name, _, value = stmt.partition("=")
            name, value = name.strip(), value.strip()
            if re.fullmatch(r'"[^"]*"(?:\s*,\s*"[^"]*")*', value):
                vals = re.findall(r'"([^"]*)"', value)
            elif re.fullmatch(r"<[^>]*>", value):
                vals = []
                for tok in value[1:-1].split():
                    if tok.startswith("&"):
                        vals.append(tok)
                    else:
                        try:
                            vals.append(int(tok, 0))
                        except ValueError:
                            vals.append(("invalido", tok))
            else:
                vals = [("invalido", value)]
        if name in props:
            props[name] = [("duplicada", name)]
        else:
            props[name] = vals
    return props


def own_props_text(body):
    """Props do proprio no, incluindo as depois dos filhos.

    Lane8: status="okay" apos o ultimo filho do RTC era invisivel
    (so o head antes do 1o filho era parseado).
    """
    out, seg, i, depth, in_str = [], [], 0, 0, False
    while i < len(body):
        c = body[i]
        if in_str:
            if depth == 0:
                seg.append(c)
            if c == "\\" and i + 1 < len(body):
                if depth == 0:
                    seg.append(body[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            if depth == 0:
                seg.append(c)
        elif c == "{":
            if depth == 0:
                head = "".join(seg)
                out.append(head.rsplit(";", 1)[0] + ";"
                           if ";" in head else "")
                seg = []
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                seg = []
        elif depth == 0:
            seg.append(c)
        i += 1
    out.append("".join(seg))
    return "".join(out)


def check_props(label, body, want, errors):
    if body is None:
        errors.append(f"{label}: no ausente")
        return
    got = parse_props(own_props_text(body))
    if got != want:
        for key in sorted(set(got) | set(want)):
            if got.get(key) != want.get(key):
                errors.append(
                    f"{label}: {key}={got.get(key)!r} != pin "
                    f"{want.get(key)!r} (exact-pin, HW=0)")


def node_bodies(text, pattern):
    """Corpos de todos os nos que casam pattern (pattern termina em
    '{'): override duplicado conta, nao so o 1o."""
    bodies = []
    for m in re.finditer(pattern, text):
        depth, in_str, j = 0, False, m.end() - 1
        start = j
        while j < len(text):
            c = text[j]
            if in_str:
                if c == "\\":
                    j += 1
                elif c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
            elif c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
                if depth == 0:
                    bodies.append(text[start + 1:j])
                    break
            j += 1
    return bodies


def check_disabled_overrides(text, errors, where, pats, tag):
    for label, pat in pats:
        for body in node_bodies(text, pat):
            if "{" in body:
                errors.append(f"{where}: &{label} com filho "
                              "aninhado (redefinicao fora do pin "
                              f"{tag}, HW=0)")
                continue
            got = parse_props(own_props_text(body))
            if got != {"status": ["disabled"]}:
                errors.append(f"{where}: &{label} override "
                              f"{got!r} != pin "
                              "{'status': ['disabled']} "
                              f"(exact-pin {tag}, HW=0)")


def check_wdt_overrides(text, errors, where):
    """Override watchdog (label ou path) = status disabled exato."""
    pats = [("watchdog", r"&\s*watchdog\s*\{"),
            ("watchdog-path",
             r"&\s*\{(?:/[^\s{}]+)*/watchdog@1c00b000"
             r"(?:/[^\s{}]+)*\s*\}\s*\{")]
    check_disabled_overrides(text, errors, where, pats, "watchdog")


def check_rtc_overrides(text, errors, where):
    """Override RTC (label ou path) = exatamente status disabled.

    Qualquer outra prop (base/bits/reg/interrupts/clocks/...),
    filho aninhado ou /delete-*/ reescreve o pin da definicao na
    arvore efetiva mantendo o no disabled: drift silencioso que
    viraria HW errado num flip futuro aprovado (HW=0)."""
    pats = [(label, rf"&\s*{label}\s*\{{")
            for label in RTC_OVERRIDE_LABELS]
    # Lane 2350: path p/ filho/descendente do rtc
    # (&{/soc/.../rtc/ext-32k@2} { bits=<7 1>; status="okay"; })
    # escapava: o pin so casava path terminando em /rtc, e o
    # override por path reescrevia bits/status do ext-32k na
    # arvore efetiva sem tocar a definicao nem os labels.
    pats.append(("rtc-path",
                 r"&\s*\{(?:/[^\s{}]+)*/rtc(?:/[^\s{}]+)*\s*\}\s*\{"))
    check_disabled_overrides(text, errors, where, pats, "RTC")


OVERLAY_TARGET_LABELS = ("watchdog",) + RTC_OVERRIDE_LABELS


def check_overlay_fragments(text, errors, where):
    """Fragmento de overlay mirando watchdog/RTC = pin disabled.

    target=<&label> e target-path="/.../rtc/..." nao casam os
    padroes de override; sem isto o __overlay__ reescreve
    status/base/bits/reg na arvore efetiva (HW=0)."""
    for body in node_bodies(
            text, r"(?<![\w-])fragment(?:@[\w-]+)?\s*\{"):
        m = re.search(r"\btarget\s*=\s*<\s*&\s*([\w-]+)\s*>",
                      body)
        label = m.group(1) if m else None
        m = re.search(r'\btarget-path\s*=\s*"([^"]*)"', body)
        path = m.group(1) if m else ""
        if label not in OVERLAY_TARGET_LABELS and not re.search(
                r"watchdog@1c00b000(?:/|$)|/rtc(?:/|$)", path):
            continue
        alvo = f"&{label}" if label else path
        overlays = node_bodies(body, r"__overlay__\s*\{")
        if not overlays:
            errors.append(f"{where}: fragment p/ {alvo} sem "
                          "__overlay__ (exact-pin overlay, HW=0)")
        for overlay in overlays:
            if "{" in overlay:
                errors.append(f"{where}: fragment p/ {alvo} "
                              "__overlay__ com filho aninhado "
                              "(exact-pin overlay, HW=0)")
                continue
            got = parse_props(own_props_text(overlay))
            if got != {"status": ["disabled"]}:
                errors.append(f"{where}: fragment p/ {alvo} "
                              f"__overlay__ {got!r} != pin "
                              "{'status': ['disabled']} "
                              "(exact-pin overlay, HW=0)")



def direct_child_headers(body):
    """Cabecalhos normalizados dos filhos diretos de um no.

    Todo '{' no nivel do corpo abre um filho, com ou sem
    unit-address (@N) e com ou sem rotulo; o cabecalho e o trecho
    apos o ultimo ';' antes da chave. Filho aninhado (depth > 0)
    nao entra aqui: quem chama exige zero '{' dentro de cada
    filho pinado."""
    headers, seg, depth, in_str, i = [], [], 0, False, 0
    while i < len(body):
        c = body[i]
        if in_str:
            if depth == 0:
                seg.append(c)
            if c == "\\" and i + 1 < len(body):
                if depth == 0:
                    seg.append(body[i + 1])
                i += 2
                continue
            if c == '"':
                in_str = False
            i += 1
            continue
        if c == '"':
            in_str = True
            if depth == 0:
                seg.append(c)
        elif c == "{":
            if depth == 0:
                head = "".join(seg).rsplit(";", 1)[-1]
                head = re.sub(r"\s+", " ", head).strip()
                head = re.sub(r"\s*:\s*", ": ", head)
                headers.append(head)
                seg = []
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                seg = []
        elif depth == 0:
            seg.append(c)
        i += 1
    return headers


def check_text(text):
    errors = []
    text = strip_comments(text)
    wdt = node_body(text, r"\bwatchdog\s*:\s*watchdog@1c00b000\s*\{")
    check_props("watchdog@1c00b000", wdt, WDT_PROPS, errors)
    if wdt is not None and "{" in wdt:
        errors.append("watchdog@1c00b000: filho inesperado "
                      "(reboot-mode nao portado, HW=0)")
    rtc = node_body(text, r"\bmt6685_rtc\s*:\s*rtc\s*\{")
    check_props("mt6685_rtc", rtc, RTC_PROPS, errors)
    if rtc is not None:
        for name, want in RTC_CHILDREN.items():
            child = node_body(
                rtc, rf"(?<![\w-]){re.escape(name)}\s*{{")
            check_props(f"mt6685_rtc/{name}", child, want, errors)
            if child is not None and "{" in child:
                errors.append(f"mt6685_rtc/{name}: filho aninhado "
                              "inesperado (exact-pin RTC, HW=0)")
        kids = direct_child_headers(rtc)
        if kids != RTC_CHILD_HEADERS:
            errors.append(f"mt6685_rtc: filhos {kids} != pin "
                          f"{RTC_CHILD_HEADERS} (HW=0)")
    # Lane B7: definicao rtc unica (2o rtc/rtc@ implicito-okay ou
    # redefinicao por path fundia sem tocar o no pinado) e nenhum
    # override RTC reescrevendo o pin neste arquivo.
    defs = re.findall(r"(?<![\w-])rtc(?:@[\w-]+)?\s*\{", text)
    if len(defs) != 1:
        errors.append(f"mt6685_rtc: {len(defs)} definicoes rtc "
                      "no .dtsi, esperado 1 (exact-pin RTC, HW=0)")
    check_rtc_overrides(text, errors, DTSI)
    wdt_defs = re.findall(r"(?<![\w-])watchdog@[\w-]+\s*\{", text)
    if len(wdt_defs) != 1:
        errors.append(f"watchdog: {len(wdt_defs)} definicoes "
                      "watchdog@ no .dtsi, esperado 1 "
                      "(exact-pin watchdog, HW=0)")
    check_wdt_overrides(text, errors, DTSI)
    check_overlay_fragments(text, errors, DTSI)
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--dtsi", help="arquivo mt6899.dtsi ou - (stdin)")
    args = ap.parse_args(argv)
    try:
        if args.dtsi == "-":
            text = sys.stdin.read()
        elif args.dtsi:
            text = pathlib.Path(args.dtsi).read_text()
        else:
            text = (pathlib.Path(args.root) / DTSI).read_text()
    except OSError as exc:
        print(f"ERRO IO: {exc}", file=sys.stderr)
        return 2
    errors = check_text(text)
    if not args.dtsi:
        # Lane B7: board/fragmentos incluidos tambem fundem na
        # arvore efetiva; override RTC neles segue o mesmo pin e
        # definicao rtc fora do .dtsi e no novo sem pin.
        dts_dir = pathlib.Path(args.root) / pathlib.Path(DTSI).parent
        for path in sorted(dts_dir.glob("*.dts")) + \
                sorted(dts_dir.glob("*.dtsi")):
            if path.name == pathlib.Path(DTSI).name:
                continue
            try:
                other = strip_comments(path.read_text())
            except OSError as exc:
                errors.append(f"{path.name}: leitura falhou {exc}")
                continue
            check_rtc_overrides(other, errors, path.name)
            check_wdt_overrides(other, errors, path.name)
            check_overlay_fragments(other, errors,
                                    path.name)
            if re.search(r"(?<![\w-])watchdog@[\w-]+\s*\{", other):
                errors.append(f"{path.name}: definicao/redefinicao "
                              "watchdog@ fora do mt6899.dtsi "
                              "(no watchdog sem pin, HW=0)")
            if re.search(r"(?<![\w-])rtc(?:@[\w-]+)?\s*\{", other):
                errors.append(f"{path.name}: definicao rtc fora "
                              "do mt6899.dtsi (no RTC sem pin, "
                              "HW=0)")
    if errors:
        print("FAIL watchdog/rtc exact-pins (NAO-FLASHABLE, HW=0):")
        for err in errors:
            print(f"  - {err}")
        return 1
    print("PASS watchdog/rtc exact-pins disabled fail-closed "
          "(NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
