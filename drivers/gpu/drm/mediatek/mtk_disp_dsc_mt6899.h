/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 display DSC wrap -- rodin (POCO X7 Pro) Linux 7.3.
 *
 * NAO-FLASHABLE, fail-closed skeleton.  Vendor facts (DT vivo HH97,
 * series 0120 proposed patch, not applied): disp1-dsc-wrap0 at
 * 0x14206000, block 0x1000, GIC_SPI 481, clock
 * <&dispsys1_config_clk 21>, compatible
 * "mediatek,mt6899-disp-dsc".  No driver bound this compatible in
 * the 7.3 tree before this lane, and the node was absent from the
 * consolidated DTS; both land here disabled / default-n.
 *
 * What is deliberately NOT known: the O10 panel DSC parameters
 * (slice width/count, bpp, chunk size) were never extracted --
 * data/panel_o10_matriz.json records them NAO_EXTRAIDO and the
 * panel timing likewise.  Programming DSC with guessed slices
 * would corrupt the only display path, so the parameter tuple
 * below is unmeasured (all zero) and probe() refuses.  A future
 * lane may fill it only with values measured from the vendor
 * panel driver, at which point mtk_disp_dsc_mt6899_params_valid()
 * is the gate that tuple must pass; probe() still refuses until
 * the mutex/ovl pipeline (0120) and display gate (0122) land.
 */
#ifndef _MTK_DISP_DSC_MT6899_H_
#define _MTK_DISP_DSC_MT6899_H_

#include <linux/types.h>

/* Vendor disp1-dsc-wrap0 reg property: base and block size. */
#define MT6899_DISP_DSC_REG_BASE	0x14206000
#define MT6899_DISP_DSC_REG_SIZE	0x1000
/* Vendor interrupt: GIC_SPI 481, level high (0120). */
#define MT6899_DISP_DSC_IRQ_SPI		481
/* Live 6.6 panel width; DSC slices must partition it exactly. */
#define MT6899_DISP_DSC_PANEL_WIDTH	1220

struct mtk_disp_dsc_mt6899_params {
	u32 slice_width;
	u32 slice_count;
	u32 bpp_x16;
	u32 chunk_size;
	/* True only for a tuple measured from the vendor driver. */
	bool measured;
};

/*
 * Resource contract gate, pure and header-local so the host test
 * compiles this exact function: exact vendor block, a real IRQ
 * and the dispsys1 clock present.  Anything else is a mutated
 * DTS, refused before any clock/PHY/register is touched.
 * reg_base/reg_size are u64 on purpose: truncating res->start
 * to u32 would let 0x114206000 alias the vendor block.  irq
 * is the Linux virq from platform_get_irq(), not SPI 481, so
 * any positive value is the contract; do not compare to 481.
 */
static inline bool
mtk_disp_dsc_mt6899_contract_valid(u64 reg_base, u64 reg_size,
				   int irq, bool has_clock)
{
	return reg_base == MT6899_DISP_DSC_REG_BASE &&
	       reg_size == MT6899_DISP_DSC_REG_SIZE &&
	       irq > 0 && has_clock;
}

/*
 * DSC parameter gate.  The unmeasured all-zero tuple shipped
 * today fails here, which is the point: no slice geometry, no
 * probe.  A measured tuple must partition the 1220-wide panel
 * exactly, carry a sane RGB bpp (<= 24.0 in x16 fixed point)
 * and a non-zero chunk size.
 */
static inline bool
mtk_disp_dsc_mt6899_params_valid(const struct mtk_disp_dsc_mt6899_params *p)
{
	if (!p || !p->measured)
		return false;
	if (!p->slice_width || !p->slice_count)
		return false;
	/*
	 * Division form, not slice_width * slice_count: the u32
	 * product wraps (1220 * (1 + 2^30) == 1220 mod 2^32), so
	 * an absurd slice_count could pass the partition gate.
	 */
	if (p->slice_width > MT6899_DISP_DSC_PANEL_WIDTH)
		return false;
	if (MT6899_DISP_DSC_PANEL_WIDTH % p->slice_width ||
	    p->slice_count != MT6899_DISP_DSC_PANEL_WIDTH / p->slice_width)
		return false;
	if (!p->bpp_x16 || p->bpp_x16 > 24 * 16)
		return false;
	if (!p->chunk_size)
		return false;
	return true;
}

#endif /* _MTK_DISP_DSC_MT6899_H_ */
