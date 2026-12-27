#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed HW-CCF CG_9 voter gate: apmixedsys PLLs (HW=0).

The DTS gate (check-rodin-hw-ccf-voter.py) pins the hw_ccf syscon
disabled and the provider gate pins the CG_9 reg *sequence*, but
neither pins the vote contract itself, so all of these passed:

* mainpll/univpll CG_9 bits swapped (8<->3): unique bits, wrong
  channel -- prepare votes the other PLL on, DONE acks it, and the
  requested PLL may stay off under another master (modem/fw);
* HWV_CG_9_DONE 0x1c24 -> 0x1c20: ack read from the wrong group,
  prepare can succeed on a foreign DONE bit;
* prepare poll timeout 10000 -> 0 us: ack window gone;
* CG_9 SET write error ignored: no vote cast, yet DONE (the
  aggregated status, possibly another voter's) still acks.

Pin exactly: SET/CLR/DONE offsets, per-PLL voter bit (vendor
PLL_HWV_SETCLR), SET error returned before the DONE poll, poll
condition + 10/10000 us window in prepare and unprepare, vote
withdrawn on prepare failure, CLR retry+warn, is_prepared error
reads as not-prepared. NAO-FLASHABLE; credits no HW cell.

Usage: check-mt6899-hwv-cg9-pll.py [tree-root]
"""
import pathlib
import re
import sys

OFFSETS = {"HWV_CG_9_SET": 0x48, "HWV_CG_9_CLR": 0x4C,
           "HWV_CG_9_DONE": 0x1C24}
# name -> (id suffix, CG_9 voter bit), vendor PLL_HWV_SETCLR.
PLLS = {"mainpll": ("MAINPLL", 8), "univpll": ("UNIVPLL", 3),
        "mmpll": ("MMPLL", 7), "imgpll": ("IMGPLL", 10),
        "tvdpll": ("TVDPLL", 4)}


def _body(text, fn):
    m = re.search(rf"\b{fn}\(struct clk_hw \*hw\)\n\{{(.*?)\n\}}",
                  text, re.S)
    return m.group(1) if m else None


def check_text(drv):
    errs = []
    drv = re.sub(r"/\*.*?\*/", "", drv, flags=re.S)

    defs = re.findall(r"#define (HWV_CG_9_\w+)\s+(0x[0-9a-fA-F]+)", drv)
    if dict((k, int(v, 16)) for k, v in defs) != OFFSETS \
            or len(defs) != len(OFFSETS):
        errs.append(f"CG_9 offsets {defs}, want exactly "
                    f"{[(k, hex(v)) for k, v in OFFSETS.items()]}")

    tbl_m = re.search(r"apmixed_hwv_plls\[\] = \{(.*?)\n\};", drv, re.S)
    if not tbl_m:
        return errs + ["apmixed_hwv_plls[] table missing"]
    rows = re.findall(
        r"\.id = CLK_APMIXED_(\w+),\s+\.name = \"(\w+)\","
        r"[^}]*?\.pll_en_bit = (\d+),[^}]*?\.ops = &(\w+),",
        tbl_m.group(1), re.S)
    got = {name: (ids, int(bit)) for ids, name, bit, _ops in rows}
    if got != PLLS or len(rows) != len(PLLS):
        errs.append(f"CG_9 channels {got}, want {PLLS} "
                    "(swapped/duplicated bit votes the wrong PLL)")
    if any(ops != "mt6899_hwv_pll_ops" for *_r, ops in rows):
        errs.append("HWV PLL without mt6899_hwv_pll_ops")

    prep = _body(drv, "mt6899_hwv_pll_prepare")
    if prep is None:
        errs.append("mt6899_hwv_pll_prepare missing")
    else:
        seq = ["regmap_write(hwv->hwv_regmap, HWV_CG_9_SET,",
               "if (ret)\n\t\treturn ret;",
               "regmap_read_poll_timeout(hwv->hwv_regmap, "
               "HWV_CG_9_DONE,",
               "val & BIT(hwv->pll.data->pll_en_bit),",
               "10, 10000);",
               "if (ret) {",
               "mt6899_hwv_vote_clr(hwv);",
               "return ret;"]
        pos = [prep.find(s) for s in seq[:-1]] + \
            [prep.rfind(seq[-1])]
        if -1 in pos or pos != sorted(pos):
            errs.append("prepare contract drifted: want SET write, "
                        "error returned, DONE poll bit-set "
                        "10/10000us, vote withdrawn on failure, "
                        f"in order; positions {pos}")
        if prep.count("10, 10000);") != 1:
            errs.append("prepare poll window not exactly 10/10000us")

    unprep = _body(drv, "mt6899_hwv_pll_unprepare")
    if unprep is None:
        errs.append("mt6899_hwv_pll_unprepare missing")
    else:
        seq = ["mt6899_hwv_vote_clr(hwv);",
               "regmap_read_poll_timeout(hwv->hwv_regmap, "
               "HWV_CG_9_DONE,",
               "!(val & BIT(hwv->pll.data->pll_en_bit)),",
               "10, 10000);"]
        pos = [unprep.find(s) for s in seq]
        if -1 in pos or pos != sorted(pos):
            errs.append("unprepare contract drifted: want CLR vote "
                        "then DONE poll bit-clear 10/10000us; "
                        f"positions {pos}")

    clr_m = re.search(r"mt6899_hwv_vote_clr\(struct mt6899_hwv_pll "
                      r"\*hwv\)\n\{(.*?)\n\}", drv, re.S)
    clr = clr_m.group(1) if clr_m else ""
    if clr.count("regmap_write(hwv->hwv_regmap, HWV_CG_9_CLR,") != 2 \
            or "vote may leak" not in clr:
        errs.append("vote_clr must retry the CLR write once and "
                    "warn on leak (unprepare cannot return error)")

    isprep = _body(drv, "mt6899_hwv_pll_is_prepared")
    if isprep is None or "regmap_read(hwv->hwv_regmap, " \
            "HWV_CG_9_DONE, &val))" not in isprep \
            or "return 0;" not in isprep \
            or "return !!(val & BIT(hwv->pll.data->pll_en_bit))" \
            not in isprep:
        errs.append("is_prepared must read DONE and fail closed "
                    "(error = not prepared)")

    ops_m = re.search(r"struct clk_ops mt6899_hwv_pll_ops = "
                      r"\{(.*?)\};", drv, re.S)
    if not ops_m or ".set_rate" in ops_m.group(1) \
            or ".determine_rate" in ops_m.group(1):
        errs.append("hwv ops must not set/determine rate: voter "
                    "arbitrates on/off under other masters")
    return errs


def main(argv):
    root = pathlib.Path(argv[1]) if len(argv) > 1 else \
        pathlib.Path(__file__).resolve().parent.parent
    rel = "drivers/clk/mediatek/clk-mt6899-apmixedsys.c"
    try:
        drv = (root / rel).read_text()
    except OSError as exc:
        print(f"FAIL hwv CG_9: {exc}")
        return 1
    errs = check_text(drv)
    for e in errs:
        print(f"FAIL hwv CG_9: {e}")
    if errs:
        return 1
    print("PASS hwv CG_9 voter contract (offsets 0x48/0x4c/0x1c24, "
          "5 channels exact, SET err returned, DONE ack poll "
          "10/10000us, rollback+CLR retry)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
