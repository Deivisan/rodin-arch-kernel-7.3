/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * MediaTek MT6899 (rodin) SCPSYS/HFRPSYS power domain data.
 *
 * NAO-FLASHABLE bring-up skeleton: this data is compiled and reviewed
 * offline only.  The DTS nodes are status = "disabled", so nothing
 * here probes, and no flash/reboot/UFS write is authorised by it.
 *
 * Source of every offset/bit below: vendor driver
 * drivers/soc/mediatek/mtk-scpsys-mt6899.c and vendor DTS
 * arch/arm64/boot/dts/mediatek/mt6899.dts (kernel_device_modules-6.6,
 * read on the local build machine 2026-12-26).  Nothing was invented; what could
 * not be mapped onto the upstream generic driver is listed as a
 * blocker instead of being approximated silently:
 *
 *  - Vendor caps MTK_SCPD_IS_PWR_CON_ON means the PWR_ACK/PWR_ACK_2ND
 *    bits (BIT(30)/BIT(31)) live in the domain control register
 *    itself, not in the shared status registers (vendor pwr_sta
 *    0xF28/0xF2C).  Mapped to sta_mask/sta2nd_mask with
 *    pwr_sta_offs == ctl_offs, keeping the non-simple ctl power
 *    sequence so SRAM power-down bits still run.  Unproven on HW.
 *  - Bus protection: all 62 vendor bp_table steps are registered
 *    verbatim in mt6899-bp-steps.h, but none is lowered into
 *    bp_cfg: upstream bus-prot blocks have no EMI nemi/semi entry
 *    and the IFR/VLP regmap mapping is unproven, so bp_cfg stays
 *    empty and enabling a domain would skip bus protection.
 *    Do not flip the DTS node to "okay" before lowering + HW.
 *  - Vendor WAIT_VCP / VCP-ready checks (HFRP) and basic/subsys
 *    clock names are not ported; clocks come from the DTS child
 *    nodes once topckgen/camsys clock drivers exist.
 *  - adsp-top-dormant SRAM bits are sleep bits (GENMASK(9,9) /
 *    ack GENMASK(13,13)), not power-down bits; omitted rather than
 *    fed to the upstream SRAM power-down path.
 *  - mm-infra is HW-voter managed through a different regmap
 *    (mminfra-hwv, set/clr 0x404/0x408, done 0x91c) and is left as
 *    a hole in both HFRP tables until that block is described.
 *  - Subdomain hierarchy (vendor scp_subdomain_*): SPM
 *    adsp-ao > adsp-infra > adsp-top-dormant; HFRP chains under
 *    mm-infra / isp-vcore / cam-vcore / disp-vcore / dis1-shutdown.
 *    Expressed as DTS child nesting where both ends are direct-ctl;
 *    cross-controller chains cannot nest and need genpd subdomain
 *    wiring in the probe path (blocker).
 */

#ifndef __PMDOMAIN_MEDIATEK_MT6899_PM_DOMAINS_H
#define __PMDOMAIN_MEDIATEK_MT6899_PM_DOMAINS_H

#include <dt-bindings/power/mediatek,mt6899-power.h>
#include "mtk-pm-domains.h"

/*
 * EMI bus-protection gate (fail-closed, NAO-FLASHABLE, HW=0).
 *
 * Vendor bp_table (mtk-scpsys-mt6899.c) has 62 steps over the 32
 * domains (7 SPM + 25 HFRP) on the infra-ifrbus-ao, emi-nemicfg-ao,
 * emi-semicfg-ao and vlpcfg regmaps.  All 62 steps are extracted
 * into the registry in mt6899-bp-steps.h (structured
 * MT6899_BP_STEP(ctrl, domain, regmap, set, clr, sta, mask,
 * ignore_clr_ack, vendor_ref)) and, tuple-for-tuple, into
 * scripts/mt6899-bp-vendor-manifest.json (vendor sha256 pinned),
 * so MT6899_BP_PORTED_STEPS is 62 -- registry-complete, NOT
 * lowered: bp_cfg stays empty, upstream_block[] stays -1 and
 * MT6899_SCPSYS_ENABLE_ALLOWED stays 0.  The checker
 * recounts, cross-checks registry against manifest tuple-for-tuple
 * (62 invented steps without vendor proof fail), requires the four
 * regmaps as mediatek,bus-prot phandles in the DTS, and refuses any
 * scpsys/hfrpsys status flip to "okay" until all of that holds.
 * Do not raise MT6899_SCPSYS_ENABLE_ALLOWED before then.
 */
