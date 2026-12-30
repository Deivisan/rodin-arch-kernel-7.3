#!/usr/bin/env python3
"""Fail-closed guard: rodin O10 display/panel fragment stays disabled.

Lane orch3-1 (display-panel), base consolidada e2325e3.  The fragment
from swarm/73-real-display-panel (7a300aa) is inline in
arch/arm64/boot/dts/mediatek/mt6899-rodin.dts: dsi0@1420a000 plus the
two O10 DSC panel candidates, all status = "disabled", because series
0119-0122 (syscons/pipeline/dsi0 clocks-phys-supplies/gate) are
PROPOSTO/BLOCKED and no mt6899-dsi/mipi-dphy/pipeline/pio/mt6368
provider is ported to 7.3 yet.

This checker fails (exit 1) on ANY deviation, and fails closed
(exit 2) on unreadable input.  It authorises nothing: no flash, no
reboot, no slot/UFS write, no status flip.  NAO-FLASHABLE.

Usage: check-rodin-display-panel-disabled.py [mt6899-rodin.dts]
Default path is the in-tree board DTS relative to the repo root.
"""
import re
import sys
from pathlib import Path

DEFAULT = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"

# Provider phandles that must stay documented in comments only, never
# as live properties inside the dsi0 block, until 0119-0122 land.
# Exception (noite-2142 lane09, 0121 retarget): clocks/clock-names/
# phys/phy-names are live ONLY with the exact values pinned below,
# on the disabled dsi0, pointing at disabled providers
# (dispsys1_config_clk + mipi_tx_config0); guard irmao:
# scripts/check-rodin-dsi-0121-retarget.py. Any other value, a
# duplicate prop, or a status flip fails here.
FORBIDDEN_PROPS = (
    "power-domains", "iommus", "resets", "reset-names",
    "dmas", "dma-names",
)
PINNED_PROPS = {
    "clocks": "<&dispsys1_config_clk 29>, <&dispsys1_config_clk 53>, "
              "<&mipi_tx_config0>",
    "clock-names": '"engine", "digital", "hs"',
    "phys": "<&mipi_tx_config0>",
    "phy-names": '"dphy"',
}
FORBIDDEN_SUFFIXES = ("-gpios", "-supply", "-supplies")
# Backlight/brilho: sem no, binding (backlight: false) nem rail
# medidos no rodin. Prop de brilho dentro do painel disabled
# escapava deste checker (e do regex backlight|wled|lp855 de
# test_73_real_backlight_ext) e viajaria ate um flip futuro ja
# com default maximo; no backlight sem status e okay implicito.
# Banido em todo o DTS da placa ate medicao + binding novos.
FORBIDDEN_BRIGHTNESS_PROPS = (
    "backlight", "default-brightness", "brightness-levels",
    "max-brightness",
)
# Nome de no e arbitrario em DT: quem liga o driver e o
# compatible. No renomeado (bl0/panel-backlight) com
# pwm/gpio-backlight escapava do ban por nome (C08).
FORBIDDEN_BACKLIGHT_COMPAT = ("backlight", "wled", "lp855")
# Compatible e quem liga o driver; nome de no e arbitrario e no sem
# status e okay implicito. Um segundo no panel/DSI fora do fragmento
# (sem label/status) escapava: contagem de "okay", labels e bloco
# dsi0 nao viam, mas o driver ligaria. Cada compatible conhecido do
# fragmento display aparece exatamente 1x no DTS (comentarios fora).
PINNED_COMPATIBLES = (
    "mediatek,mt6899-dsi",
    "o10_42_02_0a_dsc_vdo,lcm",
    "o10_36_02_0b_dsc_vdo,lcm",
)


