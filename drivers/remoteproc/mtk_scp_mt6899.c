// SPDX-License-Identifier: GPL-2.0
/*
 * MT6899 SCP driver data -- Linux 7.3 bring-up (rodin).
 * NAO-FLASHABLE, fail-closed.
 *
 * This is the mt6899 counterpart of the mtk_scp_of_data table
 * in upstream drivers/remoteproc/mtk_scp.c, restricted to what
 * the vendor DTS actually proves (see mtk_scp_mt6899.h).  The
 * DTS node (mt6899-scp-sensorhub.dtsi) is status="disabled",
 * so probe does not run in the normal path.  If someone flips
 * it to "okay" before the tinysys firmware contract (load
 * address, IPI ids, mailbox layout, watchdog, clocks,
 * power-domains, reserved-memory) is ported and measured,
 * probe validates the node shape and then refuses with
 * -ENODEV: zero ioremap, zero register writes, no firmware
 * request, no IPI, no SCP reset, no sensorhub enable.
 * Consumers defer instead of half-probing a coprocessor.
 *
 * Next real step: port vendor tinysys headers to fill
 * host_to_scp_reg / ipi_buf_offset / callbacks, extend the
 * upstream binding beyond 3 regs / 1 IRQ, then merge this
 * data into mtk_scp.c as mt6899_of_data.
 */

#include <linux/array_size.h>
#include <linux/err.h>
#include <linux/ioport.h>
#include <linux/mod_devicetable.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/property.h>

#include "mtk_scp_mt6899.h"

const struct mt6899_scp_data mt6899_scp_data = {
	.num_irqs = MT6899_SCP_NUM_IRQS,
	.num_mbox = MT6899_SCP_NUM_MBOX,
	.core_nums = MT6899_SCP_CORE_NUMS,
	.twohart = MT6899_SCP_TWOHART,
	.fw_sram_size = MT6899_SCP_FW_SRAM_SIZE,
	.fw_dram_size = MT6899_SCP_FW_DRAM_SIZE,
	/* Not proven on mainline: never guess GIPC/IPI layout. */
	.host_to_scp_reg = 0,
	.ipi_buf_offset = 0,
};
EXPORT_SYMBOL_GPL(mt6899_scp_data);

static int mt6899_scp_validate(struct device *dev,
			       const struct mt6899_scp_data *data)
{
	u32 core_nums, twohart, mbox_count;
	int num_irqs;

	if (!data || data->num_irqs != MT6899_SCP_NUM_IRQS ||
	    data->num_mbox != MT6899_SCP_NUM_MBOX ||
	    data->core_nums != MT6899_SCP_CORE_NUMS ||
	    data->twohart != MT6899_SCP_TWOHART ||
	    data->fw_sram_size != MT6899_SCP_FW_SRAM_SIZE ||
	    data->fw_sram_size > MT6899_SCP_SRAM_SIZE ||
	    data->fw_dram_size != MT6899_SCP_FW_DRAM_SIZE)
		return -EINVAL;

	{
		struct platform_device *pdev = to_platform_device(dev);
		struct mt6899_scp_shape shape = { };
		static const char * const unaudited[] = {
			"firmware-name", "memory-region", "mboxes",
			"clocks", "power-domains", "resets",
		};
		unsigned int i;
		/* 7.3 has no resource-count helper: count MEM windows
		 * through the declared platform_get_resource() API.
		 */
		while (platform_get_resource(pdev, IORESOURCE_MEM,
					     shape.num_regs))
			shape.num_regs++;
		for (i = 0; i < 3U && i < shape.num_regs; i++) {
			struct resource *r = platform_get_resource(pdev,
							IORESOURCE_MEM, i);
			if (!r)
				return -EINVAL;
			shape.base[i] = r->start;
			shape.size[i] = resource_size(r);
		}
		shape.num_irqs = platform_irq_count(pdev);
		for (i = 0; i < ARRAY_SIZE(unaudited); i++)
			if (device_property_present(dev, unaudited[i]))
				shape.unaudited_props++;
		if (mt6899_scp_shape_gate(&shape))
			return -EINVAL;
	}
	num_irqs = platform_irq_count(to_platform_device(dev));
	if (num_irqs != (int)data->num_irqs)
		return -EINVAL;

	if (device_property_read_u32(dev, "mediatek,core-nums",
				     &core_nums) ||
	    core_nums != data->core_nums)
		return -EINVAL;
	if (device_property_read_u32(dev, "mediatek,twohart", &twohart) ||
	    twohart != data->twohart)
		return -EINVAL;
	if (device_property_read_u32(dev, "mediatek,mbox-count",
				     &mbox_count) ||
	    mbox_count != data->num_mbox)
		return -EINVAL;

	/*
	 * Shape proven against the DTS; only now refuse to bind:
	 * the tinysys firmware contract is not ported, so no
	 * ioremap, firmware request, IPI or SCP reset may happen.
	 */
	if (!data->host_to_scp_reg || !data->ipi_buf_offset)
		return -ENODEV;

	return 0;
}

static int mt6899_scp_probe(struct platform_device *pdev)
{
	const struct mt6899_scp_data *data;
	int ret;

	data = device_get_match_data(&pdev->dev);
	ret = mt6899_scp_validate(&pdev->dev, data);
	if (ret)
		return dev_err_probe(&pdev->dev, ret,
				     "mt6899 SCP firmware contract not ported; refusing to probe\n");

	/* Unreachable until host_to_scp_reg/ipi_buf_offset land. */
	return -ENODEV;
}

static const struct of_device_id mt6899_scp_of_match[] = {
	{ .compatible = "mediatek,mt6899-scp", .data = &mt6899_scp_data },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6899_scp_of_match);

static struct platform_driver mt6899_scp_driver = {
	.probe = mt6899_scp_probe,
	.driver = {
		.name = "mtk-scp-mt6899",
		.of_match_table = mt6899_scp_of_match,
	},
};
module_platform_driver(mt6899_scp_driver);

MODULE_DESCRIPTION("MediaTek MT6899 SCP driver data (fail-closed)");
MODULE_LICENSE("GPL");
