#!/usr/bin/env python3
"""Lane 48 checker fail-closed: touch focaltech node shape.

Prova (sem creditar placar): main 22abc02 tem spi1 com filho
unico goodix_touch (xiaomi,touch-spi, CS0, disabled) + fragmento
focaltech,* sem compatible; driver ft3683g so casa
focaltech,ft3683g e recusa -ENODEV sem tocar HW; o shape de
staging e o override Option-B/arbiter (compatible unico, disabled,
sem IRQ/reset/GPIO/supply inventados) e NAO esta incluido no
rodin.dts default -- logo touch/driver segue rejeitada no main
(rc=1 da lane36) e nenhum chip e assertado.  Binding proposta
descreve so o contrato de placa ja existente.

authorizes_flip sempre False. NAO-FLASHABLE, HW=0, placar intacto.
Funcao pura textos->dict p/ testes negativos em memoria.
"""
import re

MAIN = "22abc024af5c6a334f1a723dc185a470a51b7cd6"
SHAPE_NAME = "mt6899-touch-focaltech-node.dtsi"
FORBIDDEN_PROPS = ("interrupts", "interrupts-extended",
                   "interrupt-parent", "interrupt-names",
                   "wakeup-source", "linux,wakeup", "reset-gpios",
                   "pinctrl-names", "pinctrl-0", "clocks",
                   "clock-names", "vdd-supply", "iovdd-supply",
                   "iovdd_focal-supply", "avdd-supply")
FOCAL_PROPS = {
    "focaltech,iovdd-name": '"iovdd_focal"',
    "focaltech,max-touch-number": "<10>",
    "focaltech,super-resolution-factors": "<100>",
    "focaltech,display-coords": "<0 0 121999 271199>",
    "focaltech,support-fod": "<1>",
    "focaltech,fod-lx": "<505>",
    "focaltech,fod-ly": "<2339>",
    "focaltech,fod-x-size": "<210>",
    "focaltech,fod-y-size": "<210>",
}


def _strip(t):
    """Apaga /* */ e // preservando strings e quebras de linha.

    Sem isso, status/include/compatible so em comentario // conta
    como presente e /* */ dentro de string engole codigo real
    (ex.: interrupts inventado entre model="/*" e foo="*/").
    """
    out, i, n = [], 0, len(t)
    while i < n:
        if t.startswith("/*", i) or t.startswith("//", i):
            end = t.find("*/", i + 2) if t[i + 1] == "*" else \
                t.find("\n", i)
            end = n if end < 0 else end + (2 if t[i + 1] == "*" else 0)
            out.append("".join("\n" if ch == "\n" else " "
                               for ch in t[i:end]))
            i = end
        elif t[i] in "\"'":
            j = i + 1
            while j < n and t[j] not in (t[i], "\n"):
                j += 2 if t[j] == "\\" else 1
            j = min(j + 1, n) if j < n and t[j] == t[i] else j
            out.append(t[i:j])
            i = j
        else:
            out.append(t[i])
            i += 1
    return "".join(out)


def _compat(t):
    return re.findall(r'compatible\s*=\s*([^;]+);', _strip(t))


def _status(t):
    return re.findall(r'status\s*=\s*"([^"]+)";', _strip(t))


