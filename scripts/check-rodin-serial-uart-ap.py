#!/usr/bin/env python3
"""Fail-closed AP serial/UART checker for rodin (MT6899), 7.3.

NAO-FLASHABLE, HW=0: offline source validation only; authorises no
flash, reboot, slot switch or UFS write.

Scope (lane06 reposicao-1742): the four AP UART nodes themselves and
the 8250 defconfig pins.  Deliberately NOT re-checked here (dedupe):
  - chosen/stdout-path/bootargs earlycon+console and serial aliases:
    scripts/check-rodin-aliases-chosen.py owns them exactly.
  - BT/connsys UART (BT_MTKUART/HCIUART): bt-uart lane 1655-08 and
    scripts/check-rodin-bt-ext-disabled.py own them.
Gap this closes: no checker pinned reg/SPI/clock/uart-line/compatible
of uart0..uart3 (uart-line occurred only in the DTSI), so a swapped
SPI, a "bus" clock or dmas= referencing unported providers
(pericfg_ao_clk / mt6985-uart-dma, see mt6899.dtsi header) would
defer/kill the only console silently, and CONFIG_SERIAL_8250_MT6577
could drop to =m/off without any gate noticing.  Note the real
compatible is mediatek,mt6577-uart (8250_mtk OF_EARLYCON_DECLARE);
mediatek,mt6899-uart does not exist and must never be invented here.

Rules (all fail-closed; missing/unparseable input is a failure):
  S1  mt6899.dtsi has exactly uart0..uart3: serial@1100{1..4}000,
      compatible exactly "mediatek,mt6577-uart", reg <0 base 0 0x1000>,
      interrupts <GIC_SPI 761+i IRQ_TYPE_LEVEL_HIGH>, clocks exactly
      <&clk26m>, clock-names exactly "baud" (no vendor "bus" clock),
      uart-line <i>, status "disabled", and no other property
      (no dmas/pinctrl-*/resets/power-domains until providers land).
  S2  No other mediatek DTS/DTSI defines serial@, mt6577-uart,
      mt6899-uart or an &uartN override; the board has exactly one
      &uartN override each, body only status (uart0 okay, rest
      disabled), so no board edit can smuggle clocks/dmas in.  The
      board (and SoC file) also may not smuggle a serial@ node /
      mt6577-uart compatible, an &uartN with N>3, or a path override
      &{/.../serial@...} past the &uartN checks (lane B01: those
      three mutants were accepted before this rule; C01: whitespace
      after & (& uart1), an extra mt6577-uart node without serial@
      in the SoC file and generic 8250/UART compatibles in the
      board are likewise rejected).  Lane10 vigia-1833: an overlay
      fragment (fragment@/__overlay__/target = <&uartN>) in the SoC,
      board or any other mediatek DTS/DTSI, and any generic UART
      compatible (uart/16550/8250/pl011 in any string of a
      compatible list) outside the SoC allowlist -- exactly the
      four mediatek,mt6577-uart plus at most one disabled
      mediatek,mt6985-uart-dma (APDMA) -- are likewise rejected;
      all six mutants were accepted before this rule.
  S3  rodin_defconfig pins, each exactly once: SERIAL_8250=y,
      SERIAL_8250_CONSOLE=y, SERIAL_8250_MT6577=y (built-in, the
      earlycon/console driver), SERIAL_OF_PLATFORM=y,
      SERIAL_8250_NR_UARTS=32, SERIAL_8250_RUNTIME_UARTS=0 and
      MTK_UART_APDMA not set (APDMA provider not ported).

Usage: check-rodin-serial-uart-ap.py [--root DIR]  (default: repo root
two levels above this script).  Exit 0 pass, 1 violations, 2 IO error.
"""

import argparse
import re
import sys
from pathlib import Path

DTS_DIR = "arch/arm64/boot/dts/mediatek"
SOC = "mt6899.dtsi"
BOARD = "mt6899-rodin.dts"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
PROPS = {"compatible", "reg", "interrupts", "clocks", "clock-names",
         "uart-line", "status"}
