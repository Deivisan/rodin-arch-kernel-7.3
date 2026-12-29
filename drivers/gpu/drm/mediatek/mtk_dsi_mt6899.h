/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 DSI host -- rodin (POCO X7 Pro) Linux 7.3 skeleton.
 *
 * NAO-FLASHABLE: the dsi@1420a000 node stays status="disabled" until
 * the mutex/ovl/dsc pipeline (0120) and display gate (0122) land
 * with drivers proven on the local build and Deivison
 * authorises hardware work.  Disp syscons (0119) are described
 * disabled and the dsi0 clocks/phys retarget (0121) is in the DTS;
 * neither enables anything by itself.
 *
 * Register offsets below are vendor facts, not guesses: read from
 * mt6899_dsi_driver_data in the vendor mediatek_v2/mtk_dsi.c
 * (kernel_device_modules-6.6, kleaf-166-v2 tree on the local build machine,
 * 2026-12-26).  The vendor block is 0x1000 bytes at 0x1420a000,
 * GIC_SPI 488, clocks "engine"/"digital"/"hs", phys "dphy",
 * cpu-num = <2> (vendor mt6899.dts dsi0 node).
 *
 * Upstream mtk_dsi.c (checked in the 6.6 common tree) only binds
 * mt2701/mt8173/mt8183/mt8186 and its driver_data is just
 * reg_cmdq_off + shadow/size flags -- far thinner than the vendor
 * VER_N4 block.  This skeleton therefore does NOT pretend to be an
 * upstream mtk_dsi.c entry: it records the vendor data faithfully
 * and refuses to drive hardware until the pipeline exists.
 */
#ifndef _MTK_DSI_MT6899_H_
#define _MTK_DSI_MT6899_H_

#include <linux/errno.h>
#include <linux/types.h>
#ifdef __KERNEL__
#include <linux/bits.h>
#else
/* Host test stubs linux/types.h; BIT() e o mesmo (1UL << nr). */
#ifndef BIT
#define BIT(nr) (1UL << (nr))
#endif
#endif

/* Vendor mt6899_dsi_driver_data register offsets (bytes). */
#define MT6899_DSI_REG_CMDQ0		0xd00
#define MT6899_DSI_REG_CMDQ1		0xd04
#define MT6899_DSI_REG_VM_CMD_CON	0x200
#define MT6899_DSI_REG_VM_CMD_DATA0	0x208
#define MT6899_DSI_REG_VM_CMD_DATA10	0x218
#define MT6899_DSI_REG_VM_CMD_DATA20	0x228
#define MT6899_DSI_REG_VM_CMD_DATA30	0x238

/* Vendor dsi0 reg property: base and block size (0121/DTS). */
#define MT6899_DSI_REG_BASE		0x1420a000
#define MT6899_DSI_REG_SIZE		0x1000

struct mtk_dsi_mt6899_data {
	u32 reg_cmdq0_ofs;
	u32 reg_cmdq1_ofs;
	u32 reg_vm_cmd_con_ofs;
	u32 reg_vm_cmd_data_ofs[4];
	/* Vendor behaviour flags (VER_N4 generation). */
	bool dsi_buffer;
	bool smi_dbg_disable;
	bool support_shadow;
	bool need_bypass_shadow;
	bool need_wait_fifo;
	bool require_phy_reset;
	u32 buffer_unit;
	u32 sram_unit;
	u32 urgent_lo_fifo_us;
	u32 urgent_hi_fifo_us;
	u32 max_vfp;
	u32 bubble_rate;
};

/*
 * Fail-closed validation of the vendor driver_data tuple.
 *
 * Pure and header-local on purpose: probe() runs it before touching
 * any resource, clock or PHY, and the host-side test
 * (tests/test_check_rodin_dsi_mt6899_failclosed.py) compiles this
 * exact function and mutates every field.  Until the 0119-0122
 * pipeline is ported there is exactly one measured tuple -- the
 * vendor one above -- so anything else (misaligned/out-of-block
 * offset, broken VM_CMD stride, swapped urgent thresholds, zero or
 * non-power-of-two units, flipped behaviour flag) is refused
 * instead of being trusted by a future modeset path.  Relaxing a
 * check here requires a measured replacement value, not a guess.
 */
static inline bool mtk_dsi_mt6899_offset_valid(u32 ofs)
{
	return !(ofs & 0x3) && ofs <= MT6899_DSI_REG_SIZE - 4;
}