def check(texts):
    """texts: goodix, focaltech, rodin, driver, shape, binding,
    harness (str). Retorna dict fail-closed."""
    err = []
    g, f, r, d = (texts[k] for k in ("goodix", "focaltech",
                                     "rodin", "driver"))
    s, b, h = texts["shape"], texts["binding"], texts["harness"]
    gs, fs, rs, ss, hs, ds = (_strip(x) for x in (g, f, r, s, h, d))

    # --- main: spi1 filho unico, sem assert de chip ---
    kids = [k.strip().rstrip("{").strip() for k in
            re.findall(r"(?m)^\s*[\w-]+:\s*[\w@.-]+\s*\{", gs)]
    if kids != ["goodix_touch: touch@0"]:
        err.append(f"goodix dtsi filhos {kids} != [goodix_touch touch@0]")
    if "&spi1 {" not in gs:
        err.append("goodix dtsi sem &spi1")
    if _compat(g) != ['"xiaomi,touch-spi"']:
        err.append(f"goodix compatible {_compat(g)} != xiaomi,touch-spi unico")
    if "reg = <0x0>;" not in gs or "spi-max-frequency = <15000000>;" not in gs:
        err.append("goodix reg/CS0 ou teto 15MHz divergiu")
    if _status(g) != ["disabled"]:
        err.append(f"goodix status {_status(g)} != [disabled]")
    if _compat(f):
        err.append(f"fragmento focaltech ganhou compatible {_compat(f)}")
    if "&goodix_touch {" not in fs or _status(f) != ["disabled"]:
        err.append("fragmento focaltech sem &goodix_touch disabled unico")
    for prop, val in FOCAL_PROPS.items():
        if f"{prop} = {val};" not in fs:
            err.append(f"fragmento focaltech sem {prop} = {val}")
    if SHAPE_NAME in rs:
        err.append("shape incluido no rodin.dts default = assert de chip")
    if '#include "mt6899-touch-goodix.dtsi"' not in rs:
        err.append("rodin sem include goodix")
    if '#include "mt6899-touch-focaltech.dtsi"' not in rs:
        err.append("rodin sem include focaltech")
    for ref in ("&spi1", "&goodix_touch"):
        m = re.search(re.escape(ref) + r"\s*\{\s*status\s*=\s*\"(\w+)\";", rs)
        if not m or m.group(1) != "disabled":
            err.append(f"rodin {ref} nao disabled redundante")
    if "focaltech,ft3683g" in gs or "focaltech,ft3683g" in fs:
        err.append("main assertou focaltech,ft3683g no no compartilhado")

    # --- driver: match unico, recusa, zero HW ---
    if re.findall(r'\.compatible\s*=\s*"([^"]+)"', ds) != \
            ["focaltech,ft3683g"]:
        err.append("driver of_match != [focaltech,ft3683g] unico")
    if ".compatible = \"xiaomi,touch-spi\"" in ds:
        err.append("driver reivindicou compatible compartilhado")
    if "return -ENODEV;" not in ds:
        err.append("driver probe sem recusa -ENODEV")
    # Prefixo devm_/threaded e irmaos spi_read/async/transfer
    # escapavam das regexes antigas (\bgpiod_ nao casa
    # devm_gpiod_get: "_" e word-char, sem fronteira).
    for bad in (r"\bwritel(_relaxed)?\s*\(",
                r"\bspi_(sync|async|read|write|transfer|message|"
                r"w8r\w*|setup)\w*\s*\(",
                r"\b(devm_)?request(_threaded)?_irq\s*\(",
                r"\bdevm_request", r"\b(devm_)?gpiod_\w+\s*\(",
                r"\bgpio_\w+\s*\(",
                r"\b(devm_)?regulator_\w+\s*\(",
                r"\b(devm_)?clk_\w+\s*\(",
                r"\b(devm_)?pinctrl_\w+\s*\(",
                r"\binput_register_device\s*\(",
                r"\bof_irq_get\s*\("):
        if re.search(bad, ds):
            err.append(f"driver com acesso HW {bad}")

    # --- shape: override unico, disabled, nada inventado ---
    if ss.count("&goodix_touch {") != 1 or re.search(
            r"(?m)^\s*[\w-]+:\s*[\w@.-]+\s*\{", ss):
        err.append("shape nao e override unico &goodix_touch")
    if _compat(s) != ['"focaltech,ft3683g"']:
        err.append(f"shape compatible {_compat(s)} != ft3683g unico")
    if _status(s) != ["disabled"]:
        err.append(f"shape status {_status(s)} != [disabled] (flip?)")
    # Duplicado nao pode trocar CS/teto por tras do 1o match:
    # dtc fica com o ultimo valor da propriedade repetida.
    if len(re.findall(r"(?m)^\s*reg\s*=", ss)) != 1 or \
            "reg = <0x0>;" not in ss:
        err.append("shape reg != CS0 unico")
    freqs = re.findall(r"spi-max-frequency\s*=\s*<(\d+)>;", ss)
    if len(freqs) != 1 or int(freqs[0]) > 15000000:
        err.append("shape spi-max-frequency ausente/duplicada/>15MHz")
    if "/delete-property/" in ss or "/delete-node/" in ss:
        err.append("shape delete-* (status some = okay implicito)")
    for prop in FORBIDDEN_PROPS:
        if re.search(r"(?m)^\s*" + re.escape(prop) + r"\s*(=|;)", ss):
            err.append(f"shape inventou {prop}")
    # Prefixo vendor (goodix,reset-gpio) e singular -gpio
    # escapavam: [\w-]+ nao atravessa a virgula do prefixo.
    if re.search(r"(?m)^\s*[\w,-]+-gpios?\s*=", ss):
        err.append("shape inventou *-gpio(s)")
    if re.search(r"(?m)^\s*[\w,-]+-supply\s*=", ss):
        err.append("shape inventou *-supply")
    if re.search(r"(?m)^\s*focaltech,", ss):
        err.append("shape duplicou focaltech,* (drift vs fragmento)")

    # --- binding: so contrato existente, sem IRQ/reset exigidos ---
    for needle in ("const: focaltech,ft3683g", "const: 0",
                   "maximum: 15000000", "const: disabled"):
        if needle not in b:
            err.append(f"binding sem {needle!r}")
    # Second-source goodix,* enumerado exato (lote B): wildcard
    # "^goodix,.*$": true admitia goodix,*-gpio/supply armados
    # sem provider; conjunto fechado e' o contrato fail-closed.
    if '"^goodix,.*$"' in b or "patternProperties" in b:
        err.append("binding com wildcard goodix,* (enumerar)")
    for prop in ("goodix,iovdd-name:", "goodix,irq-flags:",
                 "goodix,panel-max-x:", "goodix,panel-max-y:",
                 "goodix,super-resolution-factor:",
                 "goodix,panel-max-w:", "goodix,panel-max-p:",
                 "goodix,firmware-name:", "goodix,config-name:",
                 "goodix,touch-expert-array:"):
        if prop not in b:
            err.append(f"binding sem {prop} enumerado")
    if ("additionalProperties: false" not in b
            and "unevaluatedProperties: false" not in b):
        err.append("binding sem additional/unevaluatedProperties: false")
    req = b.split("required:")[1] \
        .split("additionalProperties")[0] \
        .split("unevaluatedProperties")[0] \
        if "required:" in b else ""
    if "compatible" not in req or "reg" not in req:
        err.append("binding required != compatible+reg")
    for bad in ("interrupts:", "reset-gpios:", "interrupt-parent:"):
        # mencao em comentario/descricao ok; propriedade nao
        if re.search(r"(?m)^  " + re.escape(bad), b):
            err.append(f"binding descreveu {bad} sem provider provado")

    # --- harness dtc: 1 filho, shape aplicado, disabled ---
    hk = [k.strip().rstrip("{").strip() for k in
          re.findall(r"(?m)^\s*[\w-]+:\s*[\w@.-]+\s*\{", hs)]
    if hk.count("goodix_touch: touch@0") != 1 or \
            len([k for k in hk if "touch" in k]) != 1:
        err.append(f"harness filhos touch {hk} != 1")
    if f'/include/ "{SHAPE_NAME}"' not in hs:
        err.append("harness sem include do shape")
    if set(_status(h)) != {"disabled"}:
        err.append(f"harness status {_status(h)} com nao-disabled")

    return {"ok": not err, "errors": err, "main": MAIN,
            "spi1_children": kids, "shape_compatible": _compat(s),
            "authorizes_flip": False, "hw": 0,
            "state": "NAO-FLASHABLE", "placar": "85,26% @04c4667 (162/190 @04c4667)",
            "touch_driver_main": "rejeitada rc=1 (sem node no default)"}
