/* SPDX-License-Identifier: (GPL-2.0 OR MIT) */
/*
 * MT6899 topckgen clock ids - subset actually described by
 * drivers/clk/mediatek/clk-mt6899.c. Mux ids are vendor-verbatim
 * from kernel_device_modules-6.6/include/dt-bindings/clock/
 * mt6899-clk.h (245 top clocks); unlisted ids are intentionally
 * absent until their mux/gate tables are ported from that
 * source, not guessed. Boot-fabric subset ids 2,3,4,14,15,
 * 16,17,18,20,23,24,25 (patches/rodin/0009+0010) joins
 * 0,1,26..34: every parent is a factor below, so no mux
 * is published with an orphan parent. Factor ids 116,120,123,125
 * are the 0009/0056 values, in the
 * same sequence as the already-audited 117,121,122,124,
 * 127,128,129 around them.
 *
 * Factor ids: mainpll/univpll below match the vendor
 * header values read in kernel_device_modules-6.6
 * include/dt-bindings/clock/mt6899-clk.h (lane 10 audit).
 * The tail ids are vendor-verbatim from that header:
 * CLK_TOP_TCK_26M_MX9=176 (lane 03 derived 177 -- off by
 * one, corrected here), CLK_TOP_OSC_D4=181, OSC_D8=184,
 * OSC_D20=186 (patches/rodin/0056 derived 182/185/187 --
 * also off by one; vendor wins). Only the factors the
 * driver registers are listed. Do not renumber.
 */
#ifndef _DT_BINDINGS_CLOCK_MT6899_H
#define _DT_BINDINGS_CLOCK_MT6899_H

#define CLK_TOP_AXI_SEL			0
#define CLK_TOP_P_FAXI_SEL		1
#define CLK_TOP_U_FAXI_SEL		2
#define CLK_TOP_PEXTP_FAXI_SEL		3
#define CLK_TOP_BUS_AXIMEM_SEL		4
#define CLK_TOP_ATB_SEL			14
#define CLK_TOP_CIRQ_SEL		15
#define CLK_TOP_EFUSE_SEL		16
#define CLK_TOP_MCU_L3GIC_SEL		17
#define CLK_TOP_MCU_INFRA_SEL		18
#define CLK_TOP_TL_SEL			20
#define CLK_TOP_MFG_REF_SEL		23
#define CLK_TOP_MFGSC_REF_SEL		24
#define CLK_TOP_MFG_EB_SEL		25
#define CLK_TOP_UART_SEL		26
#define CLK_TOP_SPI0_BCLK_SEL		27
#define CLK_TOP_SPI1_BCLK_SEL		28
#define CLK_TOP_SPI2_BCLK_SEL		29
#define CLK_TOP_SPI3_BCLK_SEL		30
#define CLK_TOP_SPI4_BCLK_SEL		31
#define CLK_TOP_SPI5_BCLK_SEL		32
#define CLK_TOP_SPI6_BCLK_SEL		33
#define CLK_TOP_SPI7_BCLK_SEL		34

#define CLK_TOP_MAINPLL_D4_D2		116
#define CLK_TOP_MAINPLL_D4_D4		117
#define CLK_TOP_MAINPLL_D5_D2		120
#define CLK_TOP_MAINPLL_D5_D4		121
#define CLK_TOP_MAINPLL_D5_D8		122
#define CLK_TOP_MAINPLL_D6		123
#define CLK_TOP_MAINPLL_D6_D2		124
#define CLK_TOP_MAINPLL_D6_D4		125
#define CLK_TOP_MAINPLL_D7_D2		127
#define CLK_TOP_MAINPLL_D7_D4		128
#define CLK_TOP_MAINPLL_D7_D8		129
#define CLK_TOP_UNIVPLL_D4_D4		135
#define CLK_TOP_UNIVPLL_D5_D4		139
#define CLK_TOP_UNIVPLL_D6_D2		141
#define CLK_TOP_UNIVPLL_D6_D4		142
#define CLK_TOP_UNIVPLL_D6_D8		143
#define CLK_TOP_UNIVPLL_192M		146
#define CLK_TOP_TCK_26M_MX9		176
#define CLK_TOP_OSC_D4			181
#define CLK_TOP_OSC_D8			184
#define CLK_TOP_OSC_D20			186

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
