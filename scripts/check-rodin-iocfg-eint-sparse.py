#!/usr/bin/env python3
"""Fail-closed cross gate: MT6899 IOCFG x EINT sparse partition.

NAO-FLASHABLE / HW=0.  The two vendor domains do NOT share a pin
space, and each existing checker only sees its own side:

  pins   0-130  IOCFG window + EINT tuple        (131 pins)
  pins 131-234  IOCFG window only, NO EINT       (104 pins)
  pins 235-255  EINT tuple only, NO IOCFG/pinmux  ( 21 pins)

IOCFG is dense over 0..234 (235 pins, windows 1..15); EINT is
sparse over 0..255 (152 tuples, gap 131-234).  Inventing the
missing half of either domain -- an EINT tuple for a gap pin, an
IOCFG entry or pinmux group for 235-255, a bias/drive value with
no vendor record, or flipping any of &pio / eint / gpio to
"okay" -- must fail here even if each single-domain checker
would still pass its own file.  Nothing is authorised: every
node stays disabled and no pinmux group gains a consumer.
"""
import argparse
import collections
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
IOCFG_H = "drivers/pinctrl/mediatek/pinctrl-mt6899-iocfg.h"
EINT_H = "drivers/pinctrl/mediatek/mtk-eint-mt6899.h"
GPIO_EINT_DTSI = "arch/arm64/boot/dts/mediatek/mt6899-gpio-eint.dtsi"
PINMUX_DTSI = "arch/arm64/boot/dts/mediatek/mt6899-pinmux.dtsi"
PINFUNC_H = "include/dt-bindings/pinctrl/mt6899-pinfunc.h"

IOCFG_PINS = range(0, 235)                    # dense 0..234
EINT_IDS = list(range(0, 131)) + list(range(235, 256))
GAP = range(131, 235)                         # IOCFG-only
EINT_ONLY = range(235, 256)                   # EINT-only
COUNTS = [0, 8, 20, 10, 16, 10, 20, 9, 26, 18, 17, 6, 18, 11, 24, 22]
# Properties with no vendor record in this tree: describing any
# of them is inventing electrical/IRQ behaviour, not porting it.
FORBIDDEN_PINMUX = ("bias-", "drive-strength", "slew-rate",
                    "pinctrl-0", "pinctrl-names", "interrupt-parent",
                    "interrupts", "gpio-hog", "output-high",
                    "output-low")
# Wiring that would route IRQ/GPIO through the sparse domains
# before a driver proves it: forbidden in BOTH dtsi files.
# (gpio-eint keeps its vendor GIC `interrupts` record on the
# disabled eint node; that alone routes nothing.)
FORBIDDEN_WIRING = ("mediatek,eint", "gpio-controller",
                    "#gpio-cells", "interrupt-controller",
                    "#interrupt-cells", "interrupts-extended")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def table(text, name):
    m = re.search(name + r"\[[^\]]+\] = \{(.*?)\};", text, re.S)
    if not m:
        raise ValueError(f"{name} table not found")
    return [int(v) for v in re.findall(r"\d+", strip_comments(m.group(1)))]


