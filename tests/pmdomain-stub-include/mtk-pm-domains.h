/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Minimal host/aarch64 stub of upstream mtk-pm-domains.h: only the
 * types/fields mt6899-pm-domains.h touches, with upstream field
 * names.  NOT a kernel build and NOT evidence of upstream probe
 * semantics (hole handling, bp_cfg, rtff) -- see README.
 */
#ifndef __STUB_MTK_PM_DOMAINS_H
#define __STUB_MTK_PM_DOMAINS_H

#include <stddef.h>
#include <stdint.h>

#define static_assert _Static_assert /* kernel macro */
#define BIT(n) (1U << (n))
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))

enum { MTK_SCPD_MODEM_PWRSEQ = BIT(0), MTK_SCPD_EXT_BUCK_ISO = BIT(1),
       MTK_SCPD_SRAM_ISO = BIT(2) };
enum { SCPSYS_RTFF_TYPE_GENERIC = 1 };
enum { SCPSYS_MTCMOS_TYPE_DIRECT_CTL = 1, SCPSYS_MTCMOS_TYPE_HW_VOTER = 2 };

struct scpsys_domain_data {
	const char *name;
	uint32_t sta_mask, sta2nd_mask, ctl_offs;
	uint32_t pwr_sta_offs, pwr_sta2nd_offs;
	uint32_t sram_pdn_bits, sram_pdn_ack_bits;
	uint32_t ext_buck_iso_offs, ext_buck_iso_mask;
	uint32_t caps;
	int rtff_type;
};

struct scpsys_hwv_domain_data {
	const char *name;
	uint32_t set, clr, done, en, set_sta, clr_sta;
	int setclr_bit;
};

struct scpsys_soc_data {
	const struct scpsys_domain_data *domains_data;
	int num_domains;
	const struct scpsys_hwv_domain_data *hwv_domains_data;
	int num_hwv_domains;
	int type;
};

#endif
