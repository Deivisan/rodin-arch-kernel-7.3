#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""MT6899 clock-provider invariants (kernel 7.3 rodin, NAO-FLASHABLE).

Fail-closed audit, no HW: provider ids unique/bounded per
controller, every table registered exactly once in probe, the
topckgen defer guard precedes any allocation/registration, all
clock-controller DT nodes stay disabled, the hardware-voter
phandle exists only on topckgen+apmixedsys (binding allOf), and the defconfig keeps the
provider built-in. Exit 1 on any violation.

Usage: check-rodin-clocks-provider.py [tree-root]
"""
import pathlib
import re
import sys

ROOT = (pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1
        else pathlib.Path(__file__).resolve().parent.parent)
fails = []


def chk(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails.append(name)


def rd(rel):
    return (ROOT / rel).read_text()


hdr = rd("include/dt-bindings/clock/mt6899-clk.h")
mmsys_hdr = rd("include/dt-bindings/clock/mt6899-mmsys-clk.h")
top = rd("drivers/clk/mediatek/clk-mt6899.c")
apm = rd("drivers/clk/mediatek/clk-mt6899-apmixedsys.c")
dts = rd("arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi")
defconfig = rd("arch/arm64/configs/rodin_defconfig")
binding = rd("Documentation/devicetree/bindings/clock/"
             "mediatek,mt6899-clock.yaml")

# --- ids unique and bounded, per provider namespace
for prefix, nr_name in (("CLK_TOP_", "CLK_TOP_NR_CLK"),
                        ("CLK_APMIXED_", "CLK_APMIXED_NR_CLK")):
    nr = int(re.search(r"#define %s\s+(\d+)" % nr_name, hdr).group(1))
    ids = [int(v) for k, v in
           re.findall(r"#define (%s\w+)\s+(\d+)" % prefix, hdr)
           if k != nr_name]
    chk("%s ids unique (%d) and < %s=%d" % (prefix, len(ids), nr_name, nr),
        len(ids) == len(set(ids)) and all(0 <= i < nr for i in ids))
for label in ("CLK_MMSYS0_", "CLK_MMSYS1_", "CLK_OVLSYS_"):
    ids = [int(v) for _, v in
           re.findall(r"#define (%s\w+)\s+(\d+)" % label, mmsys_hdr)]
    chk("%s ids unique (%d)" % (label, len(ids)),
        bool(ids) and len(ids) == len(set(ids)))

# --- probe registers each table exactly once (regression: the
# duplicated hwv/alloc/factors/muxes block leaked clk_data and
# re-registered the same names/ids a second time)
probe = top[top.index("clk_mt6899_top_probe"):]
for token in ("mtk_alloc_clk_data(CLK_TOP_NR_CLK)",
              "mtk_clk_register_factors(top_divs",
              "mtk_clk_register_muxes(dev, top_muxes",
              "mtk_clk_register_muxes(dev, top_hwv_muxes",
              "of_clk_add_hw_provider("):
    chk("topckgen probe: %s exactly once" % token,
        probe.count(token) == 1)
chk("topckgen defer guard precedes alloc/register/provider",
    0 < probe.index("-EPROBE_DEFER")
    < probe.index("mtk_alloc_clk_data")
    < probe.index("of_clk_add_hw_provider"))
chk("topckgen parents guard still closed (return false)",
    "mt6899_top_parents_registered(void)\n{\n\treturn false;" in top)
chk("apmixedsys voter resolved before PLL registration",
    apm.index("mtk_clk_get_hwv_regmap")
    < apm.index("mtk_clk_register_plls(&pdev"))
chk("apmixedsys alloc/provider exactly once",
    apm.count("mtk_alloc_clk_data(CLK_APMIXED_NR_CLK)") == 1
    and apm.count("of_clk_add_hw_provider(") == 1)

# --- DT fail-closed: 7 controller nodes, all disabled, no okay,
# voter phandle only on topckgen+apmixedsys (binding allOf;
# spi0_b_sel CG_3 + PLLs CG_9, lane15/16)
chk("clocks dtsi: 7 nodes disabled, none okay",
    dts.count('status = "disabled"') == 7
    and 'status = "okay"' not in dts)
# Regressao lane3: checker orfao de CI pinava count==1 (so
# apmixedsys) e reprovava a main apos o voter do topckgen
# (spi0_b_sel CG_3) pousar no DTS+binding sem atualizar aqui.
chk("clocks dtsi: hardware-voter only on topckgen+apmixedsys",
    dts.count("mediatek,hardware-voter = <&hw_ccf>;") == 2
    and dts.count("mediatek,hardware-voter =") == 2)
for compat in ("mediatek,mt6899-topckgen",
               "mediatek,mt6899-infra_infracfg_ao_reg",
               "mediatek,mt6899-apmixedsys",
               "mediatek,mt6899-pericfg_ao"):
    chk("binding+DTS agree on %s" % compat,
        compat in binding and compat in dts)
chk("defconfig: CONFIG_COMMON_CLK_MT6899=y (built-in provider)",
    re.search(r"^CONFIG_COMMON_CLK_MT6899=y$", defconfig, re.M)
    is not None)

print("RESULT %s fails=%d" % ("FAIL" if fails else "PASS", len(fails)))
sys.exit(1 if fails else 0)
