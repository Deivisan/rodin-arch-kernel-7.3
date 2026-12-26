#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed checker for the MT6899 pin/function table (rodin, Linux 7.3).

The table in include/dt-bindings/pinctrl/mt6899-pinfunc.h is the vendor
header imported verbatim (sha256 a1b7a4f3c1a4ba1b61c6b079f3d4d699a1ede1
71b8fc2156c188d7efcbaa5825, 1282 lines) from kernel_device_modules-6.6.
It encodes each pinmux as MTK_PIN_NO(pin) | mux, i.e. (pin << 8) | mux
(see mt65xx.h).  This checker proves the table is internally consistent
before any DTS group is allowed to reference it:

  * exactly 1035 PINMUX defines, every one strictly well-formed;
  * pins 0..234 contiguous (235 pins, matching the pio node's
    gpio-ranges = <&pio 0 0 235> in mt6899.dtsi; there is no
    mediatek,npins property in that node), no gaps, none outside;
  * the pin in the symbol name always equals MTK_PIN_NO(pin);
  * mux selector in 0..7, unique (pin, mux) and unique symbol name;
  * every pin has mux 0 = FUNC_GPIO<pin> (plain GPIO fallback exists).

Known vendor gap, deliberately NOT papered over: the vendor rodin.dts
references 7 PINMUX symbols that the vendor mt6899-pinfunc.h does not
define (PCIe PERSTN/CLKREQN/WAKEN variants and GPIO190/191 as
GPIO12/13).  Their mux values are unknown, so they must not be invented
here; if a future header defines one, this checker fails so a human
reviews the new value against the vendor source first.

The driver-side existence mask (drivers/pinctrl/mediatek/
pinctrl-mt6899-pinfunc.h, bit <mux> of entry <pin>) is re-derived
from this table and compared byte for byte: a mask bit the vendor
header does not offer, or a missing one, fails here instead of
letting probe validate pinmux groups against invented data.

