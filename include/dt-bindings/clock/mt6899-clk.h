/* SPDX-License-Identifier: (GPL-2.0 OR MIT) */
/*
 * MT6899 topckgen clock ids - subset actually described by
 * drivers/clk/mediatek/clk-mt6899.c. Ids are vendor-verbatim from
 * kernel_device_modules-6.6/include/dt-bindings/clock/mt6899-clk.h
 * (245 top clocks); unlisted ids are intentionally absent until
 * their mux/gate tables are ported from that source, not guessed.
 */
#ifndef _DT_BINDINGS_CLOCK_MT6899_H
#define _DT_BINDINGS_CLOCK_MT6899_H

#define CLK_TOP_AXI_SEL			0
#define CLK_TOP_P_FAXI_SEL		1
#define CLK_TOP_UART_SEL		26
#define CLK_TOP_SPI0_BCLK_SEL		27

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
