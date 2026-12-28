/* SPDX-License-Identifier: GPL-2.0 */
#ifndef __MTK_CONNSYS_MT6899_H
#define __MTK_CONNSYS_MT6899_H

#include <linux/types.h>

/*
 * MediaTek MT6899 connsys (Wi-Fi / Bluetooth / GPS combo) -- Linux 7.3
 * bring-up driver-data skeleton for rodin.
 *
 * NAO-FLASHABLE: offline validation only.  The DTS nodes in
 * arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi are all
 * status = "disabled" and probe() refuses to bind (see .c file).
 * Nothing here authorises flash, reboot, slot switch, UFS write,
 * powering the CONN domain or loading combo firmware.
 *
 * Every address, size and id below is a vendor value already extracted
 * into mt6899-connsys.dtsi from, on the local build machine:
 *   kernel_device_modules-6.6/arch/arm64/boot/dts/mediatek/mt6899.dts
 *     consys@18000000 (25 reg windows, EMI layout), wifi@18000000,
 *     bt@18800000
 *   cust_mt6899_connfem.dtsi (FEM vid/pid table)
 * tests/test_connsys_mt6899.py cross-checks these tables against that
 * DTS fragment so the two cannot silently drift apart.
 *
 * Not ported yet, deliberately absent from the data model:
 *  - scpsys CONN power-domain and conn_infra clocks/resets: no mt6899
 *    scpsys/clk provider in 7.3, so probe must not touch power.
 *  - ANTSEL pinctrl groups and mt6685-consys PMIC child.
 *  - Firmware names / WMT handshake: vendor combo firmware loading is
 *    not described until the power/clock path exists and is measured.
 *  - Hardware chip-id register offset/value: not read from vendor
 *    source in this lane, so it is not invented here.
 */

/* Reg windows of consys@18000000, in vendor DTS order. */
enum mtk_connsys_mt6899_reg_id {
	MT6899_CONNSYS_CONN_INFRA_RGU_ON = 0,
	MT6899_CONNSYS_INFRACFG_AO,
	MT6899_CONNSYS_GPIO,
	MT6899_CONNSYS_IOCFG_RT,
	MT6899_CONNSYS_CONN_INFRA_CFG_ON,
	MT6899_CONNSYS_CONN_WT_SLP_CTL,
	MT6899_CONNSYS_CONN_INFRA_BUS_CR_ON,
	MT6899_CONNSYS_CONN_INFRA_CFG,
	MT6899_CONNSYS_CONN_INFRA_CLKGEN_TOP,
	MT6899_CONNSYS_CONN_VON_BUS_BCRM,
	MT6899_CONNSYS_CONN_DBG_CTL,
	MT6899_CONNSYS_CONN_INFRA_ON_BUS_BCRM,
	MT6899_CONNSYS_CONN_THERM_CTL,
	MT6899_CONNSYS_CONN_AFE_CTL,
	MT6899_CONNSYS_CONN_RF_SPI_MST,
	MT6899_CONNSYS_CONN_INFRA_BUS_CR,
	MT6899_CONNSYS_CONN_INFRA_OFF_DEBUG_CTRL_AO,
	MT6899_CONNSYS_CONN_INFRA_OFF_BUS_BCRM,
	MT6899_CONNSYS_CONN_INFRA_SYSRAM_SW_CR,
	MT6899_CONNSYS_CONN_HOST_CSR_TOP,
	MT6899_CONNSYS_CONN_SEMAPHORE,
	MT6899_CONNSYS_SPM,
	MT6899_CONNSYS_TOP_RGU,
	MT6899_CONNSYS_CCIF_WF2AP_SWIRQ,
	MT6899_CONNSYS_CCIF_BGF2AP_SWIRQ,
	MT6899_CONNSYS_REG_COUNT,
};

struct mtk_connsys_reg_window {
	const char *name;
	phys_addr_t base;
	resource_size_t size;
};

/*
 * EMI carveout layout (vendor consys node properties).  emi_addr is a
 * placeholder (0) the vendor driver/bootloader patches; this skeleton
 * never allocates or maps the region.
 *
 * Invariants checked by mtk_connsys_mt6899_emi_valid():
 *   ro_bt + ro_gps + ro_wifi = ro_total
 *   ro_total + rw + alignment == emi_size (1 MiB guard tail)
 *   alignment is a power of two, emi_max_addr >= emi_size
 */
struct mtk_connsys_emi_layout {
	u32 emi_size;
	u32 ro_bt_size;
	u32 ro_gps_size;
	u32 ro_wifi_size;
	u32 ro_size;
	u32 rw_size;
	u32 alignment;
	u32 max_addr;
	u32 ppb_offset;
};

/* Front-end module id (cust_mt6899_connfem.dtsi), data only. */
struct mtk_connsys_fem_id {
	const char *name;
	u32 vid;
	u32 pid;
};

struct mtk_connsys_soc_data {
	/* Kconfig/vendor combo identity: MTK_COMBO_CHIP_CONSYS_6899. */
	const char *combo_name;
	const struct mtk_connsys_reg_window *regs;
	unsigned int num_regs;
	struct mtk_connsys_emi_layout emi;
	/* wifi@18000000 / bt@18800000 GIC SPI numbers, vendor DTS. */
	unsigned int wifi_irqs[2];
	unsigned int bt_irqs[2];
	const struct mtk_connsys_fem_id *fem_ids;
	unsigned int num_fem_ids;
};

extern const struct mtk_connsys_soc_data mtk_connsys_mt6899_data;

bool mtk_connsys_mt6899_emi_valid(const struct mtk_connsys_emi_layout *emi);

/* Pure validation, no HW access: tables, EMI, IRQs, FEM ids. */
bool mtk_connsys_mt6899_data_valid(const struct mtk_connsys_soc_data *data);

#endif /* __MTK_CONNSYS_MT6899_H */
