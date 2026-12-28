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
 * kernel_device_modules-6.6, read on the local build machine 2026-12-26 and
 * recorded in mt6899-pm-domains.h): the vendor bp_table carries 62
 * bus-protection steps over the 32 domains (7 SPM + 25 HFRP) using
 * four regmaps: infra-ifrbus-ao, emi-nemicfg-ao, emi-semicfg-ao and
 * vlpcfg.  All 62 steps are now registered below verbatim (set/clr/
 * sta offsets, mask, ignore_clr_ack, vendor line), extracted from
 * the vendor table pinned by sha256 in the manifest.  Registry
 * completeness is NOT enablement: no step is lowered into bp_cfg,
 * every upstream_block stays -1 and both controllers stay
 * disabled until the EMI blocks exist upstream and HW proof plus
 * explicit maintainer approval land.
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
 * Lowering one step into bp_cfg (future lane, not done here)
 * means, in the same change: prove the regmap -> upstream block
 * mapping in the manifest, set upstream_block[] accordingly and
 * emit BUS_PROT_WR or BUS_PROT_WR_IGN per ignore_clr_ack (59 IGN,
 * only the 3 md steps wait for the clear ack).  The checker
 * rejects direct bp_cfg/BUS_PROT entries until that proof exists,
 * even with the registry complete.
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

/*
 * This registry is only meaningful under the gate defines from
 * mt6899-pm-domains.h, which must be included first (it defines
 * the counters, then includes this file).  Refuse a standalone
 * inclusion instead of compiling the 62 tuples with the enable
 * gate silently absent.
 */
#if !defined(MT6899_BP_VENDOR_STEPS) || \
    !defined(MT6899_BP_PORTED_STEPS) || \
    !defined(MT6899_BP_LOWERED_STEPS) || \
    !defined(MT6899_SCPSYS_ENABLE_ALLOWED)
#error "include mt6899-pm-domains.h, not mt6899-bp-steps.h directly (EMI bus-protection gate defines missing)"
#endif
#if MT6899_SCPSYS_ENABLE_ALLOWED && \
    MT6899_BP_LOWERED_STEPS < MT6899_BP_VENDOR_STEPS
#error "MT6899 enable with EMI bus-protection registry not lowered (fail-closed, NAO-FLASHABLE)"
#endif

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
static const int mt6899_bp_regmap_upstream_block[MT6899_BP_REGMAP_COUNT]
	__maybe_unused = {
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
	bool ignore_clr_ack;	/* BUS_PROT_IGN vs BUS_PROT */
	const char *vendor_ref;
};

#define MT6899_BP_STEP(_ctrl, _domain, _regmap, _set, _clr, _sta,	\
		       _mask, _ign, _ref)				\
	{								\
		.ctrl = (_ctrl),					\
		.domain = (_domain),					\
		.regmap = (_regmap),					\
		.set_offs = (_set),					\
		.clr_offs = (_clr),					\
		.sta_offs = (_sta),					\
		.mask = (_mask),					\
		.ignore_clr_ack = (_ign),				\
		.vendor_ref = (_ref),					\
	}

/*
 * The registry: 62/62 vendor steps in bp_table order (IFR 45,
 * EMI nemi 1 + semi 1 on md, VLP 15; 59 ignore_clr_ack, only the
 * 3 md steps wait for the ack).  Data only -- nothing here is
 * lowered into bp_cfg or probed.
 */
