/* SPDX-License-Identifier: GPL-2.0 */
#ifndef __MTK_WIFIBT_MT6899_H
#define __MTK_WIFIBT_MT6899_H

#include <linux/types.h>

/*
 * MediaTek MT6899 Wi-Fi + Bluetooth child objects -- Linux 7.3 rodin.
 *
 * NAO-FLASHABLE / HW0: offline validation only.  Both DTS nodes are
 * status = "disabled", CONFIG_MTK_WIFIBT_MT6899 is off (so the
 * obj-$(CONFIG_MTK_WIFIBT_MT6899) object is not built by default) and
 * probe() refuses to bind with -EOPNOTSUPP after validating the DT
 * description.  Nothing here powers the CONN domain, enables a clock,
 * requests an IRQ, maps a register or loads combo firmware.
 *
 * Values are vendor values already extracted in the connsys lane from
 * kernel_device_modules-6.6 mt6899.dts: wifi@18000000, bt@18800000.
 * lab/lane06/checker.py cross-checks C tables against the DTSI.
 */

enum mtk_wifibt_kind {
	MTK_WIFIBT_WIFI = 0,
	MTK_WIFIBT_BT,
};

struct mtk_wifibt_reg_window {
	const char *name;
	phys_addr_t base;
	resource_size_t size;
};

struct mtk_wifibt_child_data {
	enum mtk_wifibt_kind kind;
	const char *name;
	const char *compatible;
	const struct mtk_wifibt_reg_window *regs;
	unsigned int num_regs;
	/* GIC SPI numbers from vendor DTS (data only, never requested). */
	unsigned int irqs[2];
	/* Wi-Fi EMI carveout description; zero for BT. Never allocated. */
	u32 emi_size;
	u32 emi_alignment;
	u32 emi_max_addr;
};

extern const struct mtk_wifibt_child_data mtk_wifi_mt6899_data;
extern const struct mtk_wifibt_child_data mtk_bt_mt6899_data;

bool mtk_wifibt_mt6899_layout_valid(const struct mtk_wifibt_child_data *data);

#endif /* __MTK_WIFIBT_MT6899_H */
