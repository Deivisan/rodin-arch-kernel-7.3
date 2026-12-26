/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 DSI host -- rodin (POCO X7 Pro) Linux 7.3 skeleton.
 *
 * NAO-FLASHABLE: the dsi@1420a000 node stays status="disabled" until
 * series 0119-0122 (disp syscons, mutex/ovl/dsc pipeline, dsi0
 * clocks/phys/supplies, display gate) land with drivers proven on
 * the deivihome build and Deivison authorises hardware work.
 *
 * Register offsets below are vendor facts, not guesses: read from
 * mt6899_dsi_driver_data in the vendor mediatek_v2/mtk_dsi.c
 * (kernel_device_modules-6.6, kleaf-166-v2 tree on the deivihome,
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

#include <linux/types.h>

/* Vendor mt6899_dsi_driver_data register offsets (bytes). */
#define MT6899_DSI_REG_CMDQ0		0xd00
#define MT6899_DSI_REG_CMDQ1		0xd04
#define MT6899_DSI_REG_VM_CMD_CON	0x200
#define MT6899_DSI_REG_VM_CMD_DATA0	0x208
#define MT6899_DSI_REG_VM_CMD_DATA10	0x218
#define MT6899_DSI_REG_VM_CMD_DATA20	0x228
#define MT6899_DSI_REG_VM_CMD_DATA30	0x238

/* Vendor block size from the dsi0 reg property. */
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

extern const struct mtk_dsi_mt6899_data mt6899_dsi_data;

#endif /* _MTK_DSI_MT6899_H_ */
