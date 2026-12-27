#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: MT6368 IRQ shape (rodin/MT6899, Linux 7.3).

NAO-FLASHABLE / HW=0.  Lane 13 original (base 2cab468, pre-lane-11)
locked the omission of the vendor 1-cell ``interrupts = <5>``.
Lane 11 then landed on main (033dbd7) the complete migration:
&spmi is a 3-cell interrupt-controller {USID, peripheral, flags},
MT6368 carries ``interrupt-parent = <&spmi>; interrupts = <5 0 4>;``
and MT6363 the sibling ``<4 0 4>``, everything disabled.  This
adapted checker locks THAT shape: it rejects the vendor 1-cell
form returning, either half of the migration being reverted alone
(spmi controller without the 3-cell specifiers or vice versa),
any node flipping to okay, always-on rails, and consumers routing
through &mt6368 before a driver is ported.

Usage: check-rodin-mt6368-irq.py [mediatek-dts-dir]
Exit: 0 PASS, 1 FAIL, 2 usage/IO error.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT = (HERE.parent / "arch" / "arm64" / "boot" / "dts"
           / "mediatek")


def strip_comments(text):
    return re.sub(r"//[^\n]*", "",
                  re.sub(r"/\*.*?\*/", "", text, flags=re.S))


def node_body(text, header_re):
    """Brace-matched body of the first node matching header_re."""
    m = re.search(header_re + r"\s*\{", text)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1] if depth == 0 else None


def header_props(body):
    """Props before the first child node (regulators { ... })."""
    return body.split("{", 1)[0] if body is not None else ""


def check(dtsdir):
    errs = []

    def fail(msg):
        errs.append(msg)

    files = {p.name: strip_comments(p.read_text())
             for p in sorted(dtsdir.glob("mt6899*.dts*"))}
    for need in ("mt6899.dtsi", "mt6899-rodin.dts",
                 "mt6899-mt6363.dtsi"):
        if need not in files:
            fail(f"missing {need}")
    if errs:
        return errs
    soc, board = files["mt6899.dtsi"], files["mt6899-rodin.dts"]
    allt = "\n".join(files.values())

    # No bare 1-cell specifier anywhere (the original defect).
    for name, text in files.items():
        for m in re.finditer(r"interrupts\s*=\s*<(\d+)>", text):
            fail(f"{name}: 1-cell interrupts = <{m.group(1)}> "
                 "malformed under 3-cell parent")

    spmi = node_body(soc, r"spmi:\s*spmi@1cc04000")
    if spmi is None:
        fail("spmi@1cc04000 node not found")
        return errs
    sp = header_props(spmi)
    if 'status = "disabled"' not in sp:
        fail("spmi must stay disabled")
    if "interrupt-controller;" not in sp:
        fail("spmi must be interrupt-controller (lane 11 parent); "
             "reverting it alone orphans <5 0 4>/<4 0 4> under GIC")
    if "#interrupt-cells = <3>;" not in sp:
        fail("spmi #interrupt-cells = <3> required "
             "{USID, peripheral, flags}")
    if re.search(r"\binterrupts(-extended)?\s*=", sp):
        fail("spmi must carry no interrupts/interrupts-extended "
             "(&pio 253/255 routing omitted, pio not ported)")

    mt = node_body(soc, r"mt6368:\s*second-pmic@5")
    if mt is None:
        fail("mt6368: second-pmic@5 node not found")
        return errs
    if len(re.findall(r"second-pmic@5\s*\{", allt)) != 1:
        fail("second-pmic@5 must be defined exactly once")
    hp = header_props(mt)
    for pat, what in [
            (r'compatible = "mediatek,mt6368";', "compatible"),
            (r"reg = <0x5 0>;", "reg USID 5"),
            (r"interrupt-parent = <&spmi>;", "interrupt-parent &spmi"),
            (r"interrupts = <5 0 4>;", "interrupts <5 0 4>"),
            (r"interrupt-controller;", "own interrupt-controller"),
            (r"#interrupt-cells = <3>;", "#interrupt-cells = <3> (binding const 3)"),
            (r'status = "disabled";', "status disabled")]:
        if not re.search(pat, hp):
            fail(f"mt6368 header missing {what} ({pat})")
    if len(re.findall(r"interrupts\s*=", hp)) != 1:
        fail("mt6368 must carry exactly one interrupts specifier")
    if "regulator-always-on" in mt or "regulator-boot-on" in mt:
        fail("mt6368 regulator-always-on/boot-on forbidden "
             "(no driver, rails must never power)")
    if re.search(r"interrupt-parent\s*=\s*<&mt6368>", allt):
        fail("no consumer may route interrupt-parent = <&mt6368> "
             "before the MT6368 IRQ driver is ported")

    # Sibling MT6363: same 3-cell shape, together or not at all.
    sib = node_body(files["mt6899-mt6363.dtsi"],
                    r"mt6363:\s*main-pmic@4")
    if sib is None:
        fail("mt6363: main-pmic@4 node not found")
    else:
        shp = header_props(sib)
        for pat, what in [
                (r"interrupt-parent = <&spmi>;",
                 "mt6363 interrupt-parent &spmi"),
                (r"interrupts = <4 0 4>;", "mt6363 interrupts <4 0 4>"),
                (r"#interrupt-cells = <3>;",
                 "mt6363 #interrupt-cells = <3> (binding const 3)"),
                (r'status = "disabled";', "mt6363 status disabled")]:
            if not re.search(pat, shp):
                fail(f"sibling missing {what} ({pat})")

    # Board overrides: disabled-only.
    for label in ("spmi", "mt6368"):
        body = node_body(board, r"&" + label + r"(?![\w-])")
        if body is None:
            fail(f"board &{label} override missing")
        elif body.strip() != 'status = "disabled";':
            fail(f"board &{label} override must be disabled-only, "
                 f"got: {body.strip()!r}")
    return errs


def main(argv):
    dtsdir = Path(argv[1]) if len(argv) > 1 else DEFAULT
    if not dtsdir.is_dir():
        print(f"FAIL mt6368-irq: no such dir {dtsdir}")
        return 2
    errs = check(dtsdir)
    for e in errs:
        print(f"FAIL mt6368-irq: {e}")
    if errs:
        return 1
    print("PASS mt6368-irq: spmi 3-cell parent, mt6368 <5 0 4> + "
          "mt6363 <4 0 4>, all disabled, no 1-cell, no consumer")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