#define MT6899_BP_VENDOR_STEPS		62
#define MT6899_BP_PORTED_STEPS		62
/*
 * Steps actually lowered into the per-domain bus-protection
 * config of the generic driver.  Registry-complete (62/62 above)
 * is not lowered: today this is 0, every upstream_block[] entry
 * in mt6899-bp-steps.h is -1 and no domain carries any
 * bus-protection entry, so enabling a controller now would power
 * domains -- md included, without its EMI nemi/semi steps --
 * with no bus protection at all.  A future lowering lane must
 * raise this in the same change that emits each lowered entry
 * and proves its regmap mapping; the guards below make
 * MT6899_SCPSYS_ENABLE_ALLOWED=1 a build error until then.
 * (Before this counter existed the only build-time guard was
 * ENABLE==0 || PORTED==VENDOR, already true at 62/62, so
 * flipping ENABLE to 1 compiled cleanly with zero steps
 * lowered and nothing in C consumed the flag.)
 */
#define MT6899_BP_LOWERED_STEPS		0
#define MT6899_SCPSYS_ENABLE_ALLOWED	0

#if MT6899_SCPSYS_ENABLE_ALLOWED && \
    MT6899_BP_LOWERED_STEPS < MT6899_BP_VENDOR_STEPS
#error "MT6899 SCPSYS/HFRPSYS enable with EMI bus-protection not lowered: MT6899_BP_LOWERED_STEPS < MT6899_BP_VENDOR_STEPS (fail-closed, NAO-FLASHABLE)"
#endif
#if MT6899_BP_LOWERED_STEPS > MT6899_BP_PORTED_STEPS
#error "MT6899_BP_LOWERED_STEPS exceeds registered vendor steps"
#endif

#include "mt6899-bp-steps.h"

#define MT6899_PWR_ACK			BIT(30)
#define MT6899_PWR_ACK_2ND		BIT(31)

/* SPM: scpsys@1c001000, direct control, vendor ctl_offs 0xE00.. */
static const struct scpsys_domain_data scpsys_domain_data_mt6899[] = {
	[MT6899_POWER_DOMAIN_MD] = {
		.name = "md",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE00,
		.pwr_sta_offs = 0xE00,
		.pwr_sta2nd_offs = 0xE00,
		.ext_buck_iso_offs = 0xF18,
		.ext_buck_iso_mask = 0x3,
		.caps = MTK_SCPD_MODEM_PWRSEQ | MTK_SCPD_EXT_BUCK_ISO,
	},
	[MT6899_POWER_DOMAIN_CONN] = {
		.name = "conn",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE04,
		.pwr_sta_offs = 0xE04,
		.pwr_sta2nd_offs = 0xE04,
		/* vendor: BYPASS_INIT_ON, no upstream equivalent yet */
	},
	[MT6899_POWER_DOMAIN_PERI_USB0] = {
		.name = "peri-usb0",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE10,
		.pwr_sta_offs = 0xE10,
		.pwr_sta2nd_offs = 0xE10,
		.sram_pdn_bits = BIT(8),
		.sram_pdn_ack_bits = BIT(12),
	},
	[MT6899_POWER_DOMAIN_PERI_AUDIO] = {
		.name = "peri-audio",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE14,
		.pwr_sta_offs = 0xE14,
		.pwr_sta2nd_offs = 0xE14,
		.sram_pdn_bits = BIT(8),
		.sram_pdn_ack_bits = BIT(12),
	},
	[MT6899_POWER_DOMAIN_ADSP_AO] = {
		.name = "adsp-ao",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE34,
		.pwr_sta_offs = 0xE34,
		.pwr_sta2nd_offs = 0xE34,
	},
	[MT6899_POWER_DOMAIN_ADSP_INFRA] = {
		.name = "adsp-infra",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE30,
		.pwr_sta_offs = 0xE30,
		.pwr_sta2nd_offs = 0xE30,
	},
	[MT6899_POWER_DOMAIN_ADSP_TOP_DORMANT] = {
		.name = "adsp-top-dormant",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE2C,
		.pwr_sta_offs = 0xE2C,
		.pwr_sta2nd_offs = 0xE2C,
		.caps = MTK_SCPD_SRAM_ISO,
	},
};

