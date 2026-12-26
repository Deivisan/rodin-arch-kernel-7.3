// SPDX-License-Identifier: GPL-2.0
/*
 * MT6899 MIPI TX D-PHY PLL sequence as pure data (rodin 7.3).
 * Vendor order (pll_dphy_config_mt6989): txdiv by rate,
 * PRD_REF_SEL, PRESERVED, PLL_CON4, BG lane-con pulse,
 * SDM power-on -> iso release, FBSEL=0, PCW, POSDIV,
 * DIV3_EN=0, PLL_EN, settle.  Unprepare (deconfig_mt6985):
 * PLL_EN off, SW_CTRL_CON4 bit0 off, iso on, power off,
 * lane-con park.  No writel/readl in this file by design.
 */

#include <linux/errno.h>
#include <linux/export.h>

#include "phy-mtk-mipi-tx-pll-mt6899.h"

int mt6899_mipi_pll_txdiv(u32 rate_mbps, u32 *txdiv, u32 *posdiv)
{
	if (!txdiv || !posdiv)
		return -EINVAL;
	if (rate_mbps >= 2000) {
		*txdiv = 1; *posdiv = 0;
	} else if (rate_mbps >= 1000) {
		*txdiv = 2; *posdiv = 1;
	} else if (rate_mbps >= 500) {
		*txdiv = 4; *posdiv = 2;
	} else if (rate_mbps >= 250) {
		*txdiv = 8; *posdiv = 3;
	} else if (rate_mbps >= MT6899_MIPI_PLL_MIN_RATE_MBPS) {
		*txdiv = 16; *posdiv = 4;
	} else {
		return -EINVAL;
	}
	return 0;
}
EXPORT_SYMBOL_GPL(mt6899_mipi_pll_txdiv);

/*
 * Vendor _dsi_get_pcw_mt6989: fbksel=1, div3_en=0,
 * pcw = (rate/2 * txdiv) / 26 in 8.24 fixed point packed
 * as four bytes.  Caller validates rate first; 0 = invalid.
 */
static u32 pcw_pack(u32 num, u32 den)
{
	u32 pcw = num / den;
	u32 rem = num % den;

	return ((pcw & 0xffU) << 24) |
	       (((256U * rem / den) & 0xffU) << 16) |
	       (((256U * (256U * rem % den) / den) & 0xffU) << 8) |
	       ((256U * (256U * (256U * rem % den) % den) / den) & 0xffU);
}

u32 mt6899_mipi_pll_pcw(u32 rate_mbps, u32 txdiv)
{
	if (rate_mbps < MT6899_MIPI_PLL_MIN_RATE_MBPS || !txdiv)
		return 0;
	return pcw_pack((rate_mbps >> 1) * txdiv, MT6899_MIPI_PLL_REF_MHZ);
}
EXPORT_SYMBOL_GPL(mt6899_mipi_pll_pcw);

u32 mt6899_mipi_pll_pcw_khz(u32 rate_khz, u32 txdiv)
{
	if (rate_khz / 1000U < MT6899_MIPI_PLL_MIN_RATE_MBPS || !txdiv)
		return 0;
	return pcw_pack((rate_khz >> 1) * txdiv, 26000U);
}
EXPORT_SYMBOL_GPL(mt6899_mipi_pll_pcw_khz);

#define STEP(op_, reg_, mask_, val_, val2_)			\
	do {							\
		if (n >= max_steps)				\
			return -ENOSPC;				\
		steps[n].op = (op_);				\
		steps[n].reg = (reg_);				\
		steps[n].mask = (mask_);			\
		steps[n].value = (val_);			\
		steps[n].value2 = (val2_);			\
		n++;						\
	} while (0)

