/* SPDX-License-Identifier: (GPL-2.0-only OR BSD-2-Clause) */
/*
 * Copyright (c) 2024 MediaTek Inc.
 *
 * MT6899 power domain IDs, verbatim from the vendor header
 * (kernel_device_modules-6.6/include/dt-bindings/power/mt6899-power.h,
 * read on the local build machine 2026-12-26).  Two controllers share the ID space
 * shape but not the numbering: SPM (scpsys) domains are 0..6 and HFRP
 * (hfrpsys) domains are 0..24, so an ID is only meaningful together
 * with the power-controller node it is referenced through.
 */

#ifndef _DT_BINDINGS_POWER_MEDIATEK_MT6899_POWER_H
#define _DT_BINDINGS_POWER_MEDIATEK_MT6899_POWER_H

/* SPM (mediatek,mt6899-power-controller) */
#define MT6899_POWER_DOMAIN_MD				0
#define MT6899_POWER_DOMAIN_CONN			1
#define MT6899_POWER_DOMAIN_PERI_USB0			2
#define MT6899_POWER_DOMAIN_PERI_AUDIO			3
#define MT6899_POWER_DOMAIN_ADSP_AO			4
#define MT6899_POWER_DOMAIN_ADSP_INFRA			5
#define MT6899_POWER_DOMAIN_ADSP_TOP_DORMANT		6
#define MT6899_SPM_POWER_DOMAIN_NR			7

/* HFRP (mediatek,mt6899-hfrp-power-controller / -hwv-hfrp-) */
#define MT6899_POWER_DOMAIN_MM_INFRA			0
#define MT6899_POWER_DOMAIN_ISP_VCORE			1
#define MT6899_POWER_DOMAIN_ISP_MAIN			2
#define MT6899_POWER_DOMAIN_ISP_TRAW			3
#define MT6899_POWER_DOMAIN_ISP_DIP1			4
#define MT6899_POWER_DOMAIN_VDE0			5
#define MT6899_POWER_DOMAIN_VDE1			6
#define MT6899_POWER_DOMAIN_VEN0			7
#define MT6899_POWER_DOMAIN_VEN1			8
#define MT6899_POWER_DOMAIN_CAM_VCORE			9
#define MT6899_POWER_DOMAIN_CAM_MAIN			10
#define MT6899_POWER_DOMAIN_CAM_MRAW			11
#define MT6899_POWER_DOMAIN_CAM_SUBA			12
#define MT6899_POWER_DOMAIN_CAM_SUBB			13
#define MT6899_POWER_DOMAIN_CAM_SUBC			14
#define MT6899_POWER_DOMAIN_CAM_CCU			15
#define MT6899_POWER_DOMAIN_CAM_CCU_AO			16
#define MT6899_POWER_DOMAIN_DISP_VCORE			17
#define MT6899_POWER_DOMAIN_DIS1_SHUTDOWN		18
#define MT6899_POWER_DOMAIN_MML0_SHUTDOWN		19
#define MT6899_POWER_DOMAIN_MML1_SHUTDOWN		20
#define MT6899_POWER_DOMAIN_DIS0_SHUTDOWN		21
#define MT6899_POWER_DOMAIN_OVL0_SHUTDOWN		22
#define MT6899_POWER_DOMAIN_DP_TX			23
#define MT6899_POWER_DOMAIN_CSI_RX			24
#define MT6899_HFRP_POWER_DOMAIN_NR			25

#endif /* _DT_BINDINGS_POWER_MEDIATEK_MT6899_POWER_H */
