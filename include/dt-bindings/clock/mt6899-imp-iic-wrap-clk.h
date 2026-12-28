/* SPDX-License-Identifier: (GPL-2.0 OR MIT) */
/*
 * MT6899 imp_iic_wrap clock ids (mediatek,mt6899-imp_iic_wrap_*,
 * imp_iic_wrap_*_clk in mt6899-i2c-spi.dtsi).
 *
 * Only the ids actually consumed in tree are listed: each
 * wrap feeds the "main" clock (clock-names) of one i2c bus
 * (c/s/w = 1, n = 3). Macro names are derived from the
 * consuming clock-name, not vendor gate names (same rule
 * as mt6899-mmsys-clk.h). There is no imp_iic_wrap clock
 * driver in 7.3 yet and every provider node stays
 * status = "disabled" (NAO-FLASHABLE, HW=0), so no
 * *_NR_CLK or gate table is invented here: an unlisted id
 * is an orphan until its vendor gate entry is ported.
 * Do not renumber.
 */
#ifndef _DT_BINDINGS_CLOCK_MT6899_IMP_IIC_WRAP_H
#define _DT_BINDINGS_CLOCK_MT6899_IMP_IIC_WRAP_H

#define CLK_IMP_IIC_WRAP_C_MAIN		1
#define CLK_IMP_IIC_WRAP_S_MAIN		1
#define CLK_IMP_IIC_WRAP_W_MAIN		1
#define CLK_IMP_IIC_WRAP_N_MAIN		3

#endif /* _DT_BINDINGS_CLOCK_MT6899_IMP_IIC_WRAP_H */
