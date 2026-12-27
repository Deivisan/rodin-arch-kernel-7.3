#!/usr/bin/env python3
"""Fail-closed cross gate: pinmux groups x pinfunc mask x IOCFG x EINT.

NAO-FLASHABLE / HW=0.  Additive to check-rodin-iocfg-eint-sparse.py
(pin-id partition), check-rodin-iocfg-eint-regs.py (register windows,
lane noite-2342/07) and check-rodin-pinmux-conflitos.py (macro
existence / rival claims).  None of those cross-checks, for every
pin actually claimed by a pinmux group, that:

  * the (pin, mux) pair is offered by the vendor pinfunc header AND
    the corresponding bit is set in mt6899_pin_func_mask[] (the
    table probe validates against -- a mask/header drift would let
    probe refuse a real group or accept an invented one);
  * the pinfunc header itself is internally consistent: 1035
    defines, name pin == MTK_PIN_NO pin, mux 0..7, no duplicate
    (pin, mux), every pin 0..234 offers FUNC_GPIO<pin> at mux 0,
    and mask popcount == define count with mask == re-derived mask;
  * every claimed pin indexes a real IOCFG window (1..15) in
    mt6899_pin_iocfg_base[235] -- claimed pins are < 235, so the
    EINT-only ids 235..255 can never be used to index the IOCFG or
    pinfunc tables (both sized MT6899_NPINS=235);
  * the documented IRQ pins claimed as GPIO groups (touch GPIO9,
    fingerprint GPIO8, NFC GPIO37) really carry the EINT tuples
    the consumer lanes cite, while GPIO-only claimed pins in the
    EINT gap (touch reset GPIO134, i2c/uart pins 137/138/143/144/
    147..150/159/160/207/208) carry no EINT tuple -- so no group
    silently promises an interrupt the sparse EINT map lacks;
  * group semantics (lane noite-0400/05): each of the 14 labelled
    groups carries exactly the bus signals its name promises, in
    order -- i2cN is SCLN/SDAN, spiN is CLK/CSB/MI/MO, msdc2 is
    CLK/CMD/DAT0..3, uart0 is UTXD0/URXD0 and every *-gpio group
    is FUNC_GPIO<pin> only -- with the exact pin set per group.
    Without this, swapping the whole i2c5 and i2c6 pin lists (or
    dropping MSDC2_DAT3) passed every check above: each macro is
    still offered, masked and claimed once, just on the wrong bus;
  * every claimed pin's EINT routing is exact, not only the three
    IRQ pins: all 29 claimed pins below the gap carry the vendor
    (instance, index, debounce) tuple transcribed below (display
    ESD GPIO122, touch avdd GPIO73, spi/msdc bus pins included),
    and the 13 gap claims carry none;
  * every claimed pin's IOCFG window is the exact vendor window,
    not merely 1..15, so a window-table edit that reroutes a
    claimed pin to another IOCFG block fails closed.

Any drift exits non-zero.  Nothing is authorised: &pio stays
status = "disabled" and no pinctrl-0 consumer may appear.
"""
import argparse
import collections
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PINFUNC = "include/dt-bindings/pinctrl/mt6899-pinfunc.h"
MASK_H = "drivers/pinctrl/mediatek/pinctrl-mt6899-pinfunc.h"
IOCFG_H = "drivers/pinctrl/mediatek/pinctrl-mt6899-iocfg.h"
EINT_H = "drivers/pinctrl/mediatek/mtk-eint-mt6899.h"
PINMUX = "arch/arm64/boot/dts/mediatek/mt6899-pinmux.dtsi"

NPINS = 235
NDEFINES = 1035
# IRQ pins claimed in GPIO groups: pin -> (instance, index, debounce)
IRQ_PINS = {8: (3, 5, 1), 9: (3, 6, 1), 37: (3, 17, 0)}
# Claimed pins that must have NO EINT (gap 131..234, GPIO/bus only).
NO_EINT_CLAIMED = {134, 137, 138, 143, 144, 147, 148, 149, 150,
                   159, 160, 207, 208}