def strip_comments(text):
    """Remove /* */ and // comments, preserving line structure.

    Ciente de string: "//" ou "/*" dentro de "..." e conteudo, nao
    comentario. Sem isso, compatible = "rodin//", "pwm-backlight";
    escondia o compatible (e o resto da linha) de todos os bans
    abaixo e um no backlight vivo (sem status = enabled) passava.
    """
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':  # string literal: copia verbatim (com escapes)
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                j += 1
            out.append(text[i:j])
            i = j
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j  # mantem o \n
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("\n" * text[i:j].count("\n"))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def implicit_okay_errors(text):
    """Nos com compatible sem status sao okay implicito (enabled).

    Os bans acima pinam os compatibles conhecidos do fragmento e
    contam status = "okay", mas um no NOVO fora do dsi0 com
    compatible generico de painel (ex. "simple-panel", ou vendor
    sem token panel/dsi) e SEM status escapava de tudo: nao soma
    okay, nao duplica label/compatible pinado e o driver liga.
    Fail closed estrutural: todo no com compatible, exceto a raiz
    "/" (model/compatible da placa), declara exatamente um
    status = "disabled" neste DTS; habilitar qualquer no exige
    atualizar este guard junto (ja vale p/ o okay explicito).
    """
    errors = []
    stack = []  # [header, has_compatible, [status values]]
    buf = []

    def record(stmt):
        if not stack:
            return
        if re.match(r"compatible\s*=", stmt):
            stack[-1][1] = True
        m = re.match(r"status\s*=\s*(.+)$", stmt, re.S)
        if m:
            stack[-1][2].append(" ".join(m.group(1).split()))

    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':  # string verbatim: { } ; dentro nao estruturam
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                j += 1
            buf.append(text[i:j])
            i = j
        elif c == "{":
            stack.append(["".join(buf).strip(), False, []])
            buf = []
            i += 1
        elif c == "}":
            record("".join(buf).strip())
            buf = []
            i += 1
            if not stack:
                break  # chaves desbalanceadas ja reportadas
            header, has_compat, statuses = stack.pop()
            is_root = header.split()[-1:] == ["/"]
            if has_compat and not is_root and \
                    statuses != ['"disabled"']:
                name = header.split()[-1] if header else "?"
                errors.append(
                    f"no {name} com compatible e status "
                    f"{statuses or 'ausente (okay implicito)'}: "
                    "want exatamente um \"disabled\" (fail closed)")
        elif c == ";":
            record("".join(buf).strip())
            buf = []
            i += 1
        else:
            buf.append(c)
            i += 1
    return errors


def find_block(text, header_regex):
    """Return (count, body) for `header { ... }` with brace matching."""
    matches = list(re.finditer(header_regex + r"\s*\{", text))
    if len(matches) != 1:
        return len(matches), None
    start = matches[0].end()  # just past '{'
    depth = 1
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return 1, text[start:i]
    return 1, None  # unbalanced -> caller treats as error


def prop(body, name):
    m = re.search(r"(?<![\w-])" + re.escape(name) + r"\s*=\s*([^;]+);", body)
    return m.group(1).strip() if m else None


