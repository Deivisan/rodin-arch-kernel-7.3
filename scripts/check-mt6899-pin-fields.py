#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed gate: MT6899 mode/dir/di/do field ranges.

NAO-FLASHABLE / HW=0.  Re-derives every tuple from the in-repo
oracle patches/rodin/0013 (vendor PIN_FIELD_BASE ranges) and
requires exact equality plus tiling of pins 0..234 in window
0: a swapped pin range, address or width fails.

Extension noite-0642 lane02: the sparse IOCFG bias fields
pupd/r0/r1 are now ported (pinctrl-mt6899-iocfg-sparse.h,
34 single pins each) and gated the same way, plus the two
facts that make them sparse rather than merely short: their
pin set is exactly the complement of vendor pu/pd (201 pins
each; pu/pd and pupd/r0/r1 partition 0..234, so densifying
either family with an invented entry fails), and every
i_base equals the pin's IOCFG window in
pinctrl-mt6899-iocfg.h (never window 0).

Extension reposicao-1812 lane02: pu/pd are now ported too
(pinctrl-mt6899-iocfg-pull.h, 201 single pins each), gated
the same way against the oracle, plus the partition against
the ported sparse header itself (not only the oracle copy)
and distinct physical bits (i_base, s_addr, s_bit) across
all five bias families (502 entries).  The remaining IOCFG
fields (ies/smt/drv/rsel) stay unported.

