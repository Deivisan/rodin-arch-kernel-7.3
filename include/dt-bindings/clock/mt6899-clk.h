/* SPDX-License-Identifier: (GPL-2.0 OR MIT) */
/*
 * MT6899 topckgen clock ids - subset actually described by
 * drivers/clk/mediatek/clk-mt6899.c. Mux ids are vendor-verbatim
 * from kernel_device_modules-6.6/include/dt-bindings/clock/
 * mt6899-clk.h (245 top clocks); unlisted ids are intentionally
 * absent until their mux/gate tables are ported from that
 * source, not guessed.
 *
 * Factor ids below are DERIVED, not vendor-verbatim: 113 +
 * top_divs[] index (84 muxes + 29 composites precede 132
 * factors), as recorded in patches/rodin/0026 and anchored by
 * the measured CLK_TOP_MAINPLL_D4=115, CLK_TOP_MAINPLL_D4_D2=116
 * and CLK_TOP_UNIVPLL_D6=140. Only the factors the driver
 * registers are listed; osc_d4/d8/d20 (derived 182/185/187)
 * join when their ulposc root is verified. Do not renumber:
 * consumers may already reference the anchored ids.
 */
#ifndef _DT_BINDINGS_CLOCK_MT6899_H
#define _DT_BINDINGS_CLOCK_MT6899_H

#define CLK_TOP_AXI_SEL			0
#define CLK_TOP_P_FAXI_SEL		1
#define CLK_TOP_UART_SEL		26
/* 27 CLK_TOP_SPI0_BCLK_SEL: HW-voter mux gate, hole for now */

#define CLK_TOP_MAINPLL_D4_D4		117
#define CLK_TOP_MAINPLL_D5_D4		121
#define CLK_TOP_MAINPLL_D5_D8		122
#define CLK_TOP_MAINPLL_D6_D2		124
#define CLK_TOP_MAINPLL_D7_D2		127
#define CLK_TOP_MAINPLL_D7_D4		128
#define CLK_TOP_MAINPLL_D7_D8		129
#define CLK_TOP_UNIVPLL_D4_D4		135
#define CLK_TOP_UNIVPLL_D5_D4		139
#define CLK_TOP_UNIVPLL_D6_D2		141
#define CLK_TOP_UNIVPLL_D6_D4		142
#define CLK_TOP_UNIVPLL_D6_D8		143
#define CLK_TOP_UNIVPLL_192M		146
#define CLK_TOP_TCK_26M_MX9		177

#define CLK_TOP_NR_CLK			245

/*
 * apmixedsys PLL ids - described by
 * drivers/clk/mediatek/clk-mt6899-apmixedsys.c. New upstream
 * ids from the stage16 series (0011 + 0056): vendor numeric
 * ids are not in the reference corpus. 0..5 are PLL_SETCLR
 * (plain set/clr enable), 6..10 are PLL_HWV_SETCLR and stay
 * unregistered holes without a mediatek,hardware-voter
 * phandle. Order is binding ABI: do not renumber.
 */
#define CLK_APMIXED_APLL2		0
#define CLK_APMIXED_APLL1		1
#define CLK_APMIXED_EMIPLL2		2
#define CLK_APMIXED_MSDCPLL		3
#define CLK_APMIXED_EMIPLL		4
#define CLK_APMIXED_ADSPPLL		5
#define CLK_APMIXED_MAINPLL		6
#define CLK_APMIXED_UNIVPLL		7
#define CLK_APMIXED_MMPLL		8
#define CLK_APMIXED_IMGPLL		9
#define CLK_APMIXED_TVDPLL		10
#define CLK_APMIXED_NR_CLK		11

#endif /* _DT_BINDINGS_CLOCK_MT6899_H */