# Exact groups: label -> ordered [(pin, func)] as described in
# mt6899-pinmux.dtsi (board assignments cited in its header).
EXPECTED_GROUPS = {
    "uart0_pins": [(207, "UTXD0"), (208, "URXD0")],
    "i2c0_pins": [(137, "SCL0"), (138, "SDA0")],
    "i2c3_pins": [(143, "SCL3"), (144, "SDA3")],
    "i2c5_pins": [(147, "SCL5"), (148, "SDA5")],
    "i2c6_pins": [(149, "SCL6"), (150, "SDA6")],
    "i2c11_pins": [(159, "SCL11"), (160, "SDA11")],
    "spi1_touch_pins": [(50, "SPI1_CLK"), (51, "SPI1_CSB"),
                        (52, "SPI1_MI"), (53, "SPI1_MO")],
    "touch_gpio_pins": [(9, "GPIO9"), (73, "GPIO73"),
                        (134, "GPIO134")],
    "display_gpio_pins": [(41, "GPIO41"), (64, "GPIO64"),
                          (72, "GPIO72"), (122, "GPIO122")],
    "spi2_fingerprint_pins": [(11, "SPI2_CLK"), (12, "SPI2_CSB"),
                              (13, "SPI2_MI"), (14, "SPI2_MO")],
    "fingerprint_gpio_pins": [(8, "GPIO8"), (60, "GPIO60")],
    "spi3_ese_pins": [(27, "SPI3_CLK"), (28, "SPI3_CSB"),
                      (29, "SPI3_MI"), (30, "SPI3_MO")],
    "nfc_gpio_pins": [(37, "GPIO37"), (38, "GPIO38"),
                      (84, "GPIO84")],
    "msdc2_pins": [(78, "MSDC2_CLK"), (79, "MSDC2_CMD"),
                   (80, "MSDC2_DAT0"), (81, "MSDC2_DAT1"),
                   (82, "MSDC2_DAT2"), (83, "MSDC2_DAT3")],
}
# Exact EINT tuple of every claimed pin that has one (vendor
# mediatek,pins matrix in mtk-eint-mt6899.h); claimed pins absent
# here must be exactly NO_EINT_CLAIMED.
CLAIMED_EINT = {
    8: (3, 5, 1), 9: (3, 6, 1), 11: (3, 8, 1), 12: (3, 9, 1),
    13: (3, 10, 1), 14: (3, 11, 1), 27: (3, 12, 1),
    28: (3, 13, 1), 29: (3, 14, 1), 30: (3, 15, 1),
    37: (3, 17, 0), 38: (3, 18, 0), 41: (3, 21, 0),
    50: (3, 24, 0), 51: (3, 25, 0), 52: (3, 26, 0),
    53: (3, 27, 0), 60: (3, 30, 0), 64: (1, 10, 0),
    72: (2, 28, 0), 73: (2, 29, 0), 78: (2, 34, 0),
    79: (2, 35, 0), 80: (2, 36, 0), 81: (2, 37, 0),
    82: (2, 38, 0), 83: (2, 39, 0), 84: (3, 32, 0),
    122: (1, 43, 0),
}
# Exact IOCFG window of every claimed pin (mt6899_pin_iocfg_base).
CLAIMED_IOCFG = {
    8: 14, 9: 14, 11: 14, 12: 14, 13: 14, 14: 14, 27: 13,
    28: 13, 29: 13, 30: 13, 37: 13, 38: 13, 41: 14, 50: 14,
    51: 14, 52: 14, 53: 14, 60: 14, 64: 6, 72: 9, 73: 9,
    78: 9, 79: 9, 80: 9, 81: 9, 82: 9, 83: 9, 84: 13,
    122: 7, 134: 14, 137: 6, 138: 6, 143: 13, 144: 13,
    147: 15, 148: 15, 149: 12, 150: 12, 159: 4, 160: 4,
    207: 6, 208: 6,
}


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def table(text, name, base=10):
    m = re.search(name + r"\[[^\]]+\] = \{(.*?)\};", text, re.S)
    if not m:
        return None
    body = strip_comments(m.group(1))
    if base == 16:
        return [int(v, 16) for v in re.findall(r"0x[0-9a-fA-F]+", body)]
    return [int(v) for v in re.findall(r"\d+", body)]


def group_signals(label, claims):
    """Signal names the group label promises, in order, or None."""
    m = re.fullmatch(r"i2c(\d+)_pins", label)
    if m:
        return [f"SCL{m.group(1)}", f"SDA{m.group(1)}"]
    m = re.fullmatch(r"spi(\d+)_\w+_pins", label)
    if m:
        return [f"SPI{m.group(1)}_{s}"
                for s in ("CLK", "CSB", "MI", "MO")]
    if label == "msdc2_pins":
        return ["MSDC2_CLK", "MSDC2_CMD"] + \
            [f"MSDC2_DAT{i}" for i in range(4)]
    if label == "uart0_pins":
        return ["UTXD0", "URXD0"]
    if label.endswith("_gpio_pins"):
        return [f"GPIO{pin}" for pin, _f in claims]
    return None


