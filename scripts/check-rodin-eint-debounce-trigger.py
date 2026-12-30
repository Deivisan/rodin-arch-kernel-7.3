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

Rules: (1) no real wakeup-source / interrupt-parent=<&pio> (any
spacing) / interrupts-extended in mediatek DTS, and no promotion
of the comment records below to real properties (touch
interrupts/irq-gpio, panel-ESD/fingerprint irq-gpio);
(2) the three comment records above present verbatim exactly as pinned, pins present in the
mediatek,pins matrix with debounce bits 9->1, 122->0, 8->1;
(3) goodix,irq-flags=<2> pinned; (4) eint + pio stay disabled,
including &pio/&eint/&gpio reopenings in any file (last status
assignment wins), and mediatek,eint phandle stays absent from pio.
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
# Records above are comment-only: promoting one to a real property
# (comment kept, so the verbatim needle still matches) arms EINT
# routing before the driver/storm gate.  Plain `interrupts` is
# banned only in the Goodix file, whose sole vendor IRQ is the
# GPIO9 EINT record; other files carry legitimate GIC interrupts,
# so only their EINT irq-gpio properties are banned there.
REAL_FORBIDDEN = [  # (file, pattern, property)
    ("mt6899-touch-goodix.dtsi", r"\binterrupts\s*=", "interrupts"),
    ("mt6899-touch-goodix.dtsi", r"\bgoodix,irq-gpio\s*=",
     "goodix,irq-gpio"),
    ("mt6899-touch-focaltech.dtsi", r"\bfocaltech,irq-gpio\s*=",
     "focaltech,irq-gpio"),
    ("mt6899-rodin.dts", r"\bmi,esd-err-irq-gpio\s*=",
     "mi,esd-err-irq-gpio"),
    ("mt6899-fingerprint.dtsi", r"\bxiaomi,gpio_irq\s*=",
     "xiaomi,gpio_irq"),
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
                          (r"interrupt-parent\s*=\s*<\s*&pio\s*>", "interrupt-parent=<&pio>"),
                          (r"\binterrupts-extended\s*=", "interrupts-extended"),
                          (r"\bmediatek,eint\s*=", "mediatek,eint phandle")]:
            if re.search(pat, real):
                fails.append(f"{name}: real {what} present (EINT not ported)")

    for fname, pat, what in REAL_FORBIDDEN:
        if re.search(pat, strip_comments(files.get(fname, ""))):
            fails.append(f"{fname}: real {what} present (vendor EINT "
                         "record must stay comment-only)")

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
    eint_real = strip_comments(eint)
    if eint_real.count('status = "disabled";') != 2 or \
            'status = "okay";' in eint_real:
        fails.append("mt6899-gpio-eint.dtsi: eint+gpio must both stay "
                     "disabled (exactly 2 disabled, no okay)")
    pio = re.search(r"pio:\s*pinctrl@10005000\s*\{(.*?)\n\t\t\};",
                    strip_comments(files.get("mt6899.dtsi", "")), re.S)
    if not pio or 'status = "disabled";' not in pio.group(1):
        fails.append("mt6899.dtsi: pio node missing or not disabled")

    # Reopenings decide the final status (last assignment wins in
    # dtc merge), so checking only the original blocks above is
    # fail-open: &pio is already reopened in rodin.dts/pinmux.dtsi
    # (pinmux included last) and &gpio in rodin.dts. Any direct
    # status="ok"/"okay" -- or /delete-property/ status, which
    # re-enables by default -- inside a &pio/&eint/&gpio block in
    # ANY scanned file enables the provider and must fail.
    for name, text in files.items():
        real = strip_comments(text)
        for m in re.finditer(r"&(pio|eint|gpio)\s*\{", real):
            depth, i, direct = 1, m.end(), []
            while i < len(real) and depth:
                c = real[i]
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                elif depth == 1:
                    direct.append(c)
                i += 1
            body = "".join(direct)
            if re.search(r'\bstatus\s*=\s*"ok(?:ay)?"\s*;', body) or \
                    re.search(r"/delete-property/\s*status\s*;", body):
                fails.append(f"{name}: reopened &{m.group(1)} enables "
                             "provider (status ok/okay or deleted; "
                             "must stay disabled)")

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
    if mutante:  # in-memory, 1 caso por regra; no-op = FAIL
        goodix = "mt6899-touch-goodix.dtsi"
        eint_f = "mt6899-gpio-eint.dtsi"
        casos = [  # (nome, arquivo, velho, novo, falha esperada)
            ("wakeup", goodix, 'status = "disabled";',
             'wakeup-source;\n\t\tstatus = "disabled";', "wakeup-source"),
            ("trigger-drift", goodix, "interrupts = <9 0x2008>",
             "interrupts = <9 0x2002>", "vendor record drifted"),
            ("pio-parent", goodix, 'status = "disabled";',
             'interrupt-parent = <&pio>;\n\t\tstatus = "disabled";',
             "interrupt-parent=<&pio>"),
            ("interrupts-extended", goodix, 'status = "disabled";',
             'interrupts-extended = <&pio 9 8>;\n\t\tstatus = "disabled";',
             "interrupts-extended"),
            ("eint-phandle", goodix, 'status = "disabled";',
             'mediatek,eint = <&eint>;\n\t\tstatus = "disabled";',
             "mediatek,eint phandle"),
            ("debounce-flip-pin9", eint_f, "<9 3 6 1>", "<9 3 6 0>",
             "matrix debounce=0 != pinned 1"),
            ("irq-flags-fix", goodix, "goodix,irq-flags = <2>;",
             "goodix,irq-flags = <8>;", "goodix,irq-flags=<2> drifted"),
            ("eint-enable-sozinho", eint_f, 'status = "disabled";',
             'status = "okay";', "must both stay disabled"),
            ("pio-reopen-enable", "mt6899-pinmux.dtsi",
             '&pio {\n\tstatus = "disabled";',
             '&pio {\n\tstatus = "okay";', "reopened &pio enables"),
            ("pio-parent-spaced", goodix, 'status = "disabled";',
             'interrupt-parent = < &pio >;\n\t\tstatus = "disabled";',
             "interrupt-parent=<&pio>"),
            ("promote-eint-record", goodix, 'status = "disabled";',
             'interrupts = <9 0x2008>;\n\t\t'
             'goodix,irq-gpio = <&pio 9 0x2008>;\n\t\t'
             'status = "disabled";', "real interrupts present"),
            ("gpio-reopen-enable", "mt6899-rodin.dts",
             '&gpio {\n\tstatus = "disabled";',
             '&gpio {\n\tstatus = "okay";', "reopened &gpio enables"),
        ]
        ok = True
        for nome, fname, velho, novo, esperado in casos:
            mut = dict(files)
            if velho not in mut.get(fname, ""):
                print(f"FAIL(mutante {nome}): ancora ausente em {fname}")
                ok = False
                continue
            mut[fname] = mut[fname].replace(velho, novo, 1)
            fails = check(mut)
            if any(esperado in f for f in fails):
                print(f"mutante {nome}: PASS (checker rejeitou: {esperado})")
            else:
                print(f"FAIL(mutante {nome}): checker aceitou {fails}")
                ok = False
        print(f"mutante {'PASS' if ok else 'FAIL'} ({len(casos)} casos)")
        return 0 if ok else 1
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
