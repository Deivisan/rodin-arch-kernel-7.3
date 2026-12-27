#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed guard: EINT debounce/trigger/wakeup consumers (MT6899).

NAO-FLASHABLE, HW=0/190. New angle vs eint-sparse/pinconf/gpio-ranges
and vs scripts/check_rodin_interrupts.py (GIC specifiers, matrix,
PCIe IRQ145 gap): that checker strips comments, so the vendor EINT
consumer trigger records that live ONLY in comments are unguarded,
and no checker forbids a real wakeup-source.

Pinned vendor records (comments, never real properties yet):
  touch INT   GPIO9   interrupts=<9 0x2008>   (goodix+focaltech)
  panel ESD   GPIO122 mi,esd-err-irq-gpio=<&pio 122 0x2002>
  fingerprint GPIO8   edge rising, xiaomi,gpio_irq=<&pio 8 0>
Low nibble reads as IRQ_TYPE (8=LEVEL_LOW, 2=EDGE_FALLING,
1=EDGE_RISING implied) but bit 0x2000 semantics are UNRESOLVED in
this tree: if it meant debounce-enable, GPIO122 (debounce=0 in
mediatek,pins, ids>=35) would contradict it, while GPIO9
(debounce=1) would not. Do not promote any record to a real
interrupts/interrupt-parent/wakeup-source property, and do not
"fix" goodix,irq-flags=<2> (vendor verbatim, diverges from the
0x2008 low nibble) until vendor semantics are re-read and the
EINT driver + storm root-cause + explicit OK land together.

Rules: (1) no real wakeup-source / interrupt-parent=<&pio> /
interrupts-extended in mediatek DTS; (2) the three comment records
above present verbatim exactly as pinned, pins present in the
mediatek,pins matrix with debounce bits 9->1, 122->0, 8->1;
(3) goodix,irq-flags=<2> pinned; (4) eint + pio stay disabled and
mediatek,eint phandle stays absent from pio.
Usage: check-rodin-eint-debounce-trigger.py [repo-root]
Exit 0 PASS, 1 FAIL, 2 usage/IO.
"""
import re
import sys
from pathlib import Path

DTS = "arch/arm64/boot/dts/mediatek"
RECORDS = [  # (file, verbatim needle, pin, debounce-bit)
    ("mt6899-touch-goodix.dtsi", "interrupts = <9 0x2008>", 9, 1),
    ("mt6899-touch-goodix.dtsi", "goodix,irq-gpio   = <&pio 9 0x2008>", 9, 1),
    ("mt6899-touch-focaltech.dtsi", "focaltech,irq-gpio   = <&pio 9 0x2008>", 9, 1),
    ("mt6899-rodin.dts", "mi,esd-err-irq-gpio = <&pio 122 0x2002>", 122, 0),
    ("mt6899-fingerprint.dtsi", "xiaomi,gpio_irq = <&pio 8 0>", 8, 1),
    ("mt6899-fingerprint.dtsi", "IRQ is GPIO8 (EINT, edge rising", 8, 1),
]


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"),
                  text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def check(files):
    fails = []

    # Rule 1: nothing real may arm EINT wake/trigger routing.
    for name, text in files.items():
        real = strip_comments(text)
        for pat, what in [(r"\bwakeup-source\s*;", "wakeup-source"),
                          (r"interrupt-parent\s*=\s*<&pio>", "interrupt-parent=<&pio>"),
                          (r"\binterrupts-extended\s*=", "interrupts-extended"),
                          (r"\bmediatek,eint\s*=", "mediatek,eint phandle")]:
            if re.search(pat, real):
                fails.append(f"{name}: real {what} present (EINT not ported)")

    # Rule 2: comment records pinned verbatim + matrix debounce bits.
    matrix = {}
    eint = files.get("mt6899-gpio-eint.dtsi", "")
    m = re.search(r"mediatek,pins\s*=\s*(.*?);", strip_comments(eint), re.S)
    if not m:
        fails.append("mt6899-gpio-eint.dtsi: mediatek,pins not found")
    else:
        for pin, _inst, _idx, deb in re.findall(
                r"<(\d+)\s+(\d+)\s+(\d+)\s+(\d+)>", m.group(1)):
            matrix[int(pin)] = int(deb)
    for fname, needle, pin, deb in RECORDS:
        if needle not in files.get(fname, ""):
            fails.append(f"{fname}: vendor record drifted/missing: {needle!r}")
        if matrix.get(pin) != deb:
            fails.append(f"pin {pin}: matrix debounce={matrix.get(pin)} != pinned {deb}")

    # Rule 3: vendor irq-flags divergence stays pinned, not "fixed".
    if "goodix,irq-flags = <2>;" not in strip_comments(
            files.get("mt6899-touch-goodix.dtsi", "")):
        fails.append("mt6899-touch-goodix.dtsi: goodix,irq-flags=<2> drifted")

    # Rule 4: providers stay disabled.
    if 'status = "disabled";' not in strip_comments(eint):
        fails.append("mt6899-gpio-eint.dtsi: eint not disabled")
    pio = re.search(r"pio:\s*pinctrl@10005000\s*\{(.*?)\n\t\t\};",
                    strip_comments(files.get("mt6899.dtsi", "")), re.S)
    if not pio or 'status = "disabled";' not in pio.group(1):
        fails.append("mt6899.dtsi: pio node missing or not disabled")

    return fails


def main(argv):
    args = [a for a in argv[1:] if a != "--mutante"]
    mutante = "--mutante" in argv[1:]
    if len(args) > 1:
        print(__doc__)
        return 2
    root = Path(args[0]) if args else Path(__file__).resolve().parent.parent
    dts_dir = root / DTS
    if not dts_dir.is_dir():
        print(f"FAIL: no DTS dir {dts_dir}", file=sys.stderr)
        return 2
    files = {p.name: p.read_text(errors="replace")
             for p in sorted(dts_dir.glob("mt6899*.dts*"))}
    if not files:
        print("FAIL: no mt6899 DTS files", file=sys.stderr)
        return 2
    if mutante:  # in-memory: real wakeup-source + trigger drift
        t = files["mt6899-touch-goodix.dtsi"]
        t = t.replace("interrupts = <9 0x2008>", "interrupts = <9 0x2002>")
        t = t.replace('status = "disabled";',
                      'wakeup-source;\n\t\tstatus = "disabled";', 1)
        files["mt6899-touch-goodix.dtsi"] = t
    fails = check(files)
    if mutante:
        for f in fails:
            print(f"FAIL(mutante): {f}")
        ok = any("wakeup-source" in f for f in fails) and len(fails) >= 2
        print(f"mutante {'PASS (checker rejeitou)' if ok else 'FAIL (checker aceitou)'}")
        return 0 if ok else 1
    if fails:
        for f in fails:
            print(f"FAIL: {f}")
        return 1
    print("PASS: eint debounce/trigger/wakeup guard "
          f"({len(RECORDS)} vendor records pinned, no real wakeup-source/"
          "pio-parent, eint+pio disabled) NAO-FLASHABLE HW=0/190")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
