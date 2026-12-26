#!/usr/bin/env python3
"""Fail-closed checker: MT6899 pin -> IOCFG window map (235 pins).

NAO-FLASHABLE / HW=0.  Validates the in-tree table against the
vendor facts recorded in pinctrl-mt6899-iocfg.h and, when a vendor
copy is given with --vendor, re-derives the table verbatim from
kernel_device_modules-6.6 pinctrl-mt6899.c field ranges
(PIN_FIELD_BASE s_pin/e_pin/i_base).  Any drift, truncation,
out-of-range window, DTS reg-name reorder, enabled pio node or
probe that stops refusing exits non-zero.  Nothing is invented:
without --vendor the per-window counts below are the vendor
totals (ies/smt/drv each cover 235 pins, sha256 in the header).
"""
import argparse
import collections
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
IOCFG_H = ROOT / "drivers/pinctrl/mediatek/pinctrl-mt6899-iocfg.h"
BASE_H = ROOT / "drivers/pinctrl/mediatek/pinctrl-mt6899.h"
DRIVER_C = ROOT / "drivers/pinctrl/mediatek/pinctrl-mt6899.c"
DTSI = ROOT / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"

# Vendor DT reg/reg-names order (mt6899.dts pio node).
BASES = [
    ("gpio", 0x10005000), ("iocfg_rt1", 0x11B30000),
    ("iocfg_rt2", 0x11B40000), ("iocfg_rt3", 0x11B50000),
    ("iocfg_rb", 0x11C30000), ("iocfg_bl", 0x11D40000),
    ("iocfg_bm1", 0x11D50000), ("iocfg_br", 0x11D60000),
    ("iocfg_bm2", 0x11D70000), ("iocfg_lm1", 0x11E10000),
    ("iocfg_lm2", 0x11E20000), ("iocfg_lm3", 0x11E50000),
    ("iocfg_lb", 0x11EB0000), ("iocfg_tl", 0x11F20000),
    ("iocfg_tm1", 0x11F50000), ("iocfg_tm2", 0x11F60000),
]
# Vendor pins per IOCFG window 1..15 (index 0 = gpio, unused).
COUNTS = [0, 8, 20, 10, 16, 10, 20, 9, 26, 18, 17, 6, 18, 11, 24, 22]
NPINS = 235
GPIO_FIELDS = {"mode", "dir", "di", "do"}


def fail(msg):
    print(f"FAIL: {msg}", file=sys.stderr)
    return 1


def parse_table(text, name):
    m = re.search(name + r"\[[^\]]+\] = \{(.*?)\};", text, re.S)
    if not m:
        raise ValueError(f"{name} table not found")
    body = re.sub(r"/\*.*?\*/", "", m.group(1), flags=re.S)
    return [int(v) for v in re.findall(r"\d+", body)]


def vendor_table(text):
    """Re-derive pin->window from vendor field ranges, or raise."""
    fields = {}
    for m in re.finditer(r"mt6899_pin_(\w+)_range\[\] = \{(.*?)\n\};",
                         text, re.S):
        pins = {}
        for a, b, base in re.findall(
                r"(?:PIN|PINS)_FIELD_BASE\((\d+),\s*(\d+),\s*(\d+),",
                m.group(2)):
            for pin in range(int(a), int(b) + 1):
                if pin in pins:
                    raise ValueError(f"{m.group(1)}: pin {pin} twice")
                pins[pin] = int(base)
        fields[m.group(1)] = pins
    for need in ("ies", "smt", "drv"):
        if len(fields.get(need, {})) != NPINS:
            raise ValueError(f"vendor {need} does not cover {NPINS} pins")
    ref = [fields["ies"][p] for p in range(NPINS)]
    if fields["smt"] != fields["ies"] or fields["drv"] != fields["ies"]:
        raise ValueError("vendor ies/smt/drv disagree pin-for-pin")
    for name, pins in fields.items():
        if name in GPIO_FIELDS:
            if set(pins.values()) != {0} or len(pins) != NPINS:
                raise ValueError(f"vendor {name} is not gpio-window/235")
        elif any(base != ref[pin] for pin, base in pins.items()):
            raise ValueError(f"vendor {name} disagrees with ies map")
    return ref


