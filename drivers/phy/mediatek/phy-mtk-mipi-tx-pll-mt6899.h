/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 MIPI TX D-PHY PLL sequence -- rodin Linux 7.3.
 *
 * NAO-FLASHABLE.  Sequence transcribed 2026-12-26 from vendor
 * kleaf-166-v2 mtk_mipi_tx.c: mt6899_mipitx_data uses
 * pll_prepare/unprepare_mt6989, _dsi_get_pcw[_khz]_mt6989 and
 * MIPITX_DPHY; prepare calls pll_dphy_config_mt6989, unprepare
 * calls pll_dphy_deconfig_mt6985.  Offsets/fields below are
 * vendor-verbatim.  This file only *builds* the step list as
 * pure data: nothing here writes a register.  Executing it
 * needs the DSI host, dispsys select (0121), clk26m and a
 * measured panel bring-up with explicit OK.
 */
#ifndef _PHY_MTK_MIPI_TX_PLL_MT6899_H_
#define _PHY_MTK_MIPI_TX_PLL_MT6899_H_

#include <linux/bits.h>
#include <linux/types.h>

#define MT6899_MIPITX_LANE_CON		0x0004U
#define MT6899_MIPITX_VOLTAGE_SEL	0x0008U
#define MT6899_MIPITX_PRESERVED		0x000cU
#define MT6899_MIPITX_PLL_PWR		0x0028U
#define MT6899_MIPITX_PLL_CON0		0x002cU /* PCW */
#define MT6899_MIPITX_PLL_CON1		0x0030U
#define MT6899_MIPITX_PLL_CON4		0x003cU
#define MT6899_MIPITX_SW_CTRL_CON4	0x0050U

#define MT6899_FLD_PRD_REF_SEL		(0x3fU << 0)
#define MT6899_FLD_PLL_FBSEL		(0x1U << 13)
#define MT6899_FLD_PLL_POSDIV		(0x7U << 8)
#define MT6899_FLD_PLL_DIV3_EN		(0x1U << 28)
#define MT6899_RG_PLL_EN		BIT(0)
#define MT6899_RG_PLL_SDM_SSC_EN	BIT(1)
#define MT6899_RG_PLL_SDM_PCW_CHG	BIT(2)
#define MT6899_AD_PLL_SDM_PWR_ON	BIT(0)
#define MT6899_AD_PLL_SDM_ISO_EN	BIT(1)

enum mt6899_mipi_pll_op {
	MT6899_PLL_WRITE = 0,	/* writel(value, base + reg) */
	MT6899_PLL_UPDATE,	/* (old & ~mask) | value */
	MT6899_PLL_SET,		/* old | value */
	MT6899_PLL_CLEAR,	/* old & ~value */
	MT6899_PLL_DELAY_US,	/* usleep_range(value, value2) */
};

struct mt6899_mipi_pll_step {
	enum mt6899_mipi_pll_op op;
	u32 reg;
	u32 mask;
	u32 value;
	u32 value2; /* delay upper bound */
};

/* Vendor rate floor: below 125 Mbps config returns -EINVAL. */
#define MT6899_MIPI_PLL_MIN_RATE_MBPS	125U
#define MT6899_MIPI_PLL_REF_MHZ		26U
/*
 * PCW encoding ceiling, NOT a vendor hardware maximum (that
 * value is not in the sources read and must replace/lower this
 * before any flip to "okay").  PCW packs an 8.24 value:
 * integer = (rate/2 * txdiv) / 26 must fit 8 bits.  In the
 * txdiv=1 band that bounds rate <= 2 * 26 * 255 = 13260 Mbps;
 * above it pcw_pack silently truncated with & 0xff (e.g.
 * 20000 Mbps -> integer 384 -> 0x80).  Rates above the ceiling
 * now return -EINVAL/0 instead of a wrapped PCW.  Probe still
 * refuses -ENODEV and both DTS instances stay disabled, so
 * this ceiling alone never enables a rate on hardware.
 */
#define MT6899_MIPI_PLL_MAX_RATE_MBPS	13260U
#define MT6899_MIPI_PLL_MAX_RATE_KHZ	13260000U

int mt6899_mipi_pll_txdiv(u32 rate_mbps, u32 *txdiv, u32 *posdiv);
u32 mt6899_mipi_pll_pcw(u32 rate_mbps, u32 txdiv);
u32 mt6899_mipi_pll_pcw_khz(u32 rate_khz, u32 txdiv);
int mt6899_mipi_pll_prepare_steps(u32 rate_mbps, u32 rate_khz,
				  struct mt6899_mipi_pll_step *steps,
				  unsigned int max_steps);
int mt6899_mipi_pll_unprepare_steps(struct mt6899_mipi_pll_step *steps,
				    unsigned int max_steps);

#endif /* _PHY_MTK_MIPI_TX_PLL_MT6899_H_ */