def check(root):
    try:
        pinfunc = (root / PINFUNC).read_text()
        mask_h = (root / MASK_H).read_text()
        iocfg_h = (root / IOCFG_H).read_text()
        eint_h = (root / EINT_H).read_text()
        pinmux = (root / PINMUX).read_text()
    except OSError as e:
        return f"missing input: {e}"

    # --- pinfunc header internal consistency.
    defs = [(int(p), f, int(n), int(m)) for p, f, n, m in re.findall(
        r"#define PINMUX_GPIO(\d+)__FUNC_(\S+) "
        r"\(MTK_PIN_NO\((\d+)\) \| (\d+)\)", pinfunc)]
    if len(defs) != NDEFINES:
        return f"pinfunc has {len(defs)} defines, want {NDEFINES}"
    bad = [d for d in defs if d[0] != d[2]]
    if bad:
        return f"pinfunc name pin != MTK_PIN_NO pin: {bad[:4]}"
    bad = [d for d in defs if d[3] > 7 or d[0] >= NPINS]
    if bad:
        return f"pinfunc mux>7 or pin>={NPINS}: {bad[:4]}"
    dup = [k for k, v in collections.Counter(
        (p, m) for p, _f, _n, m in defs).items() if v > 1]
    if dup:
        return f"pinfunc duplicate (pin,mux): {sorted(dup)[:8]}"
    by_name = {(p, f): m for p, f, _n, m in defs}
    missing_gpio = [p for p in range(NPINS)
                    if by_name.get((p, f"GPIO{p}")) != 0]
    if missing_gpio:
        return f"pins without FUNC_GPIO<pin> at mux 0: {missing_gpio[:8]}"

    # --- mask table == mask re-derived from the header.
    mask = table(mask_h, "mt6899_pin_func_mask", base=16)
    if mask is None or len(mask) != NPINS:
        return f"pin_func_mask has {len(mask or [])} entries, want {NPINS}"
    derived = [0] * NPINS
    for p, _f, _n, m in defs:
        derived[p] |= 1 << m
    if mask != derived:
        drift = [(i, hex(mask[i]), hex(derived[i]))
                 for i in range(NPINS) if mask[i] != derived[i]]
        return f"pin_func_mask drift vs pinfunc header: {drift[:8]}"
    if sum(bin(m).count("1") for m in mask) != NDEFINES:
        return "pin_func_mask popcount != pinfunc define count"

    # --- IOCFG table shape (counts cross-checked by sparse gate).
    windows = table(iocfg_h, "mt6899_pin_iocfg_base")
    if windows is None or len(windows) != NPINS:
        return f"iocfg table has {len(windows or [])} pins, want {NPINS}"
    if any(not 1 <= w <= 15 for w in windows):
        return "iocfg pin naming window outside 1..15"

    # --- EINT tuples for the IRQ / no-EINT classification.
    eint = {int(a): (int(b), int(c), int(d)) for a, b, c, d in
            re.findall(r"MT6899_EINT_PIN\((\d+),\s*(\d+),\s*(\d+),"
                       r"\s*(\d+)\)", eint_h)}
    for pin, want in IRQ_PINS.items():
        if eint.get(pin) != want:
            return (f"IRQ GPIO{pin}: EINT tuple {eint.get(pin)}, "
                    f"want {want} (consumer lanes cite this routing)")
    for pin in sorted(NO_EINT_CLAIMED):
        if pin in eint:
            return f"GPIO{pin} gained EINT tuple {eint[pin]} in gap"

    # --- Every claimed pinmux (pin, func): offered, mask bit set,
    # IOCFG-indexable, claimed once, IRQ/no-EINT class as documented.
    body = strip_comments(pinmux)
    if 'status = "disabled"' not in body:
        return "&pio not status=disabled in pinmux dtsi (fail-closed)"
    if re.search(r"\bpinctrl-0\s*=", body):
        return "pinctrl-0 consumer appeared ahead of proof"
    claimed = [(int(p), f) for p, f in re.findall(
        r"PINMUX_GPIO(\d+)__FUNC_(\S+?)>", body)]
    if not claimed:
        return "no pinmux groups found"
    dup = [p for p, v in collections.Counter(
        p for p, _f in claimed).items() if v > 1]
    if dup:
        return f"pin claimed by two groups: {sorted(dup)}"
    for pin, func in claimed:
        if pin >= NPINS:
            return (f"pinmux claims GPIO{pin} (>={NPINS}): no IOCFG/"
                    f"pinfunc entry, EINT-only ids must not be muxed")
        mux = by_name.get((pin, func))
        if mux is None:
            return f"pinmux GPIO{pin} FUNC_{func} not in pinfunc header"
        if not mask[pin] >> mux & 1:
            return (f"pinmux GPIO{pin} mux {mux} not in "
                    f"pin_func_mask[{pin}]={mask[pin]:#x}")
        if not 1 <= windows[pin] <= 15:
            return f"pinmux GPIO{pin} has no IOCFG window"
        if func == f"GPIO{pin}" and mux != 0:
            return f"GPIO{pin} group at mux {mux}, want 0"
    claimed_pins = {p for p, _f in claimed}
    if not set(IRQ_PINS) <= claimed_pins:
        return f"IRQ pins no longer claimed: {sorted(IRQ_PINS)}"
    if claimed_pins & set(range(131, 235)) != NO_EINT_CLAIMED:
        return ("gap-pin claims drift: "
                f"{sorted(claimed_pins & set(range(131, 235)))}")

    # --- Group semantics: label, node name and ordered signals
    # must agree with the exact board assignment per group.
    groups = {}
    for label, name, plist in re.findall(
            r"(\w+):\s*([\w-]+)\s*\{\s*pinmux\s*=\s*([^;]+);",
            body):
        if label in groups:
            return f"pinmux group label {label} described twice"
        if name != label.replace("_", "-"):
            return f"group {label}: node name {name} != label"
        groups[label] = [(int(p), f) for p, f in re.findall(
            r"PINMUX_GPIO(\d+)__FUNC_(\S+?)>", plist)]
    if set(groups) != set(EXPECTED_GROUPS):
        return (f"pinmux groups drift: {sorted(groups)}, "
                f"want {sorted(EXPECTED_GROUPS)}")
    for label, want in EXPECTED_GROUPS.items():
        got = groups[label]
        signals = group_signals(label, got)
        if signals is None or [f for _p, f in got] != signals:
            return (f"group {label}: signals "
                    f"{[f for _p, f in got]}, label promises "
                    f"{signals}")
        if got != want:
            return f"group {label}: claims {got}, want {want}"
    if sum(len(v) for v in groups.values()) != len(claimed):
        return "pinmux macro outside any labelled group"

    # --- Exact EINT routing and IOCFG window per claimed pin.
    if claimed_pins != set(CLAIMED_EINT) | NO_EINT_CLAIMED:
        return ("claimed pins != EINT/no-EINT partition: "
                f"{sorted(claimed_pins)}")
    for pin in sorted(CLAIMED_EINT):
        if eint.get(pin) != CLAIMED_EINT[pin]:
            return (f"claimed GPIO{pin}: EINT tuple "
                    f"{eint.get(pin)}, want {CLAIMED_EINT[pin]}")
    if claimed_pins != set(CLAIMED_IOCFG):
        return "claimed pins != exact-IOCFG table pins"
    for pin in sorted(CLAIMED_IOCFG):
        if windows[pin] != CLAIMED_IOCFG[pin]:
            return (f"claimed GPIO{pin}: IOCFG window "
                    f"{windows[pin]}, want {CLAIMED_IOCFG[pin]}")

    print(f"PASS: {NDEFINES} pinfunc defines consistent, mask == "
          f"header (popcount {NDEFINES}), {len(claimed)} pinmux "
          f"claims offered+mask+IOCFG-window ok, IRQ pins "
          f"{sorted(IRQ_PINS)} EINT tuples exact, "
          f"{len(NO_EINT_CLAIMED)} gap claims EINT-free, "
          f"{len(groups)} groups signal-exact, "
          f"{len(CLAIMED_EINT)} claimed EINT tuples exact, "
          f"{len(CLAIMED_IOCFG)} claimed IOCFG windows exact, "
          f"&pio disabled, no pinctrl-0")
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