def check(root, vendor=None):
    iocfg = (root / IOCFG_H.relative_to(ROOT)).read_text()
    base_h = (root / BASE_H.relative_to(ROOT)).read_text()
    driver = (root / DRIVER_C.relative_to(ROOT)).read_text()
    dtsi = (root / DTSI.relative_to(ROOT)).read_text()

    if f"#define MT6899_NPINS\t\t{NPINS}" not in base_h:
        return fail("MT6899_NPINS is not 235")
    got_bases = [(n, int(a, 16)) for n, a in re.findall(
        r'\{\s*"(\w+)",\s*(0x[0-9a-fA-F]+)\s*\}', base_h)]
    if got_bases != BASES:
        return fail(f"bases table drift: {got_bases}")
    try:
        table = parse_table(iocfg, "mt6899_pin_iocfg_base")
        counts = parse_table(iocfg, "mt6899_iocfg_pin_count")
    except ValueError as e:
        return fail(str(e))
    if len(table) != NPINS:
        return fail(f"table has {len(table)} pins, want {NPINS}")
    if any(not 1 <= v < len(BASES) for v in table):
        return fail("pin maps outside IOCFG windows 1..15")
    if counts != COUNTS:
        return fail(f"recorded counts drift: {counts}")
    real = [collections.Counter(table).get(i, 0) for i in range(16)]
    if real != COUNTS:
        return fail(f"per-window counts {real} != vendor {COUNTS}")
    if vendor is not None:
        try:
            want = vendor_table(pathlib.Path(vendor).read_text())
        except (OSError, ValueError, KeyError) as e:
            return fail(f"vendor re-derive: {e}")
        if table != want:
            bad = [p for p in range(NPINS) if table[p] != want[p]]
            return fail(f"table != vendor verbatim at pins {bad[:10]}")
    # DTS: same reg-names order, gpio-ranges 235, node disabled.
    node = re.search(r"pio: pinctrl@10005000 \{(.*?)\n\t\t\};",
                     dtsi, re.S)
    if not node:
        return fail("pio node not found in mt6899.dtsi")
    names = re.findall(r'"(\w+)"', re.search(
        r"reg-names = (.*?);", node.group(1), re.S).group(1))
    if names != [n for n, _ in BASES]:
        return fail(f"DTS reg-names order drift: {names}")
    if "gpio-ranges = <&pio 0 0 235>;" not in node.group(1):
        return fail("DTS gpio-ranges is not <&pio 0 0 235>")
    if 'status = "disabled";' not in node.group(1):
        return fail("pio node is not disabled (fail-closed broken)")
    # Probe: validates the map and still refuses, no HW access.
    if '#include "pinctrl-mt6899-iocfg.h"' not in driver:
        return fail("driver does not include the IOCFG map")
    if "mt6899_pin_iocfg_base[i]" not in driver:
        return fail("probe does not validate the IOCFG map")
    if not re.search(r"refusing probe.*\n\s*return -ENODEV;",
                     driver, re.S):
        return fail("probe no longer refuses with -ENODEV")
    code = re.sub(r"/\*.*?\*/", "", driver, flags=re.S)
    code = re.sub(r"//.*", "", code)
    for bad in ("ioremap", "mtk_paris_pinctrl_probe",
                "gpiochip_add", "irq_domain_add"):
        if bad in code:
            return fail(f"driver gained {bad} before HW proof")
    print(f"PASS: {NPINS} pins -> 15 IOCFG windows, counts={COUNTS[1:]}"
          + (" vendor-verbatim" if vendor else ""))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--vendor", help="vendor pinctrl-mt6899.c copy")
    a = ap.parse_args()
    return check(pathlib.Path(a.root), a.vendor)


if __name__ == "__main__":
    sys.exit(main())
