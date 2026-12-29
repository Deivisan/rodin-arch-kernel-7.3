#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""MT6899 clock-provider invariants (kernel 7.3 rodin, NAO-FLASHABLE).

Fail-closed audit, no HW: provider ids unique/bounded and
exact per controller (DT ABI, do not renumber), every table
registered exactly once in probe, the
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

# --- ids exactos (ABI DT): unico+limitado nao pega swap/renumerar
# (noite-1109-c3/03: MAINPLL_D4_D4 117<->121, MAINPLL 6<->UNIVPLL 7
# e MMSYS1_DSI_DIGITAL 53->54 passavam rc0). Headers dizem "do not
# renumber" (vendor-verbatim/consumer specifiers); mapa fechado --
# id novo exige atualizar aqui junto, nunca entra/renumera calado.
_EXACT_IDS = {
    "CLK_TOP_AXI_SEL": 0, "CLK_TOP_P_FAXI_SEL": 1,
    "CLK_TOP_U_FAXI_SEL": 2, "CLK_TOP_PEXTP_FAXI_SEL": 3,
    "CLK_TOP_BUS_AXIMEM_SEL": 4, "CLK_TOP_ATB_SEL": 14,
    "CLK_TOP_CIRQ_SEL": 15, "CLK_TOP_EFUSE_SEL": 16,
    "CLK_TOP_MCU_L3GIC_SEL": 17, "CLK_TOP_MCU_INFRA_SEL": 18,
    "CLK_TOP_TL_SEL": 20, "CLK_TOP_MFG_REF_SEL": 23,
    "CLK_TOP_MFGSC_REF_SEL": 24, "CLK_TOP_MFG_EB_SEL": 25,
    "CLK_TOP_UART_SEL": 26, "CLK_TOP_SPI0_BCLK_SEL": 27,
    "CLK_TOP_SPI1_BCLK_SEL": 28, "CLK_TOP_SPI2_BCLK_SEL": 29,
    "CLK_TOP_SPI3_BCLK_SEL": 30, "CLK_TOP_SPI4_BCLK_SEL": 31,
    "CLK_TOP_SPI5_BCLK_SEL": 32, "CLK_TOP_SPI6_BCLK_SEL": 33,
    "CLK_TOP_SPI7_BCLK_SEL": 34, "CLK_TOP_MAINPLL_D4_D2": 116,
    "CLK_TOP_MAINPLL_D4_D4": 117, "CLK_TOP_MAINPLL_D5_D2": 120,
    "CLK_TOP_MAINPLL_D5_D4": 121, "CLK_TOP_MAINPLL_D5_D8": 122,
    "CLK_TOP_MAINPLL_D6": 123, "CLK_TOP_MAINPLL_D6_D2": 124,
    "CLK_TOP_MAINPLL_D6_D4": 125, "CLK_TOP_MAINPLL_D7_D2": 127,
    "CLK_TOP_MAINPLL_D7_D4": 128, "CLK_TOP_MAINPLL_D7_D8": 129,
    "CLK_TOP_UNIVPLL_D4_D4": 135, "CLK_TOP_UNIVPLL_D5_D4": 139,
    "CLK_TOP_UNIVPLL_D6_D2": 141, "CLK_TOP_UNIVPLL_D6_D4": 142,
    "CLK_TOP_UNIVPLL_D6_D8": 143, "CLK_TOP_UNIVPLL_192M": 146,
    "CLK_TOP_TCK_26M_MX9": 176, "CLK_TOP_OSC_D4": 181,
    "CLK_TOP_OSC_D8": 184, "CLK_TOP_OSC_D20": 186,
    "CLK_TOP_NR_CLK": 245,
    "CLK_APMIXED_APLL2": 0, "CLK_APMIXED_APLL1": 1,
    "CLK_APMIXED_EMIPLL2": 2, "CLK_APMIXED_MSDCPLL": 3,
    "CLK_APMIXED_EMIPLL": 4, "CLK_APMIXED_ADSPPLL": 5,
    "CLK_APMIXED_MAINPLL": 6, "CLK_APMIXED_UNIVPLL": 7,
    "CLK_APMIXED_MMPLL": 8, "CLK_APMIXED_IMGPLL": 9,
    "CLK_APMIXED_TVDPLL": 10, "CLK_APMIXED_NR_CLK": 11,
}
chk("mt6899-clk.h ids exact (DT ABI, no renumber/swap)",
    {k: int(v) for k, v in
     re.findall(r"#define (CLK_(?:TOP|APMIXED)_\w+)\s+(\d+)", hdr)}
    == _EXACT_IDS)
chk("mt6899-mmsys-clk.h ids exact (DT ABI, no renumber)",
    {k: int(v) for k, v in
     re.findall(r"#define (CLK_(?:MMSYS0|MMSYS1|OVLSYS)_\w+)\s+(\d+)",
                mmsys_hdr)}
    == {"CLK_MMSYS0_DISP_MUTEX": 3, "CLK_MMSYS1_DISP_MUTEX": 3,
        "CLK_MMSYS1_DISP_DSC": 21, "CLK_MMSYS1_DSI_ENGINE": 29,
        "CLK_MMSYS1_DSI_DIGITAL": 53, "CLK_OVLSYS_DISP_MUTEX": 7,
        "CLK_OVLSYS_DISP_OVL": 9})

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

