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

#endif /* _DT_BINDINGS_CLOCK_MT6899_H */