PINS = {
    "CONFIG_SERIAL_8250": "y",
    "CONFIG_SERIAL_8250_CONSOLE": "y",
    "CONFIG_SERIAL_8250_MT6577": "y",
    "CONFIG_SERIAL_OF_PLATFORM": "y",
    "CONFIG_SERIAL_8250_NR_UARTS": "32",
    "CONFIG_SERIAL_8250_RUNTIME_UARTS": "0",
    "CONFIG_MTK_UART_APDMA": None,  # must be "is not set"
}


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def blocks(text, pattern):
    """Bodies of every block whose header matches pattern (brace-matched)."""
    out = []
    for m in re.finditer(pattern, text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        if depth:
            raise ValueError("unbalanced braces after %r" % m.group(0))
        out.append((m, text[m.end():i - 1]))
    return out


def norm(body):
    return re.sub(r"\s+", " ", body).strip()


def audit(soc_raw, board_raw, others, defconfig_raw):
    bad = []
    soc, board = strip_comments(soc_raw), strip_comments(board_raw)

    # S1: exact AP UART nodes in the SoC layer.
    found = blocks(soc, r"(?<![\w-])(uart\d+)\s*:\s*serial@([0-9a-fA-F]+)\s*\{")
    if [m.group(1) for m, _ in found] != ["uart%d" % i for i in range(4)]:
        bad.append("%s: uart labels %r, want exactly uart0..uart3"
                   % (SOC, [m.group(1) for m, _ in found]))
    if len(re.findall(r"serial@", soc)) != 4:
        bad.append("%s: %d serial@ nodes, want exactly 4"
                   % (SOC, len(re.findall(r"serial@", soc))))
    for i, (m, body) in enumerate(found[:4]):
        base = 0x11001000 + i * 0x1000
        want = {
            "compatible": 'compatible = "mediatek,mt6577-uart";',
            "reg": "reg = <0 0x%x 0 0x1000>;" % base,
            "interrupts": "interrupts = <GIC_SPI %d IRQ_TYPE_LEVEL_HIGH>;"
                          % (761 + i),
            "clocks": "clocks = <&clk26m>;",
            "clock-names": 'clock-names = "baud";',
            "uart-line": "uart-line = <%d>;" % i,
            "status": 'status = "disabled";',
        }
        if int(m.group(2), 16) != base:
            bad.append("uart%d unit-address %s, want %x" % (i, m.group(2), base))
        props = re.findall(r"(?<![\w-])([\w-]+)\s*=", body)
        if set(props) != PROPS or len(props) != len(PROPS):
            bad.append("uart%d properties %r, want exactly %r"
                       % (i, props, sorted(PROPS)))
        flat = norm(body)
        for prop, stmt in sorted(want.items()):
            if stmt not in flat:
                bad.append("uart%d: want %r in %r" % (i, stmt, flat))
    if soc.count("mt6577-uart") != 4:
        bad.append("%s: %d mt6577-uart compatibles, want exactly 4 "
                   "(extra UART node without serial@?)" % (SOC, soc.count("mt6577-uart")))
    for token in ("ns16550", "ns8250"):
        if token in soc or token in board:
            bad.append("generic 8250 compatible %r present; only "
                       "mediatek,mt6577-uart in %s" % (token, SOC))
    if re.search(r'compatible\s*=\s*"[^"]*uart', board):
        bad.append("%s: UART compatible in board; AP UARTs live only "
                   "in %s" % (BOARD, SOC))
    if "mt6899-uart" in soc or "mt6899-uart" in board:
        bad.append("invented compatible mediatek,mt6899-uart present; "
                   "real binding is mediatek,mt6577-uart")

    # S2c (lane10 vigia-1833): overlay fragments and generic UART
    # compatibles anywhere in the mediatek DTS set.  A fragment
    # targeting &uart1 carries no serial@/&uartN{ token, and a
    # snps,dw-apb-uart / arm,pl011 node at the uart1 MMIO in an
    # included .dtsi (or the board/SoC) is an extra enabled UART
    # the serial@ checks never see.
    def uart_compatibles(text):
        out = []
        for stmt in re.findall(r"compatible\s*=\s*([^;]+);", text):
            out += [c for c in re.findall(r'"([^"]+)"', stmt)
                    if re.search(r"uart|16550|8250|pl011", c)]
        return out

    soc_compat = uart_compatibles(soc)
    if (soc_compat.count("mediatek,mt6577-uart") != 4
            or soc_compat.count("mediatek,mt6985-uart-dma") > 1
            or set(soc_compat) - {"mediatek,mt6577-uart",
                                  "mediatek,mt6985-uart-dma"}):
        bad.append("%s: UART compatibles %r, want exactly 4x "
                   "mediatek,mt6577-uart plus at most 1x disabled "
                   "mediatek,mt6985-uart-dma" % (SOC, soc_compat))
    named = [(SOC, soc), (BOARD, board)] + [
        (fname, strip_comments(raw))
        for fname, raw in sorted(others.items())]
    for fname, text in named:
        if fname != SOC and uart_compatibles(text):
            bad.append("%s: generic UART compatible(s) %r; AP UARTs "
                       "live only in %s" % (fname,
                                            uart_compatibles(text), SOC))
        if (re.search(r"fragment@|__overlay__", text)
                or re.search(r"target\s*=\s*<\s*&\s*uart\d+\s*>", text)):
            bad.append("%s: overlay fragment targeting a UART; base "
                       "DTS has no fragments, only the pinned &uartN "
                       "status override in %s" % (fname, BOARD))

    # S2: nothing serial elsewhere; board overrides are status-only.
    for fname, raw in sorted(others.items()):
        text = strip_comments(raw)
        for token in ("serial@", "mt6577-uart", "mt6899-uart"):
            if token in text:
                bad.append("%s: contains %r; AP UARTs live only in %s"
                           % (fname, token, SOC))
        if re.search(r"&\s*uart\d+\s*\{", text):
            bad.append("%s: &uartN override outside board %s" % (fname, BOARD))
    # S2b (B01): board/SoC smuggling past the &uartN status checks.
    # Comments are already stripped, so header mentions do not trip.
    for token in ("serial@", "mt6577-uart"):
        if token in board:
            bad.append("%s: contains %r; AP UARTs live only in %s, "
                       "board may only override &uart0..3 status"
                       % (BOARD, token, SOC))
    for fname, text in ((SOC, soc), (BOARD, board)):
        if re.search(r"&\s*\{[^}]*serial@", text):
            bad.append("%s: path override of a serial@ node; "
                       "use the pinned &uartN status override" % fname)
    extra = [n for n in re.findall(r"&\s*uart(\d+)\s*\{", board)
             if int(n) > 3]
    if extra:
        bad.append("%s: &uart%s override(s); only uart0..uart3 exist"
                   % (BOARD, ", &uart".join(extra)))
    if re.search(r"&\s*uart\d+\s*\{", soc):
        bad.append("%s: &uartN override in SoC file; status is pinned "
                   "disabled in the node and only the board overrides"
                   % SOC)
    for i in range(4):
        want = "okay" if i == 0 else "disabled"
        ov = blocks(board, r"&\s*uart%d\s*\{" % i)
        if len(ov) != 1 or norm(ov[0][1]) != 'status = "%s";' % want:
            bad.append("%s: &uart%d override %r, want exactly "
                       'status = "%s";' % (BOARD, i,
                                           [norm(b) for _, b in ov], want))

    # S3: defconfig pins, exactly once each.
    for name, want in sorted(PINS.items()):
        hits = re.findall(r"^(?:# )?%s(?:=(\S+)| is not set)$" % name,
                          defconfig_raw, flags=re.M)
        got = hits[0] if len(hits) == 1 and hits[0] else None
        if len(hits) != 1 or got != want:
            bad.append("%s: %s x%d value %r, want exactly %r"
                       % (DEFCONFIG, name, len(hits), got, want))
    return bad


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    root = Path(args.root)
    try:
        dts = root / DTS_DIR
        soc = (dts / SOC).read_text()
        board = (dts / BOARD).read_text()
        others = {p.name: p.read_text() for p in sorted(dts.iterdir())
                  if p.suffix in (".dts", ".dtsi")
                  and p.name not in (SOC, BOARD)}
        defconfig = (root / DEFCONFIG).read_text()
        if not soc.strip() or not board.strip() or not defconfig.strip():
            raise ValueError("empty input file (truncated tree?)")
    except (OSError, ValueError) as exc:
        print("FAIL serial-uart-ap: cannot read inputs: %s" % exc)
        return 2
    bad = audit(soc, board, others, defconfig)
    for line in bad:
        print("FAIL serial-uart-ap: " + line)
    if bad:
        return 1
    print("PASS serial-uart-ap: uart0..3 mt6577-uart reg/SPI761-764/"
          "baud-only/uart-line exact, board status-only (uart0 okay), "
          "8250+MT6577 built-in, APDMA off")
    return 0


if __name__ == "__main__":
    sys.exit(main())
