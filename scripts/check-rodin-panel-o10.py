#!/usr/bin/env python3
"""Lane 52 checker: xiaomi,rodin-o10 binding amendment.

Fail-closed, source-real: binding must describe exactly
what the series DT carries (panel@0 reset41/enable64 from
0021/0098 context in 0121, dvdd72 + vio18/vibr30 added by
0121, both compatibles + GPIO/supply description from
0018, core meta-schema from 0067) plus the lane 50 ports
contract (dsi port@1 <-> panel port@0). Nothing else:
no timings, no DSC parameters, no ESD interrupts, no
singular port, status required and only "disabled",
unevaluatedProperties: false kept. check_texts() is pure
so negative tests mutate in memory.

Drivers-offline-2222 lane1: substring solta nao prova
nada (mesma classe ja fechada em check-rodin-display-
ports). Antes passavam com rc=0: status="ok" (alias DT
de enabled) em override &{/dsi/panel@0} apos os 2
disabled, /delete-property/ status (sem status =
enabled), needle EXACT so em comentario /* */ do shape
ou # do binding, destinos remote-endpoint trocados
entre os endpoints (multiset preservado, grafo auto-
referente), e propriedade extra/override no panel
(vio18-supply trocado + backlight). Agora shape/lane50
sao conferidos sem comentarios, toda atribuicao de
status e "disabled" em numero exato e no nivel direto
do proprio no, cada endpoint e brace-matched com
destino reciproco dentro do corpo, as propriedades/
filhos diretos de /, dsi e panel@0 sao whitelist exata
e as chaves de properties: do binding sao exatas.
"""
import argparse
import pathlib
import re
import sys

COMPATS = ["xiaomi,rodin-o10-42-02-0a",
           "xiaomi,rodin-o10-36-02-0b"]
# Exact panel strings: must be in patch 0121 (context or
# added lines) and verbatim in the shape. The compatible
# line itself is above the 0121 hunk (pre-existing node);
# it is grounded in 0018's enum + lane 50 shape instead.
PANEL_EXACT = [
    "reg = <0>;",
    "reset-gpios = <&pio 41 0>;",
    "enable-gpios = <&pio 64 0>;",
    "dvdd-gpios = <&pio 72 0>;",
    "vio18-supply = <&mt6368_vio28>;",
    "vibr30-supply = <&mt6368_vibr>;",
]
REQUIRED = ["compatible", "reg", "reset-gpios",
            "enable-gpios", "dvdd-gpios", "vio18-supply",
            "vibr30-supply", "ports", "status"]
# Timings/DSC/init must not be invented (0018: not
# extracted). display-timings may only appear as the
# explicit `display-timings: false` ban in the binding.
BANNED = ["hactive", "vactive", "hfront-porch",
          "vfront-porch", "hsync-len", "vsync-len",
          "pixel-clock", "clock-frequency", "dsi-lanes",
          "slice-width", "slice-height", "dsc-version",
          "bits-per-pixel", "init-sequence", "interrupts",
          "data-lanes", "lane-polarities", "clock-lane",
          "data-clock-lane", "link-frequencies", "num-lanes"]

# Forma DT exata do shape: propriedades e filhos diretos
# por no (whitelist, nao blacklist: propriedade nova ou
# override duplicado reprova ate ser fonte+revisao).
SHAPE_NODES = [
    ("raiz", r"/\s*\{",
     ["#address-cells", "#size-cells"],
     ["pio", "mt6368_vio28", "mt6368_vibr", "dsi"]),
    ("dsi", r"(?m)^\tdsi\s*\{",
     ["#address-cells", "#size-cells", "status"],
     ["ports", "panel@0"]),
    ("panel@0", r"panel@0\s*\{",
     ["compatible", "reg", "reset-gpios", "enable-gpios",
      "dvdd-gpios", "vio18-supply", "vibr30-supply",
      "status"],
     ["ports"]),
]
# Chaves exatas de properties: no binding (indent 2).
BIND_PROPS = ["compatible", "reg", "reset-gpios",
              "enable-gpios", "dvdd-gpios", "vio18-supply",
              "vibr30-supply", "ports", "port",
              "display-timings", "backlight", "status"]


