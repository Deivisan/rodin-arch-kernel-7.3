#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed gate: MT6899 mode/dir/di/do field ranges.

NAO-FLASHABLE / HW=0.  Re-derives every tuple from the in-repo
oracle patches/rodin/0013 (vendor PIN_FIELD_BASE ranges) and
requires exact equality plus tiling of pins 0..234 in window
0: a swapped pin range, address or width fails.  IOCFG fields
(ies/smt/pu/pd/pupd/r0/r1/drv/rsel) stay unported on purpose.
"""
import glob
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIELDS = {"mode": (30, 4), "dir": (8, 1), "di": (8, 1), "do": (8, 1)}


def parse_header(text):
    out = {}
    for name in FIELDS:
        m = re.search(rf"mt6899_pin_{name}_range\[\] = \{{(.*?)\}};",
                      text, re.S)
        if not m:
            raise ValueError(f"{name} range missing")
        out[name] = [tuple(int(x.strip(), 0) for x in r.split(","))
                     for r in re.findall(
                         r"MT6899_FIELD_RANGE\(([^)]*)\)", m.group(1))]
    return out


def parse_oracle(text):
    out = {}
    for name in FIELDS:
        m = re.search(rf"mt6899_pin_{name}_range\[\] = \{{(.*?)\n\+}};",
                      text, re.S)
        if not m:
            raise ValueError(f"oracle {name} range missing")
        out[name] = [tuple(int(x.strip(), 0) for x in r.split(","))
                     for r in re.findall(
                         r"PIN_FIELD_BASE\(([^)]*)\)", m.group(1))]
    return out


def check(header_text, oracle_text):
    try:
        got, want = parse_header(header_text), parse_oracle(oracle_text)
    except ValueError as e:
        return str(e)
    for name, (count, width) in FIELDS.items():
        if got[name] != want[name]:
            return f"{name} tuples drifted from oracle 0013"
        if len(got[name]) != count:
            return f"{name} has {len(got[name])} ranges, want {count}"
        nxt = 0
        for s, e, base, _addr, _x, sbit, xbits in got[name]:
            if s != nxt or e < s or e > 234 or base != 0 \
                    or xbits != width or sbit + xbits > 32:
                return f"{name} range {s}..{e} base {base} invalid"
            nxt = e + 1
        if nxt != 235:
            return f"{name} covers {nxt} pins, want 235"
    return None


def main():
    header = (ROOT / "drivers/pinctrl/mediatek/"
              "pinctrl-mt6899-fields.h").read_text()
    hits = glob.glob(str(ROOT / "patches/rodin/0013*"))
    if not hits:
        print("FAIL: oracle patch 0013 missing")
        return 1
    err = check(header, pathlib.Path(hits[0]).read_text())
    if err:
        print(f"FAIL: {err}")
        return 1
    print("PASS: mode/dir/di/do 54 ranges exact vs oracle 0013, "
          "tile pins 0..234 window 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