NAO-FLASHABLE: offline validation only.  Describing a pin function does
not authorise enabling the pinctrl node, which stays status="disabled"
until the mt6899 pinctrl + EINT drivers are ported and proven.
"""

import json
import re
import sys
from pathlib import Path

EXPECTED_DEFINES = 1035
EXPECTED_PINS = range(235)  # GPIO0..GPIO234
KNOWN_VENDOR_GAPS = (
    "PINMUX_GPIO2__FUNC_PCIE_CLKREQN_P1",
    "PINMUX_GPIO3__FUNC_PCIE_WAKEN_P1",
    "PINMUX_GPIO4__FUNC_PCIE_PERSTN_P1",
    "PINMUX_GPIO143__FUNC_PCIE_PERSTN",
    "PINMUX_GPIO145__FUNC_PCIE_CLKREQN",
    "PINMUX_GPIO190__FUNC_GPIO12",
    "PINMUX_GPIO191__FUNC_GPIO13",
)

DEFINE_RE = re.compile(
    r"^#define (PINMUX_GPIO(\d+)__FUNC_([A-Z0-9_]+)) "
    r"\(MTK_PIN_NO\((\d+)\) \| (\d+)\)$"
)


def check(text):
    errors = []
    rows = []
    for lineno, line in enumerate(text.splitlines(), 1):
        if not line.startswith("#define PINMUX_"):
            continue
        m = DEFINE_RE.match(line)
        if not m:
            errors.append(f"line {lineno}: malformed PINMUX define: {line!r}")
            continue
        name, name_pin, func, pin_no, mux = m.groups()
        rows.append((name, int(name_pin), func, int(pin_no), int(mux)))

    if len(rows) != EXPECTED_DEFINES:
        errors.append(f"expected {EXPECTED_DEFINES} defines, got {len(rows)}")

    names = [r[0] for r in rows]
    if len(set(names)) != len(names):
        dup = sorted({n for n in names if names.count(n) > 1})
        errors.append(f"duplicate symbols: {dup}")
    pairs = [(r[3], r[4]) for r in rows]
    if len(set(pairs)) != len(pairs):
        dup = sorted({p for p in pairs if pairs.count(p) > 1})
        errors.append(f"duplicate (pin, mux): {dup}")

    for name, name_pin, func, pin_no, mux in rows:
        if name_pin != pin_no:
            errors.append(f"{name}: name pin {name_pin} != MTK_PIN_NO({pin_no})")
        if pin_no not in EXPECTED_PINS:
            errors.append(f"{name}: pin {pin_no} outside 0..234")
        if not 0 <= mux <= 7:
            errors.append(f"{name}: mux {mux} outside 0..7")
        if mux == 0 and func != f"GPIO{pin_no}":
            errors.append(f"{name}: mux 0 must be FUNC_GPIO{pin_no}")

    pins = {r[3] for r in rows}
    if pins != set(EXPECTED_PINS):
        errors.append(
            f"pin set mismatch: missing={sorted(set(EXPECTED_PINS) - pins)} "
            f"extra={sorted(pins - set(EXPECTED_PINS))}"
        )
    func0 = {r[3] for r in rows if r[4] == 0}
    if func0 != set(EXPECTED_PINS):
        errors.append(f"pins without mux0 GPIO fallback: {sorted(set(EXPECTED_PINS) - func0)}")

    for gap in KNOWN_VENDOR_GAPS:
        if gap in names:
            errors.append(
                f"{gap}: known vendor gap now defined; review its mux "
                "value against vendor source before accepting"
            )

    mask = [0] * len(EXPECTED_PINS)
    for _name, _np, _func, pin_no, mux in rows:
        if pin_no in EXPECTED_PINS and 0 <= mux <= 7:
            mask[pin_no] |= 1 << mux

    summary = {
        "defines": len(rows),
        "pins": len(pins),
        "pin_range": [min(pins), max(pins)] if pins else None,
        "mux_counts": {str(m): sum(1 for r in rows if r[4] == m) for m in range(8)},
        "known_vendor_gaps_undefined": list(KNOWN_VENDOR_GAPS),
        "errors": errors,
        "_mask": mask,
    }
    return summary


MASK_RE = re.compile(r"0x([0-9a-fA-F]{2})")


def check_mask(mask, text):
    """Driver mask header must equal the re-derived vendor mask."""
    body = text.split("mt6899_pin_func_mask", 1)
    if len(body) != 2:
        return ["mask header: mt6899_pin_func_mask array missing"]
    entries = [int(v, 16) for v in MASK_RE.findall(body[1])]
    if len(entries) != len(mask):
        return [f"mask header: {len(entries)} entries, want {len(mask)}"]
    return [
        f"mask header: GPIO{pin} mask 0x{got:02x}, vendor table "
        f"says 0x{want:02x}"
        for pin, (got, want) in enumerate(zip(entries, mask))
        if got != want
    ]


def main(argv):
    if len(argv) > 3:
        print("usage: check-mt6899-pinfunc.py [mt6899-pinfunc.h "
              "[pinctrl-mt6899-pinfunc.h]]", file=sys.stderr)
        return 2
    root = Path(__file__).resolve().parent.parent
    if len(argv) >= 2:
        path = Path(argv[1])
        mask_path = Path(argv[2]) if len(argv) == 3 else None
    else:
        path = root / "include/dt-bindings/pinctrl/mt6899-pinfunc.h"
        mask_path = (root / "drivers/pinctrl/mediatek"
                     / "pinctrl-mt6899-pinfunc.h")
    try:
        text = path.read_text()
    except OSError as exc:
        print(f"FAIL: cannot read {path}: {exc}", file=sys.stderr)
        return 1
    if not text.strip():
        print(f"FAIL: {path} is empty", file=sys.stderr)
        return 1
    summary = check(text)
    mask = summary.pop("_mask")
    if mask_path is not None:
        try:
            mask_text = mask_path.read_text()
        except OSError as exc:
            summary["errors"].append(f"cannot read mask {mask_path}: {exc}")
        else:
            summary["errors"].extend(check_mask(mask, mask_text))
            summary["mask_entries"] = len(mask)
    print(json.dumps(summary, indent=2, sort_keys=True))
    if summary["errors"]:
        print("FAIL: mt6899 pinfunc table inconsistent", file=sys.stderr)
        return 1
    print("PASS: mt6899 pinfunc table consistent (NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
