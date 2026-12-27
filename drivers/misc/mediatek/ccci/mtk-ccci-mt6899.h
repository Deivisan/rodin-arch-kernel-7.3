/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 modem (CCCI) skeleton -- Linux 7.3 rodin.
 *
 * NAO-FLASHABLE, HW=0.  Window data mirrors mt6899-modem.dtsi
 * (live 6.6 DT inventory, see that file); nothing here is a
 * measured hardware fact beyond that inventory.  The dpmaif
 * window size is unknown in the inventory and stays 0 rather
 * than invented.
 */
#ifndef MTK_CCCI_MT6899_H
#define MTK_CCCI_MT6899_H

#include <linux/types.h>

struct mtk_ccci_window {
	const char *name;
	phys_addr_t base;
	resource_size_t size;	/* 0 = unknown, not invented */
};

/*
 * Canonical load/probe order (fail-closed, HW=0): the CCIF HIF
 * must come up before the MD sequencer, and the DPMAIF data
 * path last -- the 6.6 HS1 failure was exactly ccifdriver
 * unbound while consumers expected it.  Consumers probing
 * before their predecessor is ready must never start the MD;
 * in this skeleton every stage refuses with -ENODEV.
 * Cross-checked by scripts/check-rodin-ccci-ccif-load-order.py
 * and scripts/check-rodin-modem-ccci-skeleton.py.
 */
enum mtk_ccci_stage {
	MTK_CCCI_STAGE_CCIF = 0,
	MTK_CCCI_STAGE_MDDRIVER = 1,
	MTK_CCCI_STAGE_DPMAIF = 2,
	MTK_CCCI_NR_STAGES,
};

enum mtk_ccci_window_id {
	MT6899_CCCI_MDDRIVER,
	MT6899_CCCI_CCIF_AP,
	MT6899_CCCI_CCIF_MD,
	MT6899_CCCI_DPMAIF,
	MT6899_CCCI_NR_WINDOWS,
};

#endif /* MTK_CCCI_MT6899_H */
