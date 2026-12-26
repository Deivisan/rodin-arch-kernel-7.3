/* SPDX-License-Identifier: GPL-2.0 */
#ifndef __MTK_WIFI_BT_MT6899_H
#define __MTK_WIFI_BT_MT6899_H

#include <linux/types.h>

/*
 * MT6899 (rodin) Wi-Fi / Bluetooth child nodes -- Linux 7.3 bring-up.
 * NAO-FLASHABLE, HW 0%: DTS nodes are status="disabled", Kconfig is
 * off by default and probe() refuses to bind.  Values transcribed
 * from the vendor wifi@18000000 / bt@18800000 nodes already extracted
 * in mt6899-connsys.dtsi (see 73-connsys-driver-authorial provenance).
 * No firmware name, MAC/BD address, channel or regdom is invented:
 * identity and RF state belong to firmware/NVRAM not ported yet.
 */

struct mtk_wifi_bt_reg {
	const char *name;
	phys_addr_t base;
	resource_size_t size;
};

struct mtk_wifi_bt_data {
	const char *kind;		/* "wifi" or "bt" */
	const struct mtk_wifi_bt_reg *regs;
	unsigned int num_regs;
	unsigned int irqs[2];		/* GIC SPI numbers, vendor DTS */
	u32 emi_size;			/* wifi only; 0 for bt */
	u32 emi_alignment;		/* wifi only; 0 for bt */
	u32 emi_max_addr;		/* wifi only; 0 for bt */
};

extern const struct mtk_wifi_bt_data mtk_wifi_mt6899_data;
extern const struct mtk_wifi_bt_data mtk_bt_mt6899_data;

/* Pure validation, no HW access: ranges, overflow, IRQ sanity. */
bool mtk_wifi_bt_mt6899_data_valid(const struct mtk_wifi_bt_data *data);

#endif /* __MTK_WIFI_BT_MT6899_H */