static const struct scpsys_soc_data mt6899_scpsys_data = {
	.domains_data = scpsys_domain_data_mt6899,
	.num_domains = MT6899_SPM_POWER_DOMAIN_NR,
	.type = SCPSYS_MTCMOS_TYPE_DIRECT_CTL,
};

/*
 * HFRP direct-control domains.  HW-voter domains (isp-vcore, vde*,
 * ven*, cam-vcore, dis1-shutdown) are holes here (.name == NULL,
 * sta_mask == 0) and live in the HWV table below; mm-infra (ID 0)
 * is a hole in both, see header note.  Hole behaviour of the
 * upstream probe path is NOT proven, so fail-closed is enforced
 * structurally instead: the DTS lists no child for any hole ID and
 * scripts/check_mt6899_pmdomain.py refuses a DTS/patch that
 * references one.  Do not rely on the driver rejecting a hole.
 */
#define MT6899_HFRP_DOMAIN(_name, _ctl)					\
	{								\
		.name = _name,						\
		.sta_mask = MT6899_PWR_ACK,				\
		.sta2nd_mask = MT6899_PWR_ACK_2ND,			\
		.ctl_offs = _ctl,					\
		.pwr_sta_offs = _ctl,					\
		.pwr_sta2nd_offs = _ctl,				\
		.sram_pdn_bits = BIT(8),				\
		.sram_pdn_ack_bits = BIT(12),				\
	}