The tuples alone are not the compiled data, so the header is
checked as the compiler sees it: comments are stripped before
parsing (a commented-out tuple must not count), the only
preprocessor directives allowed are the include guard, the
pinctrl-mt6899.h include and the MT6899_FIELD_RANGE definition
(no #if 0 / #undef can hide or redefine ranges), and both the
macro expansion and the struct layout are pinned exactly (a
macro swapping .s_addr/.s_bit fails even with tuples intact).
The sparse header gets the same directive allowlist treatment.
"""
import glob
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIELDS = {"mode": (30, 4), "dir": (8, 1), "di": (8, 1), "do": (8, 1)}
SPARSE = ("pupd", "r0", "r1")
SPARSE_NPINS = 34
PULL = ("pu", "pd")
PULL_NPINS = 201

ALLOWED_DIRECTIVES = (
    "#ifndef __PINCTRL_MT6899_FIELDS_H",
    "#define __PINCTRL_MT6899_FIELDS_H",
    '#include "pinctrl-mt6899.h"',
    "#define MT6899_FIELD_RANGE(_s, _e, _b, _a, _x, _sb, _xb) \\",
    "#endif",
)
SPARSE_ALLOWED_DIRECTIVES = (
    "#ifndef __PINCTRL_MT6899_IOCFG_SPARSE_H",
    "#define __PINCTRL_MT6899_IOCFG_SPARSE_H",
    '#include "pinctrl-mt6899-fields.h"',
    "#define MT6899_SPARSE_BIAS_NPINS\t34",
    "#endif",
)
PULL_ALLOWED_DIRECTIVES = (
    "#ifndef __PINCTRL_MT6899_IOCFG_PULL_H",
    "#define __PINCTRL_MT6899_IOCFG_PULL_H",
    '#include "pinctrl-mt6899-fields.h"',
    "#define MT6899_PULL_NPINS\t201",
    "#endif",
)
EXPECTED_MACRO = (
    "#define MT6899_FIELD_RANGE(_s, _e, _b, _a, _x, _sb, _xb) "
    "{ .s_pin = (_s), .e_pin = (_e), .i_base = (_b), "
    ".s_addr = (_a), .x_addrs = (_x), .s_bit = (_sb), "
    ".x_bits = (_xb) }")
EXPECTED_STRUCT = (
    "struct mt6899_pin_field_range { unsigned short s_pin; "
    "unsigned short e_pin; unsigned char i_base; "
    "unsigned short s_addr; unsigned char x_addrs; "
    "unsigned char s_bit; unsigned char x_bits; };")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def normalize(text):
    return " ".join(text.replace("\\\n", " ").split())


def check_header_shape(text):
    """Pin macro/struct/directives of the comment-free header."""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") \
                and stripped not in ALLOWED_DIRECTIVES:
            return f"directive not allowed: {stripped}"
    m = re.search(r"#define MT6899_FIELD_RANGE\(.*?\)\s*\\?\n"
                  r"(?:.*\\\n)*.*", text)
    if not m or normalize(m.group(0)) != EXPECTED_MACRO:
        return "MT6899_FIELD_RANGE macro drifted"
    m = re.search(r"struct mt6899_pin_field_range \{.*?\};",
                  text, re.S)
    if not m or normalize(m.group(0)) != EXPECTED_STRUCT:
        return "mt6899_pin_field_range struct drifted"
    return None


def parse_tables(text, names, macro):
    out = {}
    for name in names:
        m = re.search(rf"mt6899_pin_{name}_range\[\] = \{{(.*?)\}};",
                      text, re.S)
        if not m:
            raise ValueError(f"{name} range missing")
        out[name] = [tuple(int(x.strip(), 0) for x in r.split(","))
                     for r in re.findall(
                         rf"{macro}\(([^)]*)\)", m.group(1))]
    return out


def parse_header(text):
    return parse_tables(text, FIELDS, "MT6899_FIELD_RANGE")


def parse_oracle(text, names=None):
    out = {}
    for name in (names or FIELDS):
        m = re.search(rf"mt6899_pin_{name}_range\[\] = \{{(.*?)\n\+}};",
                      text, re.S)
        if not m:
            raise ValueError(f"oracle {name} range missing")
        out[name] = [tuple(int(x.strip(), 0) for x in r.split(","))
                     for r in re.findall(
                         r"PIN_FIELD_BASE\(([^)]*)\)", m.group(1))]
    return out


def check(header_text, oracle_text):
    header_text = strip_comments(header_text)
    err = check_header_shape(header_text)
    if err:
        return err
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


def parse_iocfg_map(text):
    m = re.search(r"mt6899_pin_iocfg_base\[MT6899_NPINS\] = "
                  r"\{(.*?)\};", strip_comments(text), re.S)
    if not m:
        raise ValueError("mt6899_pin_iocfg_base table missing")
    return [int(v) for v in re.findall(r"\d+", m.group(1))]


def check_sparse(sparse_text, oracle_text, iocfg_text):
    """Gate pupd/r0/r1: exact tuples, partition, IOCFG window."""
    sparse_text = strip_comments(sparse_text)
    for line in sparse_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") \
                and stripped not in SPARSE_ALLOWED_DIRECTIVES:
            return f"sparse directive not allowed: {stripped}"
    for name in SPARSE:
        if sparse_text.count(f"mt6899_pin_{name}_range[] =") != 1:
            return f"{name} range not defined exactly once"
    try:
        got = parse_tables(sparse_text, SPARSE, "MT6899_FIELD_RANGE")
        want = parse_oracle(oracle_text, SPARSE + ("pu", "pd"))
        iocfg = parse_iocfg_map(iocfg_text)
    except ValueError as e:
        return str(e)
    if len(iocfg) != 235:
        return f"iocfg map has {len(iocfg)} pins, want 235"
    pin_sets = {}
    for name in SPARSE:
        if got[name] != want[name]:
            return f"{name} tuples drifted from oracle 0013"
        if len(got[name]) != SPARSE_NPINS:
            return (f"{name} has {len(got[name])} ranges, "
                    f"want {SPARSE_NPINS}")
        pins = []
        for s, e, base, _addr, _x, sbit, xbits in got[name]:
            if s != e or e > 234 or xbits != 1 \
                    or sbit + xbits > 32 or base == 0 \
                    or base != iocfg[s]:
                return f"{name} pin {s}..{e} base {base} invalid"
            pins.append(s)
        if pins != sorted(set(pins)):
            return f"{name} pins not strictly increasing"
        pin_sets[name] = set(pins)
    if not (pin_sets["pupd"] == pin_sets["r0"] == pin_sets["r1"]):
        return "pupd/r0/r1 pin sets differ"
    pu = {s for s, e, *_ in want["pu"] for s in range(s, e + 1)}
    pd = {s for s, e, *_ in want["pd"] for s in range(s, e + 1)}
    if pu != pd or len(pu) != 201:
        return "oracle pu/pd pin sets drifted"
    if pu & pin_sets["pupd"] or pu | pin_sets["pupd"] != set(range(235)):
        return "pu/pupd do not partition pins 0..234"
    return None


def check_pull(pull_text, sparse_text, oracle_text, iocfg_text):
    """Gate pu/pd: exact tuples, partition vs sparse, bits."""
    pull_text = strip_comments(pull_text)
    for line in pull_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("#") \
                and stripped not in PULL_ALLOWED_DIRECTIVES:
            return f"pull directive not allowed: {stripped}"
    for name in PULL:
        if pull_text.count(f"mt6899_pin_{name}_range[] =") != 1:
            return f"{name} range not defined exactly once"
    try:
        got = parse_tables(pull_text, PULL, "MT6899_FIELD_RANGE")
        sparse = parse_tables(strip_comments(sparse_text), SPARSE,
                              "MT6899_FIELD_RANGE")
        want = parse_oracle(oracle_text, PULL)
        iocfg = parse_iocfg_map(iocfg_text)
    except ValueError as e:
        return str(e)
    if len(iocfg) != 235:
        return f"iocfg map has {len(iocfg)} pins, want 235"
    pin_sets = {}
    bits = {}
    for name in SPARSE:
        for s, _e, base, addr, _x, sbit, _xb in sparse[name]:
            bits[(base, addr, sbit)] = f"{name} pin {s}"
    for name in PULL:
        if got[name] != want[name]:
            return f"{name} tuples drifted from oracle 0013"
        if len(got[name]) != PULL_NPINS:
            return (f"{name} has {len(got[name])} ranges, "
                    f"want {PULL_NPINS}")
        pins = []
        for s, e, base, addr, xaddrs, sbit, xbits in got[name]:
            if s != e or e > 234 or xbits != 1 or xaddrs != 0x10 \
                    or addr >= 0x1000 or addr & 0x3 \
                    or sbit + xbits > 32 or base == 0 \
                    or base != iocfg[s]:
                return f"{name} pin {s}..{e} base {base} invalid"
            key = (base, addr, sbit)
            if key in bits:
                return (f"{name} pin {s} aliases {bits[key]} "
                        f"bit {key}")
            bits[key] = f"{name} pin {s}"
            pins.append(s)
        if pins != sorted(set(pins)):
            return f"{name} pins not strictly increasing"
        pin_sets[name] = set(pins)
    if pin_sets["pu"] != pin_sets["pd"]:
        return "pu/pd pin sets differ"
    sparse_pins = {s for s, *_ in sparse["pupd"]}
    if pin_sets["pu"] & sparse_pins or \
            pin_sets["pu"] | sparse_pins != set(range(235)):
        return "pu/pupd do not partition pins 0..234"
    if len(bits) != 3 * SPARSE_NPINS + 2 * PULL_NPINS:
        return f"bias bits {len(bits)}, want 502 distinct"
    return None


def main():
    header = (ROOT / "drivers/pinctrl/mediatek/"
              "pinctrl-mt6899-fields.h").read_text()
    sparse = (ROOT / "drivers/pinctrl/mediatek/"
              "pinctrl-mt6899-iocfg-sparse.h").read_text()
    pull = (ROOT / "drivers/pinctrl/mediatek/"
            "pinctrl-mt6899-iocfg-pull.h").read_text()
    iocfg = (ROOT / "drivers/pinctrl/mediatek/"
             "pinctrl-mt6899-iocfg.h").read_text()
    hits = glob.glob(str(ROOT / "patches/rodin/0013*"))
    if not hits:
        print("FAIL: oracle patch 0013 missing")
        return 1
    oracle = pathlib.Path(hits[0]).read_text()
    err = (check(header, oracle)
           or check_sparse(sparse, oracle, iocfg)
           or check_pull(pull, sparse, oracle, iocfg))
    if err:
        print(f"FAIL: {err}")
        return 1
    print("PASS: mode/dir/di/do 54 ranges exact vs oracle 0013, "
          "tile pins 0..234 window 0; pupd/r0/r1 34 sparse pins "
          "each exact, pu/pd 201 each exact, pu/pupd partition "
          "0..234, 502 bias bits distinct, i_base == IOCFG window")
    return 0


if __name__ == "__main__":
    sys.exit(main())