def check_text(raw):
    """Return list of error strings; empty list means PASS."""
    errors = []
    # Splice do cpp (fase 2): backslash-newline some antes
    # de tokenizar, entao status<BS><NL>= "okay" numa
    # reabertura &dsi0 ligava o no no DT compilado sem
    # nenhum regex ver a atribuicao. Juntar os splices
    # primeiro (como o cpp) expoe tudo as checagens abaixo
    # e splice no fim de // mantem a linha seguinte
    # comentada, igual ao preprocessador.
    raw = raw.replace("\\\r\n", "").replace("\\\n", "")
    text = strip_comments(raw)

    if text.count("{") != text.count("}"):
        errors.append("unbalanced braces in board DTS")

    # Exactly one live status = "okay" in the whole board DTS: uart0.
    okays = re.findall(r'status\s*=\s*"okay"\s*;', text)
    if len(okays) != 1:
        errors.append(f'want exactly 1 status = "okay" (uart0), '
                      f"found {len(okays)}")
    # Qualquer status fora de (okay, disabled) -- incl. o alias
    # DT "ok" (enabled) --, status nao-parseavel e delete-*
    # falham: um duplicado status="ok" apos o "disabled"
    # escapava da contagem de okay e do prop() (1a ocorrencia),
    # mas no DT a ultima atribuicao vence. Noite-0400 lane03.
    values = re.findall(r'status\s*=\s*"([^"]*)"\s*;', text)
    bad = [v for v in values if v not in ("okay", "disabled")]
    if bad:
        errors.append(f'status fora de (okay, disabled): {bad} '
                      f'(alias "ok" = enabled, fail closed)')
    if len(re.findall(r"(?<![\w-])status\s*=", text)) != len(values):
        errors.append("status nao-parseavel (fail closed)")
    if "/delete-node/" in text or "/delete-property/" in text:
        errors.append("delete-node/property nao modelado (fail closed)")
    errors.extend(implicit_okay_errors(text))
    for name in FORBIDDEN_BRIGHTNESS_PROPS:
        # (=|;) tambem pega a forma booleana sem valor.
        if re.search(r"(?<![\w-])" + re.escape(name) + r"\s*(=|;)",
                     text):
            errors.append(f"prop de backlight/brilho {name!r} no DTS "
                          "(sem HW medido; fail closed)")
    if re.search(r"(?<![\w-])[\w-]*backlight[\w-]*"
                 r"(@[\w-]+)?\s*\{", text):
        errors.append("no backlight no DTS (okay implicito sem "
                      "status; sem HW medido, fail closed)")
    for name in FORBIDDEN_BACKLIGHT_COMPAT:
        if re.search(r"compatible\s*=[^;]*" + name, text):
            errors.append(f"compatible de backlight {name!r} no DTS "
                          "(no renomeado liga driver; fail closed)")
    for compat in PINNED_COMPATIBLES:
        n = text.count(f'"{compat}"')
        if n != 1:
            errors.append(f"compatible {compat!r}: want exatamente 1 "
                          f"no DTS, found {n} (no duplicado sem "
                          "status = okay implicito, fail closed)")
    # Reabrir label do fragmento (&dsi0 { ... }) fica fora do corpo
    # auditado abaixo: filho novo sem status (okay implicito, ex.
    # simple-panel) ou prop de provider escapava das checagens do
    # bloco. Reabertura legitima segue livre, mas auditada: sem
    # compatible novo nem prop proibida/sufixo de provider dentro.
    for label in ("dsi0", "rodin_42_02_0a_dsc_vdo",
                  "rodin_36_02_0b_dsc_vdo", "panel_in1", "panel_in2",
                  "dsi_out", "dsi_out2"):
        for m in re.finditer(r"&" + label + r"\s*\{", text):
            depth, body = 1, None
            for i in range(m.end(), len(text)):
                if text[i] == "{":
                    depth += 1
                elif text[i] == "}":
                    depth -= 1
                    if depth == 0:
                        body = text[m.end():i]
                        break
            if body is None:
                errors.append(f"&{label} {{ sem fechamento "
                              "(fail closed)")
                continue
            if re.search(r"(?<![\w-])compatible\s*=", body):
                errors.append(f"&{label} {{ com compatible fora do "
                              "bloco auditado (no extra sem status "
                              "= okay implicito, fail closed)")
            for name in FORBIDDEN_PROPS:
                if prop(body, name) is not None:
                    errors.append(f"&{label} {{ com prop proibida "
                                  f"{name!r} (0119-0122 blocked)")
            for pm in re.finditer(r"([\w-]+)\s*=", body):
                if pm.group(1).endswith(FORBIDDEN_SUFFIXES):
                    errors.append(f"&{label} {{ com prop proibida "
                                  f"{pm.group(1)!r} "
                                  "(0119-0122 blocked)")
    count, uart0 = find_block(text, r"&uart0")
    if count != 1 or uart0 is None:
        errors.append(f"&uart0 block: want exactly 1, found {count}")
    elif prop(uart0, "status") != '"okay"':
        errors.append('&uart0 status is not "okay"')

    # dsi0 controller node, exactly once, disabled, self-contained facts.
    count, dsi = find_block(text, r"dsi0:\s*dsi@1420a000")
    if count != 1 or dsi is None:
        errors.append(f"dsi0: dsi@1420a000 block: want exactly 1, "
                      f"found {count}")
        return errors  # nothing below is checkable; fail closed
    if prop(dsi, "compatible") != '"mediatek,mt6899-dsi"':
        errors.append("dsi0 compatible != mediatek,mt6899-dsi")
    if prop(dsi, "reg") != "<0 0x1420a000 0 0x1000>":
        errors.append("dsi0 reg != <0 0x1420a000 0 0x1000>")
    if prop(dsi, "interrupts") != "<GIC_SPI 488 IRQ_TYPE_LEVEL_HIGH>":
        errors.append("dsi0 interrupts != <GIC_SPI 488 IRQ_TYPE_LEVEL_HIGH>")
    if prop(dsi, "status") != '"disabled"':
        errors.append('dsi0 status is not "disabled"')
    if prop(dsi, "#address-cells") != "<1>" or \
            prop(dsi, "#size-cells") != "<0>":
        errors.append("dsi0 #address-cells/#size-cells != <1>/<0>")

    # Filho extra dentro do dsi0 sem status e okay implicito:
    # compatible fora dos 3 pinados (ex. simple-panel/panel-dsi)
    # ligaria outro driver de painel com o fragmento "disabled".
    # Forma nao-parseavel (lista/macro) some da lista e tambem falha.
    dsi_compats = re.findall(r'compatible\s*=\s*"([^"]*)"\s*;', dsi)
    if sorted(dsi_compats) != sorted(PINNED_COMPATIBLES):
        errors.append(f"dsi0 compatibles != pinados "
                      f"{sorted(PINNED_COMPATIBLES)}, "
                      f"found {sorted(dsi_compats)} "
                      "(no extra sem status = okay implicito)")
    # 0121 retarget pins: exact value, exactly once (comments stripped).
    for name, want in PINNED_PROPS.items():
        hits = re.findall(r"(?<![\w-])" + re.escape(name) +
                          r"\s*=\s*([^;]+);", dsi)
        got = " ".join(hits[0].split()) if len(hits) == 1 else None
        if got != want:
            errors.append(f"dsi0 {name} != pin 0121 {want!r} "
                          f"(found {len(hits)}x {got!r})")
    # No other live provider phandles inside the fragment.
    for name in FORBIDDEN_PROPS:
        if prop(dsi, name) is not None:
            errors.append(f"dsi0 block has forbidden live property {name!r} "
                          "(0119-0122 blocked; keep in comment)")
    for m in re.finditer(r"([\w-]+)\s*=", dsi):
        if m.group(1).endswith(FORBIDDEN_SUFFIXES):
            errors.append(f"dsi0 block has forbidden live property "
                          f"{m.group(1)!r} (0119-0122 blocked)")

    # The two O10 DSC panel candidates, disabled, reciprocal endpoints.
    panels = [
        (r"rodin_42_02_0a_dsc_vdo:\s*panel1@0",
         '"o10_42_02_0a_dsc_vdo,lcm"', "<0>", "panel_in1", "dsi_out"),
        (r"rodin_36_02_0b_dsc_vdo:\s*panel2@1",
         '"o10_36_02_0b_dsc_vdo,lcm"', "<1>", "panel_in2", "dsi_out2"),
    ]
    for header, compat, reg, ep_label, remote in panels:
        count, panel = find_block(dsi, header)
        name = header.split(":")[-1].strip()
        if count != 1 or panel is None:
            errors.append(f"{name} block inside dsi0: want exactly 1, "
                          f"found {count}")
            continue
        if prop(panel, "compatible") != compat:
            errors.append(f"{name} compatible != {compat}")
        if prop(panel, "reg") != reg:
            errors.append(f"{name} reg != {reg}")
        if prop(panel, "gate-ic") != "<4831>":
            errors.append(f"{name} gate-ic != <4831>")
        if prop(panel, "status") != '"disabled"':
            errors.append(f'{name} status is not "disabled"')
        count, ep = find_block(panel, ep_label + r":\s*endpoint")
        if count != 1 or ep is None:
            errors.append(f"{ep_label} endpoint in {name}: want 1, "
                          f"found {count}")
        elif prop(ep, "remote-endpoint") != f"<&{remote}>":
            errors.append(f"{ep_label} remote-endpoint != <&{remote}>")

    # DSI-side ports/endpoints pointing back at the panels.
    for port_reg, ep_label, remote in (("<0>", "dsi_out", "panel_in1"),
                                       ("<1>", "dsi_out2", "panel_in2")):
        count, ep = find_block(dsi, ep_label + r":\s*endpoint")
        if count != 1 or ep is None:
            errors.append(f"{ep_label} endpoint in dsi0 ports: want 1, "
                          f"found {count}")
        elif prop(ep, "remote-endpoint") != f"<&{remote}>":
            errors.append(f"{ep_label} remote-endpoint != <&{remote}>")
    if len(re.findall(r"port@\d+\s*\{", dsi)) != 2:
        errors.append("dsi0 ports: want exactly port@0 and port@1")

    # Exactly the 3 disabled statuses (dsi0 + panel1 + panel2),
    # nenhuma outra atribuicao: duplicado (ok/okay/disabled
    # extra) muda a lista e falha, sem depender de contagem
    # separada por valor.
    dsi_statuses = re.findall(r'status\s*=\s*"([^"]*)"\s*;', dsi)
    if dsi_statuses != ["disabled"] * 3:
        errors.append(f"dsi0 block: want exatamente 3 status "
                      f"disabled (dsi0/panel1/panel2), "
                      f"found {dsi_statuses}")

    # Labels unique across the whole board DTS (no duplicate fragment).
    for label in ("dsi0", "rodin_42_02_0a_dsc_vdo",
                  "rodin_36_02_0b_dsc_vdo", "panel_in1", "panel_in2",
                  "dsi_out", "dsi_out2"):
        n = len(re.findall(r"(?<![\w-])" + label + r"\s*:", text))
        if n != 1:
            errors.append(f"label {label}: want exactly 1, found {n}")

    return errors


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else Path(DEFAULT)
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"FAIL-CLOSED: cannot read {path}: {exc}", file=sys.stderr)
        return 2
    errors = check_text(raw)
    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1
    print(f"PASS: {path}: dsi0/panel1/panel2 disabled, "
          "exactly 1 okay (uart0), O10 endpoints reciprocal")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