# --- apmixedsys prepare/unprepare/is_prepared exact sequence:
# rates gate pins only recalc/determine/set_rate in the ops, and
# the apmixedsys test pins only substring presence, so swapping
# .unprepare plain<->hwv, SET->CLR in plain prepare, CLR->SET in
# plain unprepare, inverting the prepare poll or returning 1 on
# a hwv is_prepared regmap error all passed (noite-0453/01).
# Plain PLLs vote via PLL_EN_SET/CLR on base_addr; HW-voter PLLs
# via CG_9 SET/CLR/DONE on hwv_regmap -- never crossed.
_apm_nc = re.sub(r"/\*.*?\*/", "", apm, flags=re.S)
for _ops, _pfx, _rate in (
        ("mt6899_pll_ops", "mt6899_pll",
         [("determine_rate", "mtk_pll_determine_rate"),
          ("set_rate", "mtk_pll_set_rate")]),
        # HW-voter CG_9: sem determine/set_rate (rate nao
        # arbitrado pelo voter; PCW direto sob outros masters)
        ("mt6899_hwv_pll_ops", "mt6899_hwv_pll", [])):
    _m = re.search(rf"struct clk_ops {_ops} = \{{(.*?)\}};",
                   _apm_nc, re.S)
    chk(f"{_ops}: is_prepared/prepare/unprepare exact",
        _m is not None and re.findall(r"\.(\w+) = (\w+),",
                                      _m.group(1)) == [
            ("is_prepared", f"{_pfx}_is_prepared"),
            ("prepare", f"{_pfx}_prepare"),
            ("unprepare", f"{_pfx}_unprepare"),
            ("recalc_rate", "mtk_pll_recalc_rate")] + _rate)
_REG = r"\b(PLL_EN_SET|PLL_EN_CLR|PLL_EN|HWV_CG_9_SET|HWV_CG_9_CLR|HWV_CG_9_DONE)\b"
_EXPECTED_SEQ = {
    "mt6899_pll_is_prepared": ["PLL_EN"],
    "mt6899_pll_prepare": ["PLL_EN_SET", "PLL_EN", "PLL_EN_CLR"],
    "mt6899_pll_unprepare": ["PLL_EN_CLR"],
    "mt6899_hwv_pll_is_prepared": ["HWV_CG_9_DONE"],
    # CLR virou helper mt6899_hwv_vote_clr (retry+warn): corpos
    # so SET/DONE e DONE; helper pinado abaixo.
    "mt6899_hwv_pll_prepare": ["HWV_CG_9_SET", "HWV_CG_9_DONE"],
    "mt6899_hwv_pll_unprepare": ["HWV_CG_9_DONE"],
}
_bodies = {}
for _fn, _seq in _EXPECTED_SEQ.items():
    _m = re.search(rf"\b{_fn}\(struct clk_hw \*hw\)\n\{{(.*?)\n\}}",
                   _apm_nc, re.S)
    _bodies[_fn] = _m.group(1) if _m else ""
    chk(f"{_fn}: reg sequence exact {_seq}",
        _m is not None
        and re.findall(_REG, _bodies[_fn]) == _seq)
chk("hwv vote_clr helper: CLR retry+warn, chamado prepare/unprepare",
    _apm_nc.count("regmap_write(hwv->hwv_regmap, HWV_CG_9_CLR,") == 2
    and "vote may leak" in _apm_nc
    and "mt6899_hwv_vote_clr(hwv);" in _bodies["mt6899_hwv_pll_prepare"]
    and _bodies["mt6899_hwv_pll_unprepare"].index(
        "mt6899_hwv_vote_clr(hwv);")
    < _bodies["mt6899_hwv_pll_unprepare"].index("HWV_CG_9_DONE"))
chk("plain prepare poll waits bit set, hwv unprepare waits clear",
    "val & BIT(pll->data->pll_en_bit)" in _bodies["mt6899_pll_prepare"]
    and "!(val" not in _bodies["mt6899_pll_prepare"]
    and "val & BIT(hwv->pll.data->pll_en_bit)"
        in _bodies["mt6899_hwv_pll_prepare"]
    and "!(val" not in _bodies["mt6899_hwv_pll_prepare"]
    and "!(val & BIT(hwv->pll.data->pll_en_bit))"
        in _bodies["mt6899_hwv_pll_unprepare"])
chk("is_prepared fail-closed: plain reads PLL_EN bit, hwv err=0",
    "return !!(readl(pll->base_addr + PLL_EN)"
        in _bodies["mt6899_pll_is_prepared"]
    and "return 0;" in _bodies["mt6899_hwv_pll_is_prepared"]
    and "return !!(val & BIT(hwv->pll.data->pll_en_bit))"
        in _bodies["mt6899_hwv_pll_is_prepared"])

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