static inline bool
mtk_dsi_mt6899_data_valid(const struct mtk_dsi_mt6899_data *d)
{
	unsigned int i;

	if (!d)
		return false;
	if (!mtk_dsi_mt6899_offset_valid(d->reg_cmdq0_ofs) ||
	    !mtk_dsi_mt6899_offset_valid(d->reg_cmdq1_ofs) ||
	    !mtk_dsi_mt6899_offset_valid(d->reg_vm_cmd_con_ofs))
		return false;
	/* Vendor layout: CMDQ1 follows CMDQ0, VM data follows CON+8. */
	if (d->reg_cmdq0_ofs != MT6899_DSI_REG_CMDQ0 ||
	    d->reg_cmdq1_ofs != d->reg_cmdq0_ofs + 4 ||
	    d->reg_vm_cmd_con_ofs != MT6899_DSI_REG_VM_CMD_CON)
		return false;
	for (i = 0; i < 4; i++) {
		if (!mtk_dsi_mt6899_offset_valid(d->reg_vm_cmd_data_ofs[i]) ||
		    d->reg_vm_cmd_data_ofs[i] !=
			    MT6899_DSI_REG_VM_CMD_DATA0 + i * 0x10)
			return false;
	}
	/* Behaviour flags: exact vendor VER_N4 tuple, no silent flips. */
	if (!d->dsi_buffer || !d->smi_dbg_disable || d->support_shadow ||
	    d->need_bypass_shadow || d->need_wait_fifo ||
	    !d->require_phy_reset)
		return false;
	/* Units are power-of-two FIFO/SRAM granularities (vendor: 32). */
	if (d->buffer_unit != 32 || d->sram_unit != 32)
		return false;
	if (d->urgent_lo_fifo_us != 14 || d->urgent_hi_fifo_us != 15 ||
	    d->urgent_lo_fifo_us >= d->urgent_hi_fifo_us)
		return false;
	if (d->max_vfp != 0x7ffe || d->bubble_rate != 115)
		return false;
	return true;
}

/*
 * Panel child contract (partial display port, backlog-2309 lane10).
 *
 * Vendor rodin.dts describes TWO O10 DSC panel candidates under
 * dsi0 sharing one wiring: panel1@0 "o10_42_02_0a_dsc_vdo,lcm"
 * (reg 0) and panel2@1 "o10_36_02_0b_dsc_vdo,lcm" (reg 1), both
 * gate-ic = <4831> and status = "disabled" in the 7.3 DTS.  Which
 * candidate is fitted is a board-probe question for the panel
 * driver, not for this skeleton: probe() only verifies that the
 * described set is exactly this measured pair, still disabled,
 * before it refuses with -ENODEV.  An enabled, renamed, re-regged
 * or third panel is refused earlier and by name, so a future
 * pipeline port cannot silently inherit a mutated panel set.
 * compat_id is the numeric form of the vendor compatible string
 * (mapped in the .c via of_device_is_compatible, exact match);
 * keeping strings out of this header keeps the validator pure and
 * host-testable like mtk_dsi_mt6899_data_valid() above.
 */
#define MT6899_DSI_PANEL_COMPAT_42_02_0A	0
#define MT6899_DSI_PANEL_COMPAT_36_02_0B	1
#define MT6899_DSI_PANEL_GATE_IC		4831
#define MT6899_DSI_PANEL_COUNT			2

struct mtk_dsi_mt6899_panel_desc {
	u32 reg;
	u32 compat_id;
	u32 gate_ic;
	bool disabled;
};

static inline bool
mtk_dsi_mt6899_panels_valid(const struct mtk_dsi_mt6899_panel_desc *p,
			    unsigned int count)
{
	unsigned int i;
	bool seen[MT6899_DSI_PANEL_COUNT] = { false, false };

	if (!p || count != MT6899_DSI_PANEL_COUNT)
		return false;
	for (i = 0; i < count; i++) {
		/* reg and compat are a measured pair, never crossed. */
		if (p[i].reg >= MT6899_DSI_PANEL_COUNT ||
		    p[i].compat_id != p[i].reg)
			return false;
		if (seen[p[i].reg])
			return false;
		seen[p[i].reg] = true;
		if (p[i].gate_ic != MT6899_DSI_PANEL_GATE_IC ||
		    !p[i].disabled)
			return false;
	}
	return seen[0] && seen[1];
}

