/* SPDX-License-Identifier: GPL-2.0 */
#ifndef __MTK_SCP_MT6899_H
#define __MTK_SCP_MT6899_H

/*
 * MT6899 SCP driver data -- Linux 7.3 bring-up (rodin).
 * NAO-FLASHABLE: no firmware load, IPI, reset or sensor enable
 * is authorised by this data.  Values are vendor-measured
 * (stage16 patches 0038/0039/0097, audited vendor mt6899.dts):
 * scp@1c400000, 7 IRQs GIC_SPI 835-841 (ipc0/1 + mbox0-4),
 * core-nums=<1>, twohart=<1>, mbox-count=<5>,
 * sram 0x240000 / dram 0x200000.
 *
 * Upstream drivers/remoteproc/mtk_scp.c (7.3) has of_data for
 * mt8183/8186/8188/8192/8195 only; there is no mt6899 entry and
 * its binding allows at most 3 regs / 1 IRQ, while the vendor
 * node has 25 reg ranges / 7 IRQs.  The fields upstream needs
 * but vendor has not proven on mainline -- host_to_scp_reg,
 * host_to_scp_int_bit, ipi_buf_offset, ipi_share_buffer_size,
 * clk/reset/before_load/da_to_va callbacks -- are deliberately
 * absent here instead of copied from mt8192/mt8195: a wrong
 * GIPC offset or IPI buffer would corrupt the coprocessor
 * contract silently.  They enter only with the tinysys port
 * measured against vendor headers.
 */

#define MT6899_SCP_SRAM_BASE		0x1c400000U
#define MT6899_SCP_SRAM_SIZE		0x340000U
#define MT6899_SCP_CFG_BASE		0x1cb24000U
#define MT6899_SCP_CLK_BASE		0x1cb21000U
#define MT6899_SCP_REG_SIZE		0x1000U

#define MT6899_SCP_IRQ_FIRST		835U
#define MT6899_SCP_IRQ_LAST		841U
#define MT6899_SCP_NUM_IRQS		7U
#define MT6899_SCP_NUM_MBOX		5U
#define MT6899_SCP_CORE_NUMS		1U
#define MT6899_SCP_TWOHART		1U

/* Vendor firmware carveouts (not described in DTS yet). */
#define MT6899_SCP_FW_SRAM_SIZE		0x240000U
#define MT6899_SCP_FW_DRAM_SIZE		0x200000U

struct mt6899_scp_data {
	unsigned int num_irqs;
	unsigned int num_mbox;
	unsigned int core_nums;
	unsigned int twohart;
	unsigned int fw_sram_size;
	unsigned int fw_dram_size;
	/* 0 = not proven on mainline, must stay unset. */
	unsigned int host_to_scp_reg;
	unsigned int ipi_buf_offset;
};

extern const struct mt6899_scp_data mt6899_scp_data;

/* Pure shape gate (host-testable): exact audited reg windows only.
 * A flipped node pointing elsewhere, extra/missing windows, or any
 * unaudited wiring (firmware-name/memory-region/mboxes/clocks/
 * power-domains/resets) is -EINVAL; shape alone never authorises
 * firmware load -- probe still refuses -ENODEV (contract unported).
 */
#define MT6899_SCP_EINVAL 22
struct mt6899_scp_shape {
	unsigned int num_regs;
	unsigned long long base[3];
	unsigned long long size[3];
	unsigned int num_irqs;
	unsigned int unaudited_props;
};

static inline int mt6899_scp_shape_gate(const struct mt6899_scp_shape *s)
{
	if (!s || s->unaudited_props || s->num_regs != 3U ||
	    s->num_irqs != MT6899_SCP_NUM_IRQS)
		return -MT6899_SCP_EINVAL;
	if (s->base[0] != MT6899_SCP_SRAM_BASE ||
	    s->size[0] != MT6899_SCP_SRAM_SIZE ||
	    s->base[1] != MT6899_SCP_CFG_BASE ||
	    s->size[1] != MT6899_SCP_REG_SIZE ||
	    s->base[2] != MT6899_SCP_CLK_BASE ||
	    s->size[2] != MT6899_SCP_REG_SIZE)
		return -MT6899_SCP_EINVAL;
	return 0;
}

#endif /* __MTK_SCP_MT6899_H */