def check(root):
    try:
        iocfg = (root / IOCFG_H).read_text()
        eint_h = (root / EINT_H).read_text()
        gpio_eint = (root / GPIO_EINT_DTSI).read_text()
        pinmux = (root / PINMUX_DTSI).read_text()
        pinfunc = (root / PINFUNC_H).read_text()
    except OSError as e:
        return f"missing input: {e}"

    # --- IOCFG side: dense 0..234, windows 1..15, vendor counts.
    try:
        windows = table(iocfg, "mt6899_pin_iocfg_base")
        counts = table(iocfg, "mt6899_iocfg_pin_count")
    except ValueError as e:
        return str(e)
    if len(windows) != len(IOCFG_PINS):
        return (f"IOCFG table has {len(windows)} pins, want 235 "
                f"(235-255 are EINT-only; do not invent IOCFG)")
    if any(not 1 <= w <= 15 for w in windows):
        return "IOCFG pin maps outside windows 1..15"
    real = [collections.Counter(windows).get(i, 0) for i in range(16)]
    if counts != COUNTS or real != COUNTS:
        return f"IOCFG per-window counts drift: {real}"

    # --- EINT side: header table must mirror the DTS tuples.
    hdr = [(int(a), int(b), int(c), int(d)) for a, b, c, d in re.findall(
        r"MT6899_EINT_PIN\((\d+),\s*(\d+),\s*(\d+),\s*(\d+)\)", eint_h)]
    m = re.search(r"mediatek,pins = (.*?);", gpio_eint, re.S)
    if not m:
        return "mediatek,pins not found in gpio-eint dtsi"
    dts = [(int(a), int(b), int(c), int(d)) for a, b, c, d in re.findall(
        r"<(\d+) (\d+) (\d+) (\d+)>", m.group(1))]
    if hdr != dts:
        return "EINT header table != DTS mediatek,pins tuples"
    ids = [t[0] for t in hdr]
    if ids != EINT_IDS:
        bad = [i for i in ids if i in GAP]
        return (f"EINT ids are not the sparse 0-130+235-255 set "
                f"(gap ids present: {bad[:8]}, n={len(ids)})")
    if any(t[3] not in (0, 1) or (t[3] and t[0] > 34) for t in hdr):
        return "EINT debounce flag outside ids 0-34"
    per_inst = collections.Counter(t[1] for t in hdr)
    if [per_inst[i] for i in range(5)] != [12, 46, 40, 33, 21]:
        return f"EINT per-instance counts drift: {dict(per_inst)}"
    for inst in range(5):
        idx = sorted(t[2] for t in hdr if t[1] == inst)
        if idx != list(range(len(idx))):
            return f"EINT instance {inst} indices not contiguous"
    # Bitmap must encode exactly the same sparse set.
    bm = re.search(r"mt6899_eint_id_bitmap\[[^\]]+\] = \{(.*?)\};",
                   eint_h, re.S)
    if not bm:
        return "EINT id bitmap not found"
    words = [int(v, 16) for v in re.findall(r"0x[0-9a-fA-F]+", bm.group(1))]
    if len(words) != 4:
        return f"EINT bitmap has {len(words)} words, want 4"
    bits = [i for i in range(256) if words[i // 64] >> (i % 64) & 1]
    if bits != EINT_IDS:
        return "EINT bitmap != sparse id set"

    # --- DTS nodes: all disabled, none okay, no IRQ consumer.
    for name, text, want in (("gpio-eint", gpio_eint, 2),
                             ("pinmux", pinmux, 1)):
        code = strip_comments(text)
        # Any spacing: status="okay" / status\n= "okay" must not
        # slip past an exact-string check (fail-open mutant).
        if re.search(r'status\s*=\s*"okay"', code):
            return f"{name}: a node was enabled without proof"
        n = len(re.findall(r'status\s*=\s*"disabled"\s*;', code))
        if n != want:
            return (f"{name}: {n} disabled nodes, want {want} "
                    f"(fail-closed)")
        for bad in FORBIDDEN_WIRING:
            if bad in code:
                return f"{name}: forbidden unproven wiring {bad!r}"
    if "mediatek,total-pin-number = <256>;" not in gpio_eint:
        return "gpio-eint: total-pin-number is not 256"
    if "mediatek,instance-num = <5>;" not in gpio_eint:
        return "gpio-eint: instance-num is not 5"

    # --- Pinmux: only IOCFG-domain pins, claimed once, no
    # invented electricals and no consumer/IRQ wiring.  Gap pins
    # (131-234) may be muxed in a group but have no EINT, so any
    # interrupt property here would route a non-existent IRQ;
    # EINT-only pins (235-255) must not gain a mux at all.
    code = strip_comments(pinmux)
    for bad in FORBIDDEN_PINMUX:
        if bad in code:
            return f"pinmux: forbidden unproven property {bad!r}"
    # Every pinmux cell must be a vendor PINMUX token verbatim:
    # an invented __FUNC_ name or a raw numeric cell (0xcf01)
    # names a mux with no vendor record and must fail, even
    # though the pin number alone is in the IOCFG domain.
    known = set(re.findall(r"#define\s+(PINMUX_GPIO\d+__FUNC_\w+)",
                           pinfunc))
    tokens = re.findall(r"PINMUX_GPIO\d+__FUNC_\w+", code)
    invented_fn = [t for t in tokens if t not in known]
    if invented_fn:
        return f"pinmux: func with no vendor record: {invented_fn}"
    cells = re.findall(r"pinmux\s*=\s*(.*?);", code, re.S)
    raw = [c.strip() for stmt in cells
           for c in re.findall(r"<([^>]*)>", stmt)
           if not re.fullmatch(r"PINMUX_GPIO\d+__FUNC_\w+",
                               c.strip())]
    if raw:
        return f"pinmux: raw/non-vendor pinmux cell: {raw}"
    pins = [int(n) for n in re.findall(r"PINMUX_GPIO(\d+)__FUNC_", code)]
    if not pins:
        return "pinmux: no PINMUX groups found"
    dup = [p for p, c in collections.Counter(pins).items() if c > 1]
    if dup:
        return f"pinmux: pins claimed twice: {sorted(dup)}"
    invented = [p for p in pins if p in EINT_ONLY or p > 255]
    if invented:
        return (f"pinmux: EINT-only pins gained a mux: "
                f"{sorted(invented)} (no IOCFG/pinfunc proof)")
    # Partition sanity: the three classes tile 0..255 exactly.
    both = set(IOCFG_PINS) & set(EINT_IDS)
    if (len(both), len(set(GAP)), len(set(EINT_ONLY))) != (131, 104, 21):
        return "sparse partition no longer tiles 0..255"
    if set(IOCFG_PINS) | set(EINT_IDS) != set(range(256)):
        return "IOCFG+EINT do not cover exactly 0..255"
    print(f"PASS: IOCFG 235 dense + EINT 152 sparse "
          f"(131 both / 104 IOCFG-only / 21 EINT-only), "
          f"{len(pins)} pinmux pins claimed once, all disabled")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    a = ap.parse_args()
    err = check(pathlib.Path(a.root))
    if err:
        print(f"FAIL: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