def strip_dts_comments(text):
    """Remove /* */ e // preservando strings (compatibles)."""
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


def brace_body(text, header_re):
    """Corpo brace-matched do unico no que casa header_re.

    Return (count, body): count != 1 ou body None =
    fail-closed.
    """
    matches = list(re.finditer(header_re, text))
    if len(matches) != 1:
        return len(matches), None
    depth, i = 1, matches[0].end()
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return 1, text[matches[0].end():i - 1] if not depth else None


def direct_members(body):
    """(propriedades, filhos) no nivel direto do bloco.

    Filho aninhado nao mascara o pai: status de panel@0
    nao prova o do container dsi e vice-versa. Rotulo
    `x: nome {` conta pelo nome do no (pio/mt6368_*).
    """
    props, children, depth = [], [], 0
    token = re.compile(
        r"[{}]|(?:(?P<label>[\w-]+):\s*)?"
        r"(?P<child>[\w@,.-]+)\s*\{"
        r"|(?P<prop>[#\w,.-]+)\s*(?:=[^;]*)?;")
    for m in token.finditer(body):
        tok = m.group(0)
        if tok == "{":
            depth += 1
        elif tok == "}":
            depth -= 1
        elif m.group("child") is not None:
            # O token consome o '{' do filho: conta em
            # qualquer profundidade, registra so no direto.
            if depth == 0:
                children.append(m.group("label")
                                or m.group("child"))
            depth += 1
        elif depth == 0:
            props.append(m.group("prop"))
    return props, children


def check_statuses(text, expected, onde):
    """Toda atribuicao de status e disabled, exatas N."""
    if "/delete-property/" in text or "/delete-node/" in text:
        return f"flip em {onde} (/delete-property/ ou /delete-node/)"
    got = re.findall(r'\bstatus\s*=\s*"([^"]*)"\s*;', text)
    if got != ["disabled"] * expected:
        return (f"{onde}: status {got} != {expected}x disabled "
                "(sem ok/okay/override; sem status = enabled)")
    return None


def check_endpoint(text, src, dst, onde):
    """Endpoint unico, destino reciproco dentro do corpo."""
    count, body = brace_body(text, rf"\b{src}:\s*endpoint\s*\{{")
    if count != 1 or body is None:
        return f"{onde}: endpoint {src} ausente/duplicado"
    got = re.findall(r"remote-endpoint\s*=\s*<&(\w+)>", body)
    if got != [dst]:
        return f"{onde}: grafo {src} aponta {got} != [{dst}]"
    return None


