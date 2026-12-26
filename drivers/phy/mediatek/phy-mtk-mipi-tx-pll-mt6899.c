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
#include <linux/types.h>

#include "phy-mtk-mipi-tx-pll-mt6899.h"

int mt6899_mipi_pll_txdiv(u32 rate_mbps, u32 *txdiv, u32 *posdiv)
{
	if (!txdiv || !posdiv)
		return -EINVAL;
	if (rate_mbps > MT6899_MIPI_PLL_MAX_RATE_MBPS)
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
/* Only the vendor txdiv bands exist; anything else is invalid. */
static bool txdiv_valid(u32 txdiv)
{
	return txdiv == 1 || txdiv == 2 || txdiv == 4 ||
	       txdiv == 8 || txdiv == 16;
}

static u32 pcw_pack(u32 num, u32 den)
{
	u32 pcw = num / den;
	u32 rem = num % den;

	/* 8-bit integer part: refuse instead of truncating. */
	if (pcw > 0xffU)
		return 0;

	return ((pcw & 0xffU) << 24) |
	       (((256U * rem / den) & 0xffU) << 16) |
	       (((256U * (256U * rem % den) / den) & 0xffU) << 8) |
	       ((256U * (256U * (256U * rem % den) % den) / den) & 0xffU);
}

u32 mt6899_mipi_pll_pcw(u32 rate_mbps, u32 txdiv)
{
	if (rate_mbps < MT6899_MIPI_PLL_MIN_RATE_MBPS ||
	    rate_mbps > MT6899_MIPI_PLL_MAX_RATE_MBPS ||
	    !txdiv_valid(txdiv))
		return 0;
	/* txdiv must be the band for this rate, not just a band. */
	{
		u32 want_txdiv, want_posdiv;

		if (mt6899_mipi_pll_txdiv(rate_mbps, &want_txdiv,
					  &want_posdiv) ||
		    txdiv != want_txdiv)
			return 0;
	}
	return pcw_pack((rate_mbps >> 1) * txdiv, MT6899_MIPI_PLL_REF_MHZ);
}
EXPORT_SYMBOL_GPL(mt6899_mipi_pll_pcw);

u32 mt6899_mipi_pll_pcw_khz(u32 rate_khz, u32 txdiv)
{
	if (rate_khz / 1000U < MT6899_MIPI_PLL_MIN_RATE_MBPS ||
	    rate_khz > MT6899_MIPI_PLL_MAX_RATE_KHZ ||
	    !txdiv_valid(txdiv))
		return 0;
	{
		u32 want_txdiv, want_posdiv;

		if (mt6899_mipi_pll_txdiv(rate_khz / 1000U, &want_txdiv,
					  &want_posdiv) ||
		    txdiv != want_txdiv)
			return 0;
	}
	return pcw_pack((rate_khz >> 1) * txdiv, 26000U);
}
EXPORT_SYMBOL_GPL(mt6899_mipi_pll_pcw_khz);

static int step_add(struct mt6899_mipi_pll_step *steps,
		    unsigned int *n, unsigned int max_steps,
		    enum mt6899_mipi_pll_op op, u32 reg, u32 mask,
		    u32 value, u32 value2)
{
	if (*n >= max_steps)
		return -ENOSPC;
	steps[*n].op = op;
	steps[*n].reg = reg;
	steps[*n].mask = mask;
	steps[*n].value = value;
	steps[*n].value2 = value2;
	(*n)++;
	return 0;
}

int mt6899_mipi_pll_prepare_steps(u32 rate_mbps, u32 rate_khz,
				  struct mt6899_mipi_pll_step *steps,
				  unsigned int max_steps)
{
	u32 txdiv, posdiv, pcw;
	unsigned int n = 0;
	int ret;

	if (!steps || !max_steps)
		return -EINVAL;
	/*
	 * Mbps drives txdiv/PRD_REF_SEL/PRESERVED, kHz drives
	 * PCW: a divergent pair would emit an incoherent step
	 * list.  kHz may carry sub-Mbps remainder, nothing more.
	 */
	if (rate_khz && rate_khz / 1000U != rate_mbps)
		return -EINVAL;
	ret = mt6899_mipi_pll_txdiv(rate_mbps, &txdiv, &posdiv);
	if (ret)
		return ret;
	pcw = rate_khz ? mt6899_mipi_pll_pcw_khz(rate_khz, txdiv)
		       : mt6899_mipi_pll_pcw(rate_mbps, txdiv);
	if (!pcw)
		return -EINVAL;

	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_UPDATE, MT6899_MIPITX_VOLTAGE_SEL,
		       MT6899_FLD_PRD_REF_SEL, rate_mbps < 2500 ? 0x0U : 0x4U, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_WRITE, MT6899_MIPITX_PRESERVED, 0,
		       rate_mbps < 2500 ? 0xffff00f0U : 0xffff0030U, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_WRITE, MT6899_MIPITX_PLL_CON4, 0, 0x00ff12e0U, 0);
	if (ret)
		return ret;
	/* BG_LPF_EN / BG_CORE_EN pulse */
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_WRITE, MT6899_MIPITX_LANE_CON, 0, 0x3fff0180U, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps, MT6899_PLL_DELAY_US, 0, 0, 500, 600);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_WRITE, MT6899_MIPITX_LANE_CON, 0, 0x3fff00c0U, 0);
	if (ret)
		return ret;
	/* SDM power on, then release isolation */
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_UPDATE, MT6899_MIPITX_PLL_PWR,
		       MT6899_AD_PLL_SDM_PWR_ON, MT6899_AD_PLL_SDM_PWR_ON, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps, MT6899_PLL_DELAY_US, 0, 0, 30, 100);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_UPDATE, MT6899_MIPITX_PLL_PWR,
		       MT6899_AD_PLL_SDM_ISO_EN, 0, 0);
	if (ret)
		return ret;
	/* FBSEL always 0 (fbksel=1), DIV3_EN always 0 */
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_UPDATE, MT6899_MIPITX_PLL_CON1,
		       MT6899_FLD_PLL_FBSEL, 0, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps, MT6899_PLL_WRITE, MT6899_MIPITX_PLL_CON0, 0, pcw, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_UPDATE, MT6899_MIPITX_PLL_CON1,
		       MT6899_FLD_PLL_POSDIV, posdiv << 8, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_UPDATE, MT6899_MIPITX_PLL_CON1,
		       MT6899_FLD_PLL_DIV3_EN, 0, 0);
	if (ret)
		return ret;
	/*
	 * SSC N4 not ported: explicitly clear SSC_EN/PCW_CHG
	 * before PLL_EN so stale bootloader SSC cannot modulate
	 * a PLL this port thinks is unspread.  This step is a
	 * fail-closed staging addition, NOT vendor-verbatim;
	 * replace it with the transcribed mtk_mipi_tx_ssc_en_N4
	 * sequence (with its parameters) when that lands.
	 */
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_CLEAR, MT6899_MIPITX_PLL_CON1, 0,
		       MT6899_RG_PLL_SDM_SSC_EN | MT6899_RG_PLL_SDM_PCW_CHG, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_SET, MT6899_MIPITX_PLL_CON1, 0,
		       MT6899_RG_PLL_EN, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps, MT6899_PLL_DELAY_US, 0, 0, 50, 100);
	if (ret)
		return ret;
	return (int)n;
}
EXPORT_SYMBOL_GPL(mt6899_mipi_pll_prepare_steps);

int mt6899_mipi_pll_unprepare_steps(struct mt6899_mipi_pll_step *steps,
				    unsigned int max_steps)
{
	unsigned int n = 0;
	int ret;

	if (!steps || !max_steps)
		return -EINVAL;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_CLEAR, MT6899_MIPITX_PLL_CON1, 0,
		       MT6899_RG_PLL_EN, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_CLEAR, MT6899_MIPITX_SW_CTRL_CON4, 0, 1U, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_SET, MT6899_MIPITX_PLL_PWR, 0,
		       MT6899_AD_PLL_SDM_ISO_EN, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_CLEAR, MT6899_MIPITX_PLL_PWR, 0,
		       MT6899_AD_PLL_SDM_PWR_ON, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_WRITE, MT6899_MIPITX_LANE_CON, 0, 0x3fff0180U, 0);
	if (ret)
		return ret;
	ret = step_add(steps, &n, max_steps,
		       MT6899_PLL_WRITE, MT6899_MIPITX_LANE_CON, 0, 0x3fff0100U, 0);
	if (ret)
		return ret;
	return (int)n;
}
EXPORT_SYMBOL_GPL(mt6899_mipi_pll_unprepare_steps);