int mt6899_mipi_pll_prepare_steps(u32 rate_mbps, u32 rate_khz,
				  struct mt6899_mipi_pll_step *steps,
				  unsigned int max_steps)
{
	u32 txdiv, posdiv, pcw;
	unsigned int n = 0;
	int ret;

	if (!steps || !max_steps)
		return -EINVAL;
	ret = mt6899_mipi_pll_txdiv(rate_mbps, &txdiv, &posdiv);
	if (ret)
		return ret;
	pcw = rate_khz ? mt6899_mipi_pll_pcw_khz(rate_khz, txdiv)
		       : mt6899_mipi_pll_pcw(rate_mbps, txdiv);
	if (!pcw)
		return -EINVAL;

	STEP(MT6899_PLL_UPDATE, MT6899_MIPITX_VOLTAGE_SEL,
	     MT6899_FLD_PRD_REF_SEL, rate_mbps < 2500 ? 0x0U : 0x4U, 0);
	STEP(MT6899_PLL_WRITE, MT6899_MIPITX_PRESERVED, 0,
	     rate_mbps < 2500 ? 0xffff00f0U : 0xffff0030U, 0);
	STEP(MT6899_PLL_WRITE, MT6899_MIPITX_PLL_CON4, 0, 0x00ff12e0U, 0);
	/* BG_LPF_EN / BG_CORE_EN pulse */
	STEP(MT6899_PLL_WRITE, MT6899_MIPITX_LANE_CON, 0, 0x3fff0180U, 0);
	STEP(MT6899_PLL_DELAY_US, 0, 0, 500, 600);
	STEP(MT6899_PLL_WRITE, MT6899_MIPITX_LANE_CON, 0, 0x3fff00c0U, 0);
	/* SDM power on, then release isolation */
	STEP(MT6899_PLL_UPDATE, MT6899_MIPITX_PLL_PWR,
	     MT6899_AD_PLL_SDM_PWR_ON, MT6899_AD_PLL_SDM_PWR_ON, 0);
	STEP(MT6899_PLL_DELAY_US, 0, 0, 30, 100);
	STEP(MT6899_PLL_UPDATE, MT6899_MIPITX_PLL_PWR,
	     MT6899_AD_PLL_SDM_ISO_EN, 0, 0);
	/* FBSEL always 0 (fbksel=1), DIV3_EN always 0 */
	STEP(MT6899_PLL_UPDATE, MT6899_MIPITX_PLL_CON1,
	     MT6899_FLD_PLL_FBSEL, 0, 0);
	STEP(MT6899_PLL_WRITE, MT6899_MIPITX_PLL_CON0, 0, pcw, 0);
	STEP(MT6899_PLL_UPDATE, MT6899_MIPITX_PLL_CON1,
	     MT6899_FLD_PLL_POSDIV, posdiv << 8, 0);
	STEP(MT6899_PLL_UPDATE, MT6899_MIPITX_PLL_CON1,
	     MT6899_FLD_PLL_DIV3_EN, 0, 0);
	STEP(MT6899_PLL_SET, MT6899_MIPITX_PLL_CON1, 0,
	     MT6899_RG_PLL_EN, 0);
	STEP(MT6899_PLL_DELAY_US, 0, 0, 50, 100);
	return (int)n;
}
EXPORT_SYMBOL_GPL(mt6899_mipi_pll_prepare_steps);

int mt6899_mipi_pll_unprepare_steps(struct mt6899_mipi_pll_step *steps,
				    unsigned int max_steps)
{
	unsigned int n = 0;

	if (!steps || !max_steps)
		return -EINVAL;
	STEP(MT6899_PLL_CLEAR, MT6899_MIPITX_PLL_CON1, 0,
	     MT6899_RG_PLL_EN, 0);
	STEP(MT6899_PLL_CLEAR, MT6899_MIPITX_SW_CTRL_CON4, 0, 1U, 0);
	STEP(MT6899_PLL_SET, MT6899_MIPITX_PLL_PWR, 0,
	     MT6899_AD_PLL_SDM_ISO_EN, 0);
	STEP(MT6899_PLL_CLEAR, MT6899_MIPITX_PLL_PWR, 0,
	     MT6899_AD_PLL_SDM_PWR_ON, 0);
	STEP(MT6899_PLL_WRITE, MT6899_MIPITX_LANE_CON, 0, 0x3fff0180U, 0);
	STEP(MT6899_PLL_WRITE, MT6899_MIPITX_LANE_CON, 0, 0x3fff0100U, 0);
	return (int)n;
}
EXPORT_SYMBOL_GPL(mt6899_mipi_pll_unprepare_steps);
