#!/usr/bin/env python3
"""Lane22: CCCI probe provider-gate order audit (rodin MT6899, 7.3).

Usage: check-rodin-modem-ccci-probe-gate.py [tree-root]
NAO-FLASHABLE, HW=0: offline/source-level only; authorises no
boot, IPC, firmware load, flash, reboot or UFS write.

The skeleton probe must refuse to bind BEFORE any hardware
access, and the refusal must be structural, not incidental:
 - mtk_ccci_gate_providers() exists and checks, in order,
   of_device_is_available() (disabled node) and the presence
   of the "clocks" and "power-domains" provider properties
   (both deliberately absent from the disabled-only binding,
   so the gate always refuses today), returning -ENODEV;
 - probe() calls the gate and returns its error before doing
   anything else;
 - every return in the driver is whitelisted by exact form
   and sequence (-ENODEV x3 in the gate, ret, -ENODEV): a
   conditional `return (0);` after the gate (caca-1253
   bypass) binds the skeleton and must FAIL, as must any
   other success spelling (0x0, +0, (0), bare return);
 - no MMIO/IRQ/DMA token (ioremap, request_irq, writel,
   readl, dma_*, ...) appears anywhere in the driver, before
   or after the gate: the skeleton has no hardware path at
   all, so a writel moved ahead of the gate (the mutant this
   checker exists to catch) fails with its line number.
"""
import re
import sys
from pathlib import Path

DRIVER = "drivers/misc/mediatek/ccci/mtk-ccci-mt6899.c"
MMIO_TOKENS = (
    "ioremap", "request_irq", "devm_request_irq", "writel",
    "readl", "writeb", "readb", "dma_alloc", "dma_map",
    "clk_prepare", "clk_enable", "regulator_enable",
    "request_firmware", "mbox_", "rpmsg",
)


def strip_comments(text):
    """Blank comments, preserving line numbers."""
    def blank(m):
        return "".join("\n" if c == "\n" else " " for c in m.group(0))
    text = re.sub(r"/\*.*?\*/", blank, text, flags=re.S)
    return re.sub(r"//[^\n]*", blank, text)


def func_body(lines, name):
    """(start_line, end_line) 1-based of a top-level function."""
    start = None
    depth = 0
    for i, line in enumerate(lines, 1):
        if start is None:
            if re.search(rf"\b{name}\s*\(", line) and ";" not in line:
                start = i
            continue
        depth += line.count("{") - line.count("}")
        if depth == 0 and "}" in line:
            return start, i
    return (start, len(lines)) if start else (None, None)


def audit(text):
    """Return list of error strings (empty = PASS)."""
    err = []
    lines = strip_comments(text).splitlines()

    for i, line in enumerate(lines, 1):
        for tok in MMIO_TOKENS:
            if re.search(rf"\b{re.escape(tok)}", line):
                err.append(
                    f"driver:{i}: hardware token {tok!r} in "
                    f"skeleton (gate must precede any MMIO/IRQ; "
                    f"skeleton allows none): {line.strip()!r}")

    g0, g1 = func_body(lines, "mtk_ccci_gate_providers")
    if g0 is None:
        err.append("driver: mtk_ccci_gate_providers() ausente")
        gate = ""
    else:
        gate = "\n".join(lines[g0 - 1:g1])
        for needle, what in (
                ("of_device_is_available", "no disabled"),
                ('of_property_present', "provider property"),
                ('"clocks"', "clocks provider"),
                ('"power-domains"', "power-domains provider"),
                ("return -ENODEV", "recusa -ENODEV")):
            if needle not in gate:
                err.append(
                    f"driver:{g0}: gate sem {what} ({needle})")

    # Whitelist exata de returns (sequencia do driver real):
    # presenca de "return ret"/"return -ENODEV" no tail nao
    # basta -- um `return (0);` condicional apos o gate
    # bindava o skeleton com o gate intacto (caca-1253).
    code = "\n".join(lines)
    returns = [re.sub(r"\s+", "", e)
               for e in re.findall(r"\breturn\b([^;]*);", code)]
    want = ["-ENODEV", "-ENODEV", "-ENODEV", "ret", "-ENODEV"]
    if returns != want:
        err.append(
            f"driver: returns {returns} != whitelist {want} "
            "(bind possivel apos o gate)")
    if len(re.findall(r"\bret\b", code)) != 3:
        err.append(
            "driver: ret fora da forma exata (init do gate + "
            "if (ret) return ret; ret=0 bindaria)")

    p0, p1 = func_body(lines, "mtk_ccci_mt6899_probe")
    if p0 is None:
        err.append("driver: probe ausente")
        return err
    call = None
    for i in range(p0, p1 + 1):
        if "mtk_ccci_gate_providers(" in lines[i - 1]:
            call = i
            break
    if call is None:
        err.append(
            f"driver:{p0}: probe nao chama "
            f"mtk_ccci_gate_providers() (sem gate = FAIL)")
    else:
        tail = "\n".join(lines[call - 1:p1])
        if "return ret" not in tail and "return -ENODEV" not in tail:
            err.append(
                f"driver:{call}: probe nao retorna o erro do gate")
    return err


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(".")
    path = root / DRIVER
    if not path.is_file():
        print(f"FAIL: {path} nao existe")
        return 1
    errors = audit(path.read_text())
    for e in errors:
        print(f"FAIL: {e}")
    if errors:
        return 1
    print("PASS: gate de providers antes de qualquer MMIO/IRQ "
          "(nenhum token de hardware no esqueleto)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