/*
 * Display pipeline gate (coord4 rodada2, lane03-display).
 *
 * The panel geometry 1220x2712 is the live .166 reference shape
 * (already recorded in mtk_disp_dsc_mt6899.h); it is a geometry
 * fact only -- timings, DSC slices and init sequence remain
 * unmeasured in 7.3 and are NOT invented here.  A pipeline may
 * only be considered complete when every stage of the DDP path
 * (mutex -> ovl -> dsc -> dsi -> panel) is described, measured
 * and enabled AND hardware work was explicitly authorised.
 * Today none of that holds: every node is status="disabled",
 * no stage is measured and there is no authorisation, so the
 * gate refuses with -EPERM and probe() treats a passing gate
 * as a bug (-EINVAL).  Unknown stage bits or an enabled stage
 * that was never described/measured are -EINVAL, never ignored.
 *
 * modeset/backlight/power below refuse with -EPERM by
 * construction: they take no path to hardware at all, whatever
 * state the caller fabricates.  Replacing them requires a real
 * DRM bridge/panel driver plus the gate above passing on
 * measured data -- not a flag flip in this header.
 * NAO-FLASHABLE, HW=0.
 */
#define RODIN_DISP_PANEL_WIDTH		1220
#define RODIN_DISP_PANEL_HEIGHT		2712

#define RODIN_DISP_STAGE_MUTEX		BIT(0)
#define RODIN_DISP_STAGE_OVL		BIT(1)
#define RODIN_DISP_STAGE_DSC		BIT(2)
#define RODIN_DISP_STAGE_DSI		BIT(3)
#define RODIN_DISP_STAGE_PANEL		BIT(4)
#define RODIN_DISP_STAGE_ALL						\
	(RODIN_DISP_STAGE_MUTEX | RODIN_DISP_STAGE_OVL |		\
	 RODIN_DISP_STAGE_DSC | RODIN_DISP_STAGE_DSI |			\
	 RODIN_DISP_STAGE_PANEL)

struct rodin_disp_pipeline_state {
	u32 stages_described;
	u32 stages_measured;
	u32 stages_enabled;
	u32 panel_width;
	u32 panel_height;
	bool hw_authorized;
};

static inline int
rodin_disp_pipeline_gate(const struct rodin_disp_pipeline_state *s)
{
	if (!s)
		return -EINVAL;
	if ((s->stages_described | s->stages_measured |
	     s->stages_enabled) & ~RODIN_DISP_STAGE_ALL)
		return -EINVAL;
	/* Measured without described is a mutated state too: a
	 * stage cannot have been measured if it was never even
	 * described, so this is -EINVAL, not mere incompleteness.
	 */
	if (s->stages_measured & ~s->stages_described)
		return -EINVAL;
	/* Enabled without described+measured is a mutated state. */
	if (s->stages_enabled & ~s->stages_described)
		return -EINVAL;
	if (s->stages_enabled & ~s->stages_measured)
		return -EINVAL;
	if (s->panel_width != RODIN_DISP_PANEL_WIDTH ||
	    s->panel_height != RODIN_DISP_PANEL_HEIGHT)
		return -EPERM;
	if (s->stages_described != RODIN_DISP_STAGE_ALL ||
	    s->stages_measured != RODIN_DISP_STAGE_ALL ||
	    s->stages_enabled != RODIN_DISP_STAGE_ALL ||
	    !s->hw_authorized)
		return -EPERM;
	return 0;
}

/* -EPERM by construction: no modeset path exists in 7.3 yet. */
static inline int
rodin_disp_modeset(const struct rodin_disp_pipeline_state *s,
		   u32 width, u32 height)
{
	(void)s;
	(void)width;
	(void)height;
	return -EPERM;
}

/* -EPERM by construction: no backlight rail/PWM is proven. */
static inline int
rodin_disp_backlight_set(const struct rodin_disp_pipeline_state *s,
			 u32 level)
{
	(void)s;
	(void)level;
	return -EPERM;
}

/* -EPERM by construction: no panel power sequencing exists. */
static inline int
rodin_disp_power_set(const struct rodin_disp_pipeline_state *s,
		     bool on)
{
	(void)s;
	(void)on;
	return -EPERM;
}

#endif /* _MTK_DSI_MT6899_H_ */
