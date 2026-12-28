/* SPDX-License-Identifier: (GPL-2.0 OR MIT) */
/*
 * MT6899 pericfg_ao clock ids (mediatek,mt6899-pericfg_ao,
 * pericfg_ao_clk in mt6899-clocks.dtsi).
 *
 * Only the id actually consumed in tree is listed:
 * CLK_PERAOP_DMA_B_I2C=38 is the vendor name/value carried
 * by the i2c consumers in mt6899-i2c-spi.dtsi (clock-names
 * "dma"). There is no pericfg clock driver in 7.3 yet and
 * the provider node stays status = "disabled"
 * (NAO-FLASHABLE, HW=0), so no *_NR_CLK or gate table is
 * invented here: an unlisted id is an orphan until its
 * vendor gate entry is ported. Do not renumber.
 */
#ifndef _DT_BINDINGS_CLOCK_MT6899_PERICFG_H
#define _DT_BINDINGS_CLOCK_MT6899_PERICFG_H

#define CLK_PERAOP_DMA_B_I2C		38

#endif /* _DT_BINDINGS_CLOCK_MT6899_PERICFG_H */
