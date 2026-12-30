#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Consumidor GPIO/pinctrl fail-closed (rodin MT6899, 7.3). HW=0.

As cercas existentes nao olham o consumidor: pinmux-claims/conflitos-v2
zeram pinctrl-N e pin em 2 grupos, arity cobre clocks/interrupts e
phandles exclui *-gpios do escopo. Descomentar o vendor verbatim
(goodix,irq-gpio = <&pio 9 0x2008>) ou reset-gpios com 1 cell passava
nos dois. Este checker valida, em todo .dts/.dtsi/.dtso de mediatek/:

  - *-gpios/*-gpio/gpios/gpio (singular do regulator-fixed,
    lote 0451: fora do padrao com hifen escapava inteiro):
    cada entrada <&pio PIN FLAGS> exata
    (#gpio-cells = <2> do binding mt6899-pinctrl), PIN em 0..234
    (235 GPIOs), FLAGS so bits mainline dt-bindings/gpio/gpio.h
    (mask 0x3f; vendor 0x2008/0x2002 reprova ate traduzir), sem
    OPEN_DRAIN|OPEN_SOURCE nem 2 pulls ao mesmo tempo;
  - gpio-names so com gpios no mesmo no, contagem igual, sem
    duplicado/vazio;
  - pinctrl-names x pinctrl-N no mesmo no: sem buraco de indice,
    contagem igual quando names presente, sem nome duplicado,
    pinctrl-N>0 sem names reprova (estado inalcancavel por nome).
    A cerca zero-pinctrl-N das claims continua valendo por cima;
  - gpio-hog so filho de &pio/pinctrl@10005000, gpios = <PIN FLAGS>
    1 entrada valida, exatamente um de input/output-low/output-high;
  - pino de consumidor/hog nao repete no mesmo escopo (fragmentos
    nao-shape sao uma TU so; cada *-shape.dts e TU propria) nem
    colide com pinmux de funcao nao-GPIO (consumidor de pino muxado
    p/ SPI2/I2C/etc. e conflito, nao pareamento). Pinmux e lido de
    TODOS os arquivos e funcao conflitante p/ o mesmo pino reprova
    (lote 0451: so mt6899-pinmux.dtsi era lido e o dict sobrescrevia
    grupo rival anterior, escondendo a colisao);
  - /delete-property/ de prop relevante reprova (ordem nao provavel).

Uso: check-rodin-gpio-consumers.py [--root <tree>]  (default: pai de scripts/)
Arquivo/pattern ausente e FAIL, nunca skip. NAO-FLASHABLE.
"""
import argparse
import re
import sys
from pathlib import Path

MEDIATEK = Path("arch/arm64/boot/dts/mediatek")
NGPIO = 235
FLAG_MACROS = {
    "GPIO_ACTIVE_HIGH": 0, "GPIO_ACTIVE_LOW": 1, "GPIO_OPEN_DRAIN": 2,
    "GPIO_OPEN_SOURCE": 4, "GPIO_PULL_UP": 8, "GPIO_PULL_DOWN": 16,
    "GPIO_PULL_DISABLE": 32,
}
FLAG_MASK = 0x3F
RELEVANT_DELETE = re.compile(
    r"/delete-property/\s*([\w,#-]+)\s*;")
PROP_RE = re.compile(r"^([\w,#-]+)\s*(?:=\s*(.*))?$", re.S)


def strip_comments(text):
    """Remove /* */ e // sem comer string (// dentro de "..." nao e
    comentario e nao pode esconder prop na mesma linha)."""
    out, i, n = [], 0, len(text)
    while i < n:
        two = text[i:i + 2]
        if two == "/*":
            j = text.find("*/", i + 2)
            if j < 0:
                return None
            out.append("\n" * text[i:j].count("\n"))
            i = j + 2
        elif two == "//":
            j = text.find("\n", i)
            i = n if j < 0 else j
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


def parse_nodes(code):
    """[(header, parent_header, {prop: [valores]})] so props diretas."""
    nodes, stack = [], []  # stack: [header, props, buf]
    buf = ""
    i, n = 0, len(code)
    while i < n:
        c = code[i]
        if c == '"':
            j = i + 1
            while j < n and code[j] != '"':
                j += 2 if code[j] == "\\" else 1
            buf += code[i:j + 1]
            i = j + 1
            continue
        if c == "{":
            header = " ".join(buf.split())
            parent = stack[-1][0] if stack else ""
            stack.append([header, {}, parent])
            nodes.append(stack[-1])
            buf = ""
        elif c == "}":
            if not stack:
                return None
            stack.pop()
            buf = ""
        elif c == ";":
            stmt = buf.strip()
            buf = ""
            if stack and stmt and not stmt.startswith(("#", "/dts-", "/plugin/")):
                m = PROP_RE.match(stmt)
                if m and "{" not in stmt:
                    stack[-1][1].setdefault(m.group(1), []).append(
                        (m.group(2) or "").strip())
        else:
            buf += c
        i += 1
    return nodes if not stack else None


def eval_flags(expr):
    """int ou None: numero, macro conhecida, | e parenteses apenas."""
    expr = expr.strip()
    if not re.fullmatch(r"[A-Za-z0-9_()| \t]+", expr):
        return None
    total = 0
    for tok in expr.replace("(", " ").replace(")", " ").split("|"):
        tok = tok.strip()
        if tok in FLAG_MACROS:
            total |= FLAG_MACROS[tok]
        elif re.fullmatch(r"0[xX][0-9a-fA-F]+|\d+", tok):
            total |= int(tok, 0)
        else:
            return None
    return total


def check_flags(where, flags, errors):
    if flags & ~FLAG_MASK:
        errors.append(f"{where}: flags {flags:#x} fora da mask mainline "
                      f"{FLAG_MASK:#x} (vendor nao traduzido?)")
    if flags & 0x2 and flags & 0x4:
        errors.append(f"{where}: GPIO_OPEN_DRAIN|GPIO_OPEN_SOURCE juntos")
    pulls = [b for b in (0x8, 0x10, 0x20) if flags & b]
    if len(pulls) > 1:
        errors.append(f"{where}: pulls contraditorios em flags {flags:#x}")


def parse_entries(where, value, hog, errors):
    """[(pin, flags)] de '<&pio PIN FLAGS>, ...' (hog: '<PIN FLAGS>')."""
    groups = re.findall(r"<([^<>]*)>", value)
    rest = re.sub(r"<[^<>]*>", "", value).replace(",", "").strip()
    if rest or not groups:
        errors.append(f"{where}: valor nao e so entradas <...>: {value!r}")
        return []
    entries = []
    for g in groups:
        toks = g.split()
        if hog:
            if len(toks) < 2:
                errors.append(f"{where}: hog gpios aridade {len(toks)} != 2 "
                              f"(<PIN FLAGS>): <{g.strip()}>")
                continue
            pin_tok, flag_expr = toks[0], " ".join(toks[1:])
        else:
            if len(toks) < 3 or toks[0] != "&pio":
                errors.append(f"{where}: entrada != <&pio PIN FLAGS> "
                              f"(#gpio-cells=2, unico controller): "
                              f"<{g.strip()}>")
                continue
            pin_tok, flag_expr = toks[1], " ".join(toks[2:])
        if not re.fullmatch(r"0[xX][0-9a-fA-F]+|\d+", pin_tok):
            errors.append(f"{where}: PIN nao literal provavel: {pin_tok!r}")
            continue
        pin = int(pin_tok, 0)
        if not 0 <= pin < NGPIO:
            errors.append(f"{where}: PIN {pin} fora de 0..{NGPIO - 1}")
            continue
        flags = eval_flags(flag_expr)
        if flags is None:
            errors.append(f"{where}: FLAGS nao provavel: {flag_expr!r}")
            continue
        check_flags(where, flags, errors)
        entries.append((pin, flags))
    return entries


def is_gpio_prop(prop):
    return prop in ("gpios", "gpio") or prop.endswith(("-gpios", "-gpio"))


def strings(value):
    return re.findall(r'"([^"]*)"', value)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root",
                    default=str(Path(__file__).resolve().parent.parent))
    root = Path(ap.parse_args().root)
    dts_dir = root / MEDIATEK
    errors = []
    files = sorted(dts_dir.glob("*.dts")) + sorted(dts_dir.glob("*.dtsi")) \
        + sorted(dts_dir.glob("*.dtso"))
    if not files:
        print(f"FAIL: nenhum .dts/.dtsi/.dtso em {MEDIATEK}", file=sys.stderr)
        return 1
    code = {}
    for p in files:
        stripped = strip_comments(p.read_text(encoding="utf-8"))
        if stripped is None:
            errors.append(f"{p.name}: comentario /* nao fechado")
            stripped = ""
        code[p.name] = stripped
    if "#gpio-cells = <2>" not in code.get("mt6899.dtsi", ""):
        errors.append("mt6899.dtsi: #gpio-cells = <2> ausente "
                      "(aridade do consumidor nao provavel)")
    pinmux_func = {}
    for name in sorted(code):
        for num, func in re.findall(
                r"PINMUX_GPIO(\d+)__FUNC_([A-Z0-9_]+)", code[name]):
            pin = int(num)
            prev = pinmux_func.setdefault(pin, func)
            if prev != func:
                errors.append(
                    f"{name}: PINMUX_GPIO{pin} funcoes conflitantes "
                    f"{prev} x {func} (modelo e 1 funcao/pino, "
                    "fail-closed)")
    if not pinmux_func:
        errors.append("mt6899-pinmux.dtsi: nenhum PINMUX_GPIO*_FUNC_*")

    claims = {}   # escopo -> {pin: onde}
    consumers = 0
    for name in sorted(code):
        scope = name if name.endswith("-shape.dts") else "<fragmentos>"
        for prop in RELEVANT_DELETE.findall(code[name]):
            if is_gpio_prop(prop) \
                    or prop in ("gpio-names", "pinctrl-names") \
                    or re.fullmatch(r"pinctrl-\d+", prop):
                errors.append(f"{name}: /delete-property/ {prop} "
                              "(ordem nao provavel, fail-closed)")
        nodes = parse_nodes(code[name])
        if nodes is None:
            errors.append(f"{name}: chaves desbalanceadas")
            continue
        for header, props, parent in nodes:
            where = f"{name} {header or '<raiz>'}"
            for prop, values in props.items():
                if len(values) > 1 and (
                        is_gpio_prop(prop)
                        or prop in ("gpio-names", "pinctrl-names")
                        or re.fullmatch(r"pinctrl-\d+", prop)):
                    errors.append(f"{where}: {prop} duplicado no no")
            hog = "gpio-hog" in props
            node_entries = {}
            for prop, values in props.items():
                if is_gpio_prop(prop):
                    entries = parse_entries(f"{where} {prop}", values[0],
                                            hog and prop == "gpios", errors)
                    node_entries[prop] = entries
                    consumers += len(entries)
                    for pin, _flags in entries:
                        func = pinmux_func.get(pin)
                        if func and func != f"GPIO{pin}":
                            errors.append(
                                f"{where} {prop}: PIN {pin} muxado p/ "
                                f"{func} no pinmux, nao GPIO{pin}")
                        seen = claims.setdefault(scope, {})
                        if pin in seen:
                            errors.append(
                                f"{where} {prop}: PIN {pin} ja reivindicado "
                                f"em {seen[pin]}")
                        seen.setdefault(pin, f"{where} {prop}")
            if "gpio-names" in props:
                names = strings(props["gpio-names"][0])
                if "gpios" not in props:
                    errors.append(f"{where}: gpio-names sem gpios")
                elif len(names) != len(node_entries.get("gpios", [])):
                    errors.append(
                        f"{where}: gpio-names={len(names)} != "
                        f"gpios={len(node_entries.get('gpios', []))}")
                if len(set(names)) != len(names) or "" in names:
                    errors.append(f"{where}: gpio-names duplicado/vazio "
                                  f"{names}")
            pnames = strings(props["pinctrl-names"][0]) \
                if "pinctrl-names" in props else None
            pidx = sorted(int(p.split("-")[1]) for p in props
                          if re.fullmatch(r"pinctrl-\d+", p))
            if pidx and pidx != list(range(len(pidx))):
                errors.append(f"{where}: pinctrl-N com buraco {pidx}")
            if pnames is not None:
                if len(pnames) != len(pidx):
                    errors.append(f"{where}: pinctrl-names={len(pnames)} "
                                  f"!= pinctrl-N={len(pidx)}")
                if len(set(pnames)) != len(pnames) or "" in pnames:
                    errors.append(f"{where}: pinctrl-names duplicado/vazio "
                                  f"{pnames}")
            elif pidx and max(pidx) > 0:
                errors.append(f"{where}: pinctrl-{max(pidx)} sem "
                              "pinctrl-names (estado inalcancavel)")
            if hog:
                if not (parent == "&pio"
                        or "pinctrl@10005000" in parent):
                    errors.append(f"{where}: gpio-hog fora de &pio "
                                  f"(pai: {parent or '<raiz>'})")
                if len(node_entries.get("gpios", [])) != 1:
                    errors.append(f"{where}: hog sem gpios de 1 entrada")
                dirs = [d for d in ("input", "output-low", "output-high")
                        if d in props]
                if len(dirs) != 1:
                    errors.append(f"{where}: hog direcao {dirs} != "
                                  "exatamente uma")
    if consumers == 0:
        errors.append("nenhum consumidor *-gpios encontrado "
                      "(cerca apagada? fail-closed)")
    for e in errors:
        print(f"FAIL: {e}", file=sys.stderr)
    if errors:
        return 1
    total = sum(len(v) for v in claims.values())
    print(f"verify OK: {consumers} entradas *-gpios, {total} pinos "
          f"reivindicados sem dup/conflito, flags mainline, "
          f"gpio-names/pinctrl-names pareados, hog valido "
          f"({len(files)} arquivos)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
