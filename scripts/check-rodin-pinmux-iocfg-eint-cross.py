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
    silently promises an interrupt the sparse EINT map lacks.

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

    print(f"PASS: {NDEFINES} pinfunc defines consistent, mask == "
          f"header (popcount {NDEFINES}), {len(claimed)} pinmux "
          f"claims offered+mask+IOCFG-window ok, IRQ pins "
          f"{sorted(IRQ_PINS)} EINT tuples exact, "
          f"{len(NO_EINT_CLAIMED)} gap claims EINT-free, "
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
