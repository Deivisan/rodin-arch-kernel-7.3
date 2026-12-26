/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * MediaTek MT6899 (rodin) EMI bus-protection step registry.
 *
 * NAO-FLASHABLE, HW=0.  Nothing here probes: both power controllers
 * stay status = "disabled" in mt6899-scpsys.dtsi and
 * MT6899_SCPSYS_ENABLE_ALLOWED stays 0 until every vendor step is
 * ported with primary-source proof (see below).
 *
 * Vendor fact (drivers/soc/mediatek/mtk-scpsys-mt6899.c,
 * kernel_device_modules-6.6, read on deivihome 2026-12-26 and
 * recorded in mt6899-pm-domains.h): the vendor bp_table carries 62
 * bus-protection steps over the 32 domains (7 SPM + 25 HFRP) using
 * four regmaps: infra-ifrbus-ao, emi-nemicfg-ao, emi-semicfg-ao and
 * vlpcfg.  The per-step set/clr/sta offsets and masks were NOT
 * extracted into this tree, so no step is registered yet and no
 * offset is invented here.
 *
 * Why a registry instead of filling bp_cfg directly: upstream
 * struct scpsys_domain_data carries bp_cfg[SPM_MAX_BUS_PROT_DATA]
 * (7 entries per domain) keyed by enum scpsys_bus_prot_block
 * (INFRA, INFRA_NAO, SMI, SPM, IMG_SUB0, CAM_SUB0/1, IPE_SUB0,
 * VLP).  There is no upstream block for the EMI nemi/semi regmaps,
 * and infra-ifrbus-ao / vlpcfg have no proven 1:1 block mapping
 * either (VLP exists upstream, identity with vendor vlpcfg is
 * unproven).  Registering a step in upstream terms today would
 * silently re-target it at the wrong regmap.  So each vendor step
 * is first recorded verbatim in vendor terms below; only a step
 * whose regmap gains a proven upstream block may be lowered into
 * bp_cfg, and scripts/check-rodin-emi-busprot.py refuses direct
 * BUS_PROT_* entries in mt6899-pm-domains.h while the vendor
 * manifest (scripts/mt6899-bp-vendor-manifest.json) is incomplete.
 *
 * Porting one step means, in the same change:
 *   1. extract it from the vendor source and add the identical
 *      tuple to the manifest, with the vendor file sha256 pinned
 *      and "extracted": true once the whole table is taken;
 *   2. add one MT6899_BP_STEP(...) line below whose vendor_ref is
 *      "mtk-scpsys-mt6899.c:<line>" of the bp_table entry;
 *   3. bump MT6899_BP_PORTED_STEPS to the new counted total.
 * The checker recounts and cross-checks header against manifest
 * tuple-for-tuple, enforces <= SPM_MAX_BUS_PROT_DATA steps per
 * domain, and keeps any scpsys/hfrpsys status flip to "okay"
 * failing until 62/62 steps, all four regmap phandles in the DTS
 * mediatek,bus-prot property and ENABLE_ALLOWED=1 are all present.
 * A table of 62 invented steps without the manifest proof fails.
 */

#ifndef __PMDOMAIN_MEDIATEK_MT6899_BP_STEPS_H
#define __PMDOMAIN_MEDIATEK_MT6899_BP_STEPS_H

#include <linux/types.h>

/* Which controller owns the domain (IDs overlap between the two). */
enum mt6899_bp_ctrl {
	MT6899_BP_CTRL_SPM = 0,		/* scpsys, 7 domains */
	MT6899_BP_CTRL_HFRP = 1,	/* hfrpsys, 25 domains */
};

/* Vendor regmaps, in the order recorded from the vendor DTS. */
enum mt6899_bp_regmap {
	MT6899_BP_REGMAP_INFRA_IFRBUS_AO = 0,
	MT6899_BP_REGMAP_EMI_NEMICFG_AO = 1,
	MT6899_BP_REGMAP_EMI_SEMICFG_AO = 2,
	MT6899_BP_REGMAP_VLPCFG = 3,
	MT6899_BP_REGMAP_COUNT = 4,
};

/*
 * Upstream enum scpsys_bus_prot_block value for each vendor
 * regmap, or -1 while unmapped.  All four are unmapped today:
 * EMI nemi/semi have no upstream block at all, and mapping
 * infra-ifrbus-ao -> INFRA or vlpcfg -> VLP by name similarity
 * alone would be an unproven register claim.  A mapping may only
 * be filled in with vendor-source evidence recorded in the
 * manifest; the checker fails if a step is lowered to bp_cfg
 * while its regmap is still -1 here (direct BUS_PROT_* entries
 * are rejected outright until the manifest is complete).
 */
static const int mt6899_bp_regmap_upstream_block[MT6899_BP_REGMAP_COUNT] = {
	[MT6899_BP_REGMAP_INFRA_IFRBUS_AO] = -1,
	[MT6899_BP_REGMAP_EMI_NEMICFG_AO] = -1,
	[MT6899_BP_REGMAP_EMI_SEMICFG_AO] = -1,
	[MT6899_BP_REGMAP_VLPCFG] = -1,
};

/*
 * One vendor bp_table step, verbatim in vendor terms.  Offsets are
 * byte offsets inside the named regmap; mask is the set/clr/sta
 * bit mask of the step.  vendor_ref pins the primary source line
 * the tuple was extracted from ("mtk-scpsys-mt6899.c:<line>").
 */
struct mt6899_bp_step {
	u8 ctrl;		/* enum mt6899_bp_ctrl */
	u8 domain;		/* MT6899_POWER_DOMAIN_* of that ctrl */
	u8 regmap;		/* enum mt6899_bp_regmap */
	u32 set_offs;
	u32 clr_offs;
	u32 sta_offs;
	u32 mask;
	const char *vendor_ref;
};

#define MT6899_BP_STEP(_ctrl, _domain, _regmap, _set, _clr, _sta,	\
		       _mask, _ref)					\
	{								\
		.ctrl = (_ctrl),					\
		.domain = (_domain),					\
		.regmap = (_regmap),					\
		.set_offs = (_set),					\
		.clr_offs = (_clr),					\
		.sta_offs = (_sta),					\
		.mask = (_mask),					\
		.vendor_ref = (_ref),					\
	}

/*
 * The registry.  Empty today: 0 of 62 vendor steps extracted.
 * Entries go here in vendor bp_table order, one MT6899_BP_STEP
 * per line, e.g. (shape only, not a real step):
 * MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_MD,
 *		  MT6899_BP_REGMAP_EMI_NEMICFG_AO,
 *		  0x0000, 0x0000, 0x0000, 0x0, "mtk-scpsys-mt6899.c:0"),
 * The checker rejects zero masks and unaligned offsets, so a
 * placeholder like the shape above can never pass as a step.
 */
static const struct mt6899_bp_step mt6899_bp_steps[] __maybe_unused = {
};

static_assert(ARRAY_SIZE(mt6899_bp_steps) == MT6899_BP_PORTED_STEPS,
	      "bp registry size must match MT6899_BP_PORTED_STEPS");
static_assert(MT6899_BP_PORTED_STEPS <= MT6899_BP_VENDOR_STEPS,
	      "ported bp steps exceed vendor table");
static_assert(MT6899_BP_REGMAP_COUNT == 4, "vendor regmap count");

#endif /* __PMDOMAIN_MEDIATEK_MT6899_BP_STEPS_H */