static const struct scpsys_domain_data hfrpsys_domain_data_mt6899[] = {
	/* holes: MM_INFRA(0) both tables; ISP_VCORE(1), VDE0/1(5,6),
	 * VEN0/1(7,8), CAM_VCORE(9), DIS1_SHUTDOWN(18) in HWV table */
	[MT6899_POWER_DOMAIN_ISP_MAIN] =
		MT6899_HFRP_DOMAIN("isp-main", 0xE48),
	[MT6899_POWER_DOMAIN_ISP_TRAW] =
		MT6899_HFRP_DOMAIN("isp-traw", 0xE40),
	[MT6899_POWER_DOMAIN_ISP_DIP1] =
		MT6899_HFRP_DOMAIN("isp-dip1", 0xE44),
	[MT6899_POWER_DOMAIN_CAM_MAIN] =
		MT6899_HFRP_DOMAIN("cam-main", 0xE7C),
	[MT6899_POWER_DOMAIN_CAM_MRAW] =
		MT6899_HFRP_DOMAIN("cam-mraw", 0xE6C),
	[MT6899_POWER_DOMAIN_CAM_SUBA] =
		MT6899_HFRP_DOMAIN("cam-suba", 0xE70),
	[MT6899_POWER_DOMAIN_CAM_SUBB] =
		MT6899_HFRP_DOMAIN("cam-subb", 0xE74),
	[MT6899_POWER_DOMAIN_CAM_SUBC] =
		MT6899_HFRP_DOMAIN("cam-subc", 0xE78),
	[MT6899_POWER_DOMAIN_CAM_CCU] = {
		.name = "cam-ccu",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE84,
		.pwr_sta_offs = 0xE84,
		.pwr_sta2nd_offs = 0xE84,
		.sram_pdn_bits = BIT(8),
		.sram_pdn_ack_bits = BIT(12),
		/* vendor MTK_SCPD_NON_CPU_RTFF */
		.rtff_type = SCPSYS_RTFF_TYPE_GENERIC,
	},
	[MT6899_POWER_DOMAIN_CAM_CCU_AO] = {
		.name = "cam-ccu-ao",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE88,
		.pwr_sta_offs = 0xE88,
		.pwr_sta2nd_offs = 0xE88,
	},
	[MT6899_POWER_DOMAIN_DISP_VCORE] = {
		.name = "disp-vcore",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE8C,
		.pwr_sta_offs = 0xE8C,
		.pwr_sta2nd_offs = 0xE8C,
	},
	[MT6899_POWER_DOMAIN_MML0_SHUTDOWN] = {
		.name = "mml0-shutdown",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE90,
		.pwr_sta_offs = 0xE90,
		.pwr_sta2nd_offs = 0xE90,
		.sram_pdn_bits = BIT(8),
		.sram_pdn_ack_bits = BIT(12),
		.caps = MTK_SCPD_SRAM_ISO,
		.rtff_type = SCPSYS_RTFF_TYPE_GENERIC,
	},
	[MT6899_POWER_DOMAIN_MML1_SHUTDOWN] = {
		.name = "mml1-shutdown",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE94,
		.pwr_sta_offs = 0xE94,
		.pwr_sta2nd_offs = 0xE94,
		.sram_pdn_bits = BIT(8),
		.sram_pdn_ack_bits = BIT(12),
		.caps = MTK_SCPD_SRAM_ISO,
		.rtff_type = SCPSYS_RTFF_TYPE_GENERIC,
	},
	[MT6899_POWER_DOMAIN_DIS0_SHUTDOWN] = {
		.name = "dis0-shutdown",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xE98,
		.pwr_sta_offs = 0xE98,
		.pwr_sta2nd_offs = 0xE98,
		.sram_pdn_bits = BIT(8),
		.sram_pdn_ack_bits = BIT(12),
		.caps = MTK_SCPD_SRAM_ISO,
	},
	[MT6899_POWER_DOMAIN_OVL0_SHUTDOWN] = {
		.name = "ovl0-shutdown",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xEA0,
		.pwr_sta_offs = 0xEA0,
		.pwr_sta2nd_offs = 0xEA0,
		.sram_pdn_bits = BIT(8),
		.sram_pdn_ack_bits = BIT(12),
		.caps = MTK_SCPD_SRAM_ISO,
	},
	[MT6899_POWER_DOMAIN_DP_TX] =
		MT6899_HFRP_DOMAIN("dp-tx", 0xEB0),
	[MT6899_POWER_DOMAIN_CSI_RX] = {
		.name = "csi-rx",
		.sta_mask = MT6899_PWR_ACK,
		.sta2nd_mask = MT6899_PWR_ACK_2ND,
		.ctl_offs = 0xEB4,
		.pwr_sta_offs = 0xEB4,
		.pwr_sta2nd_offs = 0xEB4,
	},
};

#undef MT6899_HFRP_DOMAIN

static const struct scpsys_soc_data mt6899_hfrpsys_data = {
	.domains_data = hfrpsys_domain_data_mt6899,
	.num_domains = MT6899_HFRP_POWER_DOMAIN_NR,
	.type = SCPSYS_MTCMOS_TYPE_DIRECT_CTL,
};

