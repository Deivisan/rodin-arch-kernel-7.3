#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed gate: MT6899 spi0..7 HW-voter muxes (ids 27..34).

NAO-FLASHABLE / HW=0.  Pins the exact vendor tuples from the
in-repo oracle (ids patches/rodin/0009, parents 0010, HWV
gate form 0057) against the driver: a swapped gate/update/
cksta shift, a reordered parent (wrong selectable rate), a
changed parent divider or a renumbered id fails.  No rate is
invented here; parents must be existing top_divs factors.
"""
import glob
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PARENTS = ["tck_26m_mx9_ck", "univpll_d6_d4", "univpll_d5_d4",
           "mainpll_d4_d4", "univpll_d4_d4", "mainpll_d6_d2",
           "univpll_192m_ck", "univpll_d6_d2"]
# (cfg, cg, shift, gate, upd, upd_shift_name, cksta, cksta_shift)
SPI = [
    ("CLK_CFG_6", "HWV_CG_3", 24, 31, "CLK_CFG_UPDATE",
     "TOP_MUX_SPI0_BCLK_SHIFT", "CKSTA_REG", 4),
    ("CLK_CFG_7", "HWV_CG_4", 0, 7, "CLK_CFG_UPDATE",
     "TOP_MUX_SPI1_BCLK_SHIFT", "CKSTA_REG", 3),
    ("CLK_CFG_7", "HWV_CG_4", 8, 15, "CLK_CFG_UPDATE",
     "TOP_MUX_SPI2_BCLK_SHIFT", "CKSTA_REG", 2),
    ("CLK_CFG_7", "HWV_CG_4", 16, 23, "CLK_CFG_UPDATE",
     "TOP_MUX_SPI3_BCLK_SHIFT", "CKSTA_REG", 1),
    ("CLK_CFG_7", "HWV_CG_4", 24, 31, "CLK_CFG_UPDATE1",
     "TOP_MUX_SPI4_BCLK_SHIFT", "CKSTA_REG1", 31),
    ("CLK_CFG_8", "HWV_CG_5", 0, 7, "CLK_CFG_UPDATE1",
     "TOP_MUX_SPI5_BCLK_SHIFT", "CKSTA_REG1", 30),
    ("CLK_CFG_8", "HWV_CG_5", 8, 15, "CLK_CFG_UPDATE1",
     "TOP_MUX_SPI6_BCLK_SHIFT", "CKSTA_REG1", 29),
    ("CLK_CFG_8", "HWV_CG_5", 16, 23, "CLK_CFG_UPDATE1",
     "TOP_MUX_SPI7_BCLK_SHIFT", "CKSTA_REG1", 28),
]
OFFSETS = {"CLK_CFG_UPDATE1": 0x8, "CLK_CFG_7": 0x80,
           "CLK_CFG_7_SET": 0x84, "CLK_CFG_7_CLR": 0x88,
           "CLK_CFG_8": 0x90, "CLK_CFG_8_SET": 0x94,
           "CLK_CFG_8_CLR": 0x98, "HWV_CG_4_SET": 0x20,
           "HWV_CG_4_CLR": 0x24, "HWV_CG_4_DONE": 0x1c10,
           "HWV_CG_5_SET": 0x28, "HWV_CG_5_CLR": 0x2c,
           "HWV_CG_5_DONE": 0x1c14, "CKSTA_REG1": 0x234}
UPD_SHIFTS = [27, 28, 29, 30, 0, 1, 2, 3]
# parent factor (root, div): rate = root/div, pinned exactly
FACTORS = {"tck_26m_mx9_ck": ("clk26m", 1),
           "univpll_d6_d4": ("univpll", 24),
           "univpll_d5_d4": ("univpll", 20),
           "mainpll_d4_d4": ("mainpll", 16),
           "univpll_d4_d4": ("univpll", 16),
           "mainpll_d6_d2": ("mainpll", 12),
           "univpll_192m_ck": ("univpll", 13),
           "univpll_d6_d2": ("univpll", 12)}


def check_texts(driver, header):
    ids = {k: int(v) for k, v in re.findall(
        r"#define (CLK_TOP_SPI\d_BCLK_SEL)\s+(\d+)", header)}
    if ids != {f"CLK_TOP_SPI{i}_BCLK_SEL": 27 + i for i in range(8)}:
        return f"spi ids drifted: {ids}"
    offs = {k: int(v, 16) for k, v in re.findall(
        r"#define (\w+)\s+(0x[0-9a-fA-F]+)\b", driver)}
    for k, v in OFFSETS.items():
        if offs.get(k) != v:
            return f"offset {k}={offs.get(k)} vendor {v:#x}"
    shifts = {k: int(v) for k, v in re.findall(
        r"#define (TOP_MUX_SPI\d_BCLK_SHIFT)\s+(\d+)", driver)}
    if [shifts.get(f"TOP_MUX_SPI{i}_BCLK_SHIFT")
            for i in range(8)] != UPD_SHIFTS:
        return f"update shifts drifted: {shifts}"
    m = re.search(r"spi0_b_parents\[\] = \{(.*?)\};", driver, re.S)
    if not m or re.findall(r'"(\w+)"', m.group(1)) != PARENTS:
        return "spi parent order drifted (selectable rate changed)"
    fac = {name: (root, int(div)) for name, root, div in
           re.findall(r'FACTOR\(\w+, "(\w+)", "(\w+)", 1, (\d+)\)',
                      driver)}
    for name, want in FACTORS.items():
        if fac.get(name) != want:
            return f"factor {name}={fac.get(name)} vendor {want}"
    rows = re.findall(
        r"MUX_GATE_HWV_FENC_CLR_SET_UPD\(CLK_TOP_SPI(\d)_BCLK_SEL,\s*"
        r'"spi\d_b_sel", spi0_b_parents,\s*(\w+), \w+, \w+,\s*'
        r"(\w+)_DONE, \w+, \w+,\s*(\d+), 3, (\d+), (\w+),\s*"
        r"(\w+), (\w+), (\d+)\)", driver)
    got = [(cfg, cg, int(sh), int(g), upd, ush, ck, int(cks))
           for _i, cfg, cg, sh, g, upd, ush, ck, cks in rows]
    if [int(r[0]) for r in rows] != list(range(8)) or got != SPI:
        return f"spi HWV tuples drifted: {got}"
    if re.search(r"\.rate\s*=|CLK_FIXED", driver):
        return "invented rate/fixed-clock in driver"
    return None


def oracle_check(root):
    """Cross-check pinned tuples against in-repo oracle patches."""
    def read(pat):
        hits = glob.glob(str(root / "patches/rodin" / pat))
        return pathlib.Path(hits[0]).read_text() if hits else ""
    p9, p10, p57 = read("0009*"), read("0010*"), read("0057*")
    if not (p9 and p10 and p57):
        return "oracle patches 0009/0010/0057 missing"
    for i in range(8):
        if f"#define CLK_TOP_SPI{i}_BCLK_SEL {27 + i}" not in p9:
            return f"oracle 0009 id spi{i} mismatch"
        m = re.search(rf"spi{i}_b_parents\[\] = \{{(.*?)\}};",
                      p10, re.S)
        if not m or re.findall(r'"(\w+)"', m.group(1)) != PARENTS:
            return f"oracle 0010 parents spi{i} mismatch"
        if f'"spi{i}_b_sel"' not in p57:
            return f"oracle 0057 spi{i} HWV entry missing"
    return None


def main():
    driver = (ROOT / "drivers/clk/mediatek/clk-mt6899.c").read_text()
    header = (ROOT / "include/dt-bindings/clock/mt6899-clk.h").read_text()
    err = check_texts(driver, header) or oracle_check(ROOT)
    if err:
        print(f"FAIL: {err}")
        return 1
    print("PASS: spi0..7 HWV muxes ids 27..34 exact vs oracle "
          "0009/0010/0057, parents=factors, no invented rate")
    return 0


if __name__ == "__main__":
    sys.exit(main())