static const struct mt6899_bp_step mt6899_bp_steps[] __maybe_unused = {
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_MD,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0024, 0x0028,
		       0x002c, 0x60000000,
		       false,
		       "mtk-scpsys-mt6899.c:202"), /* md */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_MD,
		       MT6899_BP_REGMAP_EMI_NEMICFG_AO, 0x0084, 0x0088,
		       0x008c, 0x000000c0,
		       false,
		       "mtk-scpsys-mt6899.c:204"), /* md */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_MD,
		       MT6899_BP_REGMAP_EMI_SEMICFG_AO, 0x0084, 0x0088,
		       0x008c, 0x000000c0,
		       false,
		       "mtk-scpsys-mt6899.c:206"), /* md */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_CONN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0004, 0x0008,
		       0x000c, 0x02000000,
		       true,
		       "mtk-scpsys-mt6899.c:215"), /* conn */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_CONN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x01c4, 0x01c8,
		       0x01cc, 0x00000002,
		       true,
		       "mtk-scpsys-mt6899.c:217"), /* conn */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_CONN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0004, 0x0008,
		       0x000c, 0x04000000,
		       true,
		       "mtk-scpsys-mt6899.c:219"), /* conn */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_CONN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x01c4, 0x01c8,
		       0x01cc, 0x00000001,
		       true,
		       "mtk-scpsys-mt6899.c:221"), /* conn */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_PERI_USB0,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x00e4, 0x00e8,
		       0x00ec, 0x00000200,
		       true,
		       "mtk-scpsys-mt6899.c:232"), /* peri-usb0 */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_PERI_AUDIO,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x00e4, 0x00e8,
		       0x00ec, 0x00000040,
		       true,
		       "mtk-scpsys-mt6899.c:244"), /* peri-audio */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_TOP_DORMANT,
		       MT6899_BP_REGMAP_VLPCFG, 0x0214, 0x0218,
		       0x0220, 0x00054000,
		       true,
		       "mtk-scpsys-mt6899.c:255"), /* adsp-top-dormant */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_TOP_DORMANT,
		       MT6899_BP_REGMAP_VLPCFG, 0x0214, 0x0218,
		       0x0220, 0x02000000,
		       true,
		       "mtk-scpsys-mt6899.c:257"), /* adsp-top-dormant */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_TOP_DORMANT,
		       MT6899_BP_REGMAP_VLPCFG, 0x0234, 0x0238,
		       0x0240, 0x00104000,
		       true,
		       "mtk-scpsys-mt6899.c:259"), /* adsp-top-dormant */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_INFRA,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0804, 0x0808,
		       0x080c, 0x00008000,
		       true,
		       "mtk-scpsys-mt6899.c:269"), /* adsp-infra */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_INFRA,
		       MT6899_BP_REGMAP_VLPCFG, 0x0214, 0x0218,
		       0x0220, 0x00854000,
		       true,
		       "mtk-scpsys-mt6899.c:271"), /* adsp-infra */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_INFRA,
		       MT6899_BP_REGMAP_VLPCFG, 0x0234, 0x0238,
		       0x0240, 0x00010000,
		       true,
		       "mtk-scpsys-mt6899.c:273"), /* adsp-infra */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_INFRA,
		       MT6899_BP_REGMAP_VLPCFG, 0x0214, 0x0218,
		       0x0220, 0x02000000,
		       true,
		       "mtk-scpsys-mt6899.c:275"), /* adsp-infra */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_INFRA,
		       MT6899_BP_REGMAP_VLPCFG, 0x0234, 0x0238,
		       0x0240, 0x00024000,
		       true,
		       "mtk-scpsys-mt6899.c:277"), /* adsp-infra */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_INFRA,
		       MT6899_BP_REGMAP_VLPCFG, 0x0214, 0x0218,
		       0x0220, 0x00600000,
		       true,
		       "mtk-scpsys-mt6899.c:279"), /* adsp-infra */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_INFRA,
		       MT6899_BP_REGMAP_VLPCFG, 0x0234, 0x0238,
		       0x0240, 0x00640000,
		       true,
		       "mtk-scpsys-mt6899.c:281"), /* adsp-infra */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_AO,
		       MT6899_BP_REGMAP_VLPCFG, 0x0234, 0x0238,
		       0x0240, 0x01010000,
		       true,
		       "mtk-scpsys-mt6899.c:291"), /* adsp-ao */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_AO,
		       MT6899_BP_REGMAP_VLPCFG, 0x0214, 0x0218,
		       0x0220, 0x00800000,
		       true,
		       "mtk-scpsys-mt6899.c:293"), /* adsp-ao */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_AO,
		       MT6899_BP_REGMAP_VLPCFG, 0x0234, 0x0238,
		       0x0240, 0x00020000,
		       true,
		       "mtk-scpsys-mt6899.c:295"), /* adsp-ao */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_AO,
		       MT6899_BP_REGMAP_VLPCFG, 0x0214, 0x0218,
		       0x0220, 0x00600000,
		       true,
		       "mtk-scpsys-mt6899.c:297"), /* adsp-ao */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_AO,
		       MT6899_BP_REGMAP_VLPCFG, 0x0234, 0x0238,
		       0x0240, 0x00740000,
		       true,
		       "mtk-scpsys-mt6899.c:299"), /* adsp-ao */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_AO,
		       MT6899_BP_REGMAP_VLPCFG, 0x0234, 0x0238,
		       0x0240, 0x02800000,
		       true,
		       "mtk-scpsys-mt6899.c:301"), /* adsp-ao */
	MT6899_BP_STEP(MT6899_BP_CTRL_SPM, MT6899_POWER_DOMAIN_ADSP_AO,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0804, 0x0808,
		       0x080c, 0x00300000,
		       true,
		       "mtk-scpsys-mt6899.c:303"), /* adsp-ao */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_ISP_TRAW,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00000080,
		       true,
		       "mtk-scpsys-mt6899.c:333"), /* isp-traw */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_ISP_TRAW,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00004000,
		       true,
		       "mtk-scpsys-mt6899.c:335"), /* isp-traw */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_ISP_DIP1,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00000004,
		       true,
		       "mtk-scpsys-mt6899.c:346"), /* isp-dip1 */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_ISP_DIP1,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00000008,
		       true,
		       "mtk-scpsys-mt6899.c:348"), /* isp-dip1 */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_ISP_MAIN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x01e4, 0x01e8,
		       0x01ec, 0x00000008,
		       true,
		       "mtk-scpsys-mt6899.c:360"), /* isp-main */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_ISP_MAIN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x01e4, 0x01e8,
		       0x01ec, 0x00000020,
		       true,
		       "mtk-scpsys-mt6899.c:362"), /* isp-main */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_ISP_MAIN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00000001,
		       true,
		       "mtk-scpsys-mt6899.c:364"), /* isp-main */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_ISP_MAIN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00000002,
		       true,
		       "mtk-scpsys-mt6899.c:366"), /* isp-main */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_CAM_MRAW,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x01e4, 0x01e8,
		       0x01ec, 0x00000080,
		       true,
		       "mtk-scpsys-mt6899.c:444"), /* cam-mraw */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_CAM_MRAW,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x01e4, 0x01e8,
		       0x01ec, 0x04000000,
		       true,
		       "mtk-scpsys-mt6899.c:446"), /* cam-mraw */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_CAM_SUBA,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00000200,
		       true,
		       "mtk-scpsys-mt6899.c:459"), /* cam-suba */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_CAM_SUBA,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00000040,
		       true,
		       "mtk-scpsys-mt6899.c:461"), /* cam-suba */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_CAM_SUBB,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x01e4, 0x01e8,
		       0x01ec, 0x00000200,
		       true,
		       "mtk-scpsys-mt6899.c:474"), /* cam-subb */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_CAM_SUBB,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00000100,
		       true,
		       "mtk-scpsys-mt6899.c:476"), /* cam-subb */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_CAM_SUBC,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00000800,
		       true,
		       "mtk-scpsys-mt6899.c:489"), /* cam-subc */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_CAM_SUBC,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00000400,
		       true,
		       "mtk-scpsys-mt6899.c:491"), /* cam-subc */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_CAM_MAIN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x01e4, 0x01e8,
		       0x01ec, 0x00010000,
		       true,
		       "mtk-scpsys-mt6899.c:504"), /* cam-main */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_CAM_MAIN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00000010,
		       true,
		       "mtk-scpsys-mt6899.c:506"), /* cam-main */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_CAM_CCU,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0264, 0x0268,
		       0x026c, 0x00000600,
		       true,
		       "mtk-scpsys-mt6899.c:532"), /* cam-ccu */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_CAM_CCU,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0264, 0x0268,
		       0x026c, 0x00000900,
		       true,
		       "mtk-scpsys-mt6899.c:534"), /* cam-ccu */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_DISP_VCORE,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0204, 0x0208,
		       0x020c, 0x2a800000,
		       true,
		       "mtk-scpsys-mt6899.c:548"), /* disp-vcore */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_DISP_VCORE,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x00030000,
		       true,
		       "mtk-scpsys-mt6899.c:550"), /* disp-vcore */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_DISP_VCORE,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x02a4, 0x02a8,
		       0x02ac, 0x0fc00000,
		       true,
		       "mtk-scpsys-mt6899.c:552"), /* disp-vcore */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_DISP_VCORE,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0204, 0x0208,
		       0x020c, 0x00503404,
		       true,
		       "mtk-scpsys-mt6899.c:554"), /* disp-vcore */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_DISP_VCORE,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x01e4, 0x01e8,
		       0x01ec, 0x00000002,
		       true,
		       "mtk-scpsys-mt6899.c:556"), /* disp-vcore */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_DISP_VCORE,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0204, 0x0208,
		       0x020c, 0x0000080a,
		       true,
		       "mtk-scpsys-mt6899.c:558"), /* disp-vcore */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_DISP_VCORE,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x08002000,
		       true,
		       "mtk-scpsys-mt6899.c:560"), /* disp-vcore */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_MML0_SHUTDOWN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0204, 0x0208,
		       0x020c, 0x00000001,
		       true,
		       "mtk-scpsys-mt6899.c:573"), /* mml0-shutdown */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_MML0_SHUTDOWN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x80000000,
		       true,
		       "mtk-scpsys-mt6899.c:575"), /* mml0-shutdown */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_MML0_SHUTDOWN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x02a4, 0x02a8,
		       0x02ac, 0x00030000,
		       true,
		       "mtk-scpsys-mt6899.c:577"), /* mml0-shutdown */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_MML1_SHUTDOWN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x60000000,
		       true,
		       "mtk-scpsys-mt6899.c:591"), /* mml1-shutdown */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_MML1_SHUTDOWN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x02a4, 0x02a8,
		       0x02ac, 0x000c0000,
		       true,
		       "mtk-scpsys-mt6899.c:593"), /* mml1-shutdown */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_DIS0_SHUTDOWN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0204, 0x0208,
		       0x020c, 0x00240000,
		       true,
		       "mtk-scpsys-mt6899.c:607"), /* dis0-shutdown */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_DIS0_SHUTDOWN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x02a4, 0x02a8,
		       0x02ac, 0x00300000,
		       true,
		       "mtk-scpsys-mt6899.c:609"), /* dis0-shutdown */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_OVL0_SHUTDOWN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x0224, 0x0228,
		       0x022c, 0x17f00000,
		       true,
		       "mtk-scpsys-mt6899.c:636"), /* ovl0-shutdown */
	MT6899_BP_STEP(MT6899_BP_CTRL_HFRP, MT6899_POWER_DOMAIN_OVL0_SHUTDOWN,
		       MT6899_BP_REGMAP_INFRA_IFRBUS_AO, 0x02a4, 0x02a8,
		       0x02ac, 0x000000ff,
		       true,
		       "mtk-scpsys-mt6899.c:638"), /* ovl0-shutdown */
};

static_assert(ARRAY_SIZE(mt6899_bp_steps) == MT6899_BP_PORTED_STEPS,
	      "bp registry size must match MT6899_BP_PORTED_STEPS");
static_assert(MT6899_BP_PORTED_STEPS <= MT6899_BP_VENDOR_STEPS,
	      "ported bp steps exceed vendor table");
static_assert(MT6899_BP_REGMAP_COUNT == 4, "vendor regmap count");

#endif /* __PMDOMAIN_MEDIATEK_MT6899_BP_STEPS_H */