/*
 * HFRP HW-voter domains, vendor mm-hw-ccf-regmap offsets
 * (set 0x198 / clr 0x19c / done 0x141c / en 0x1410 /
 *  set_sta 0x146c / clr_sta 0x1470, shift = hwv_shift).
 * The regmap base is a separate DT node upstream; until the
 * mm-hw-ccf block is described, no DTS node references this data.
 * Indexed by HFRP domain ID, so the array is sparse: IDs without
 * an entry (incl. MM_INFRA 0 and every direct-ctl ID) are holes
 * with .name == NULL, and num_hwv_domains == DIS1_SHUTDOWN + 1
 * (19), not the entry count (7).  Vendor shift 2 is unassigned in
 * the recorded data (between cam-vcore 1 and vde0 3); it is left
 * unused rather than attributed to mm-infra without evidence.
 */
#define MT6899_HWV_DOMAIN(_name, _shift)				\
	{								\
		.name = _name,						\
		.set = 0x0198,						\
		.clr = 0x019C,						\
		.done = 0x141C,						\
		.en = 0x1410,						\
		.set_sta = 0x146C,					\
		.clr_sta = 0x1470,					\
		.setclr_bit = _shift,					\
	}

static const struct scpsys_hwv_domain_data
hfrpsys_hwv_domain_data_mt6899[] = {
	[MT6899_POWER_DOMAIN_ISP_VCORE] =
		MT6899_HWV_DOMAIN("isp-vcore", 0),
	[MT6899_POWER_DOMAIN_VDE0] =
		MT6899_HWV_DOMAIN("vde0", 3),
	[MT6899_POWER_DOMAIN_VDE1] =
		MT6899_HWV_DOMAIN("vde1", 4),
	[MT6899_POWER_DOMAIN_VEN0] =
		MT6899_HWV_DOMAIN("ven0", 5),
	[MT6899_POWER_DOMAIN_VEN1] =
		MT6899_HWV_DOMAIN("ven1", 6),
	[MT6899_POWER_DOMAIN_CAM_VCORE] =
		MT6899_HWV_DOMAIN("cam-vcore", 1),
	[MT6899_POWER_DOMAIN_DIS1_SHUTDOWN] =
		MT6899_HWV_DOMAIN("dis1-shutdown", 7),
};

#undef MT6899_HWV_DOMAIN

static const struct scpsys_soc_data mt6899_hfrpsys_hwv_data = {
	.hwv_domains_data = hfrpsys_hwv_domain_data_mt6899,
	.num_hwv_domains = ARRAY_SIZE(hfrpsys_hwv_domain_data_mt6899),
	.type = SCPSYS_MTCMOS_TYPE_HW_VOTER,
};

/*
 * Shape guards: a renumbered NR/last dt-bindings ID or a truncated
 * table must break the build.  (Dropping a middle entry keeps
 * ARRAY_SIZE, so per-entry name/ctl checks live in the checker.)
 * Hole/name checks are not ICEs, so they live
 * in scripts/check_mt6899_pmdomain.py + tests/host_test_pmdomain.c.
 */
static_assert(ARRAY_SIZE(scpsys_domain_data_mt6899) ==
	      MT6899_SPM_POWER_DOMAIN_NR, "spm table size");
static_assert(ARRAY_SIZE(hfrpsys_domain_data_mt6899) ==
	      MT6899_HFRP_POWER_DOMAIN_NR, "hfrp table size");
static_assert(ARRAY_SIZE(hfrpsys_hwv_domain_data_mt6899) ==
	      MT6899_POWER_DOMAIN_DIS1_SHUTDOWN + 1, "hwv sparse size");
static_assert(MT6899_BP_PORTED_STEPS <= MT6899_BP_VENDOR_STEPS, "bp steps");
static_assert(MT6899_BP_LOWERED_STEPS <= MT6899_BP_PORTED_STEPS,
	      "lowered bp steps exceed registry");
static_assert(MT6899_SCPSYS_ENABLE_ALLOWED == 0 ||
	      MT6899_BP_LOWERED_STEPS == MT6899_BP_VENDOR_STEPS,
	      "enable gate: all vendor bp steps must be lowered first");

#endif /* __PMDOMAIN_MEDIATEK_MT6899_PM_DOMAINS_H */