def check_texts(bind, shape, p0018, p0067, p0121, lane50):
    """Return (0, pass-msg) or (1, fail-msg)."""
    # Padding em comentario nao conta: shape/lane50 sem
    # comentarios DTS, binding sem comentarios YAML, p/
    # toda checagem de presenca/contagem/forma abaixo.
    bind = strip_yaml_comments(bind)
    shape = strip_dts_comments(shape)
    lane50 = strip_dts_comments(lane50)
    # --- Source grounding: 0018 description/enum, 0067
    # meta-schema fix, 0121 panel additions, lane50 graph.
    for needle in ("reset GPIO41", "pm-enable GPIO64",
                   "dvdd GPIO72", "vio28/vibr",
                   "unevaluatedProperties: false",
                   "reset-gpios:", "enable-gpios:",
                   "vio18-supply:", "vibr30-supply:"):
        if needle not in p0018:
            return 1, f"0018 sem {needle!r}"
    for compat in COMPATS:
        if compat not in p0018:
            return 1, f"compatible {compat} fora de 0018"
    # The bug being fixed: dvdd described in prose (0018)
    # and used in DT (0121) but absent as a property.
    if "dvdd-gpios:" in p0018:
        return 1, "0018 ja tinha dvdd-gpios: (premissa lane52 caiu)"
    if "http://devicetree.org/meta-schemas/core.yaml#" not in p0067:
        return 1, "0067 sem meta-schema core"
    for needle in PANEL_EXACT:
        if needle not in p0121:
            return 1, f"0121 sem {needle!r}"
        if needle not in shape:
            return 1, f"shape diverge da fonte: {needle!r}"
    if 'compatible = "xiaomi,rodin-o10-42-02-0a"' not in lane50 \
            or 'compatible = "xiaomi,rodin-o10-42-02-0a"' \
            not in shape:
        return 1, "compatible 42 fora de lane50/shape"
    for needle in ("panel_in: endpoint",
                   "remote-endpoint = <&dsi_out>;",
                   "dsi_out: endpoint",
                   "remote-endpoint = <&panel_in>;"):
        if needle not in lane50:
            return 1, f"lane50 sem contrato {needle!r}"
        if needle not in shape:
            return 1, f"shape sem grafo lane50 {needle!r}"

    # --- Shape: exactly one panel, GPIOs 41/64/72, graph
    # reciprocal, 2 disabled (dsi container + panel).
    if shape.count('compatible = "') != 1:
        return 1, "shape: esperado 1 compatible (panel)"
    gpios = sorted(int(g) for g in
                   re.findall(r"<&pio (\d+) 0>", shape))
    if gpios != [41, 64, 72]:
        return 1, f"shape GPIOs {gpios} != [41, 64, 72] fonte"
    if shape.count("remote-endpoint") != 2:
        return 1, "shape: esperado 2 remote-endpoint (1 par)"
    # Flip: "ok" e alias de enabled, a ultima atribuicao
    # vence e /delete-property/ apaga o disabled. Exato:
    # shape 2 (dsi+panel), lane50 7 (pipeline+stubs, o
    # contrato que este checker consome), exemplo do
    # binding 1. Contagem global nao basta: cada no do
    # shape carrega o seu no nivel direto (whitelist
    # abaixo inclui status 1x em dsi e panel@0).
    for text, expected, onde in ((shape, 2, "shape"),
                                 (lane50, 7, "lane50"),
                                 (bind, 1, "binding exemplo")):
        err = check_statuses(text, expected, onde)
        if err:
            return 1, err
    for name, header, props, children in SHAPE_NODES:
        count, body = brace_body(shape, header)
        if count != 1 or body is None:
            return 1, f"shape: no {name} ausente/duplicado"
        got_props, got_children = direct_members(body)
        if got_props != props or got_children != children:
            return 1, (f"shape {name}: props {got_props} "
                       f"filhos {got_children} != forma exata "
                       f"{props}/{children}")
    # Grafo reciproco dentro do corpo de cada endpoint,
    # no shape e no lane50 consumido (trocar destinos
    # preserva o multiset global de strings).
    for text, onde in ((shape, "shape"), (lane50, "lane50")):
        for src, dst in (("dsi_out", "panel_in"),
                         ("panel_in", "dsi_out")):
            err = check_endpoint(text, src, dst, onde)
            if err:
                return 1, err
    # Panel ports: port@0 unico dentro do bloco panel@0
    # (brace-matched, nao o rabo do arquivo).
    _, panel = brace_body(shape, r"panel@0\s*\{")
    _, ports = brace_body(panel, r"ports\s*\{")
    if ports is None:
        return 1, "panel sem ports"
    got_props, got_children = direct_members(ports)
    if got_props != ["#address-cells", "#size-cells"] or \
            got_children != ["port@0"]:
        return 1, (f"panel ports {got_props}/{got_children} "
                   "!= port@0 unico (lane50)")

    # --- Binding: enum exact, dvdd+ports described,
    # fail-closed status/required/unevaluated.
    # Forma meta-schema (lote B): compatible items: [- enum: [...]]
    # (enum solto mistura escalar/array, igual display-ports).
    enum = re.search(r"compatible:\n    items:\n      - enum:\n"
                     r"((?:          - .+\n)+)", bind)
    got_enum = re.findall(r"- (\S+)", enum.group(1)) \
        if enum else []
    if got_enum != COMPATS:
        return 1, f"binding enum {got_enum} != {COMPATS}"
    # Retarget lane10 noite-2112: binding atual descreve
    # port@0 literal em ports.properties (nao pattern
    # "^port@0$") + patternProperties false p/ port@>=1;
    # forma equivalente-ou-mais-forte, checker acompanha.
    for needle in ("dvdd-gpios:", "ports:",
                   "      port@0:\n",
                   '"^port@[1-9][0-9]*$": false',
                   "remote-endpoint", "port: false",
                   "display-timings: false", "backlight: false",
                   "unevaluatedProperties: false",
                   "$ref: panel-common.yaml#",
                   "http://devicetree.org/meta-schemas/"
                   "core.yaml#"):
        if needle not in bind:
            return 1, f"binding sem {needle!r}"
    if "unevaluatedProperties: true" in bind or \
            "additionalProperties: true" in bind:
        return 1, "binding aberto (properties true)"
    # status: enum only disabled.
    st = re.search(r"\n  status:\n    enum:\n"
                   r"((?:      - .+\n)+)", bind)
    got_st = re.findall(r"- (\S+)", st.group(1)) if st else []
    if got_st != ["disabled"]:
        return 1, f"binding status enum {got_st} != [disabled]"
    req = re.search(r"\nrequired:\n((?:  - .+\n)+)", bind)
    got_req = re.findall(r"- (\S+)", req.group(1)) \
        if req else []
    if got_req != REQUIRED:
        return 1, f"binding required {got_req} != {REQUIRED}"
    # Whitelist exata das chaves de properties: (indent
    # 2): propriedade descrita a mais (supply/brightness/
    # timing fora da lista BANNED) reprova igual.
    section = re.search(r"(?m)^properties:\n(.*?)^required:",
                        bind, re.S)
    got_props = re.findall(r"(?m)^  ([\w-]+):",
                           section.group(1)) if section else []
    if got_props != BIND_PROPS:
        return 1, f"binding properties {got_props} != {BIND_PROPS}"
    # Example carries the full disabled panel + graph.
    for needle in PANEL_EXACT + [
            'compatible = "xiaomi,rodin-o10-42-02-0a"',
            "panel_in: endpoint", "port@0 {"]:
        if needle not in bind:
            return 1, f"binding exemplo sem {needle!r}"
    if 'status = "disabled";' not in bind:
        return 1, "binding exemplo sem disabled"

    # --- Nothing invented: timings/DSC/IRQ in shape or
    # binding example/properties (prose mentions of DSC/
    # ESD in description are source text from 0018).
    for banned in BANNED:
        if banned in shape:
            return 1, f"shape com {banned} inventado"
        if re.search(rf"(?m)^  {re.escape(banned)}:", bind):
            return 1, f"binding descreve {banned} (nao extraido)"
    if "display-timings {" in shape or \
            "display-timings:" in bind.replace(
                "display-timings: false", ""):
        return 1, "display-timings descrito (nao extraido)"
    return 0, ("panel-o10: dvdd-gpios+ports port@0 no binding, "
               "GPIO 41/64/72 e supplies verbatim 0121, "
               "disabled-only, zero timings/DSC inventado")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--patches", required=True,
                    help="dir with 0018/0067/0121 patches")
    ap.add_argument("--lane50-shape", required=True)
    a = ap.parse_args()
    root, patches = pathlib.Path(a.root), \
        pathlib.Path(a.patches)
    rc, msg = check_texts(
        (root / "Documentation/devicetree/bindings/display/"
         "panel/xiaomi,rodin-o10.yaml").read_text(),
        (root / "arch/arm64/boot/dts/mediatek/"
         "mt6899-rodin-panel-o10-shape.dts").read_text(),
        next(patches.glob("0018*.patch")).read_text(),
        next(patches.glob("0067*.patch")).read_text(),
        next(patches.glob("0121*.patch")).read_text(),
        pathlib.Path(a.lane50_shape).read_text())
    print(("PASS " if rc == 0 else "FAIL: ") + msg)
    return rc


if __name__ == "__main__":
    sys.exit(main())
