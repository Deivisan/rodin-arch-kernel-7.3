// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 Wi-Fi/Bluetooth child driver objects -- 7.3 rodin.
 *
 * Fail-closed by construction (HW0, NAO-FLASHABLE): two platform
 * drivers (wifi, bt) validate their DT reg windows against the vendor
 * tables below, then refuse to bind with -EOPNOTSUPP.  The connsys
 * parent, scpsys CONN power, conn_infra clocks/resets, ANTSEL
 * pinctrl, mt6685-consys and WMT/firmware loading are not ported, so
 * binding either child would invite a half-powered combo.  Flip only
 * together with that whole path, measured, plus explicit OK from
 * Deivison for any hardware step.  No register access of any kind.
 */

#include <linux/err.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/types.h>

#include "mtk-wifibt-mt6899.h"

static const struct mtk_wifibt_reg_window mt6899_wifi_regs[] = {
	{ "wifi", 0x18000000, 0x700000 },
};

static const struct mtk_wifibt_reg_window mt6899_bt_regs[] = {
	{ "bgfsys", 0x18800000, 0x1000 },
	{ "conn_infra_rgu", 0x18000000, 0x1000 },
	{ "conn_infra_cfg", 0x18001000, 0x1000 },
	{ "sys_ram", 0x18051000, 0x1000 },
	{ "conn_host_csr_top", 0x18060000, 0x1000 },
	{ "bgfsys_hw_info", 0x18812000, 0x1000 },
	{ "coninfra_cfg_ao", 0x10001000, 0x1000 },
};

const struct mtk_wifibt_child_data mtk_wifi_mt6899_data = {
	.kind = MTK_WIFIBT_WIFI,
	.name = "wifi",
	.compatible = "mediatek,wifi",
	.regs = mt6899_wifi_regs,
	.num_regs = ARRAY_SIZE(mt6899_wifi_regs),
	.irqs = { 437, 430 },
	.emi_size = 0x1400000,
	.emi_alignment = 0x1000000,
	.emi_max_addr = 0xc0000000,
};
EXPORT_SYMBOL_GPL(mtk_wifi_mt6899_data);

const struct mtk_wifibt_child_data mtk_bt_mt6899_data = {
	.kind = MTK_WIFIBT_BT,
	.name = "bt",
	.compatible = "mediatek,bt",
	.regs = mt6899_bt_regs,
	.num_regs = ARRAY_SIZE(mt6899_bt_regs),
	.irqs = { 431, 441 },
};
EXPORT_SYMBOL_GPL(mtk_bt_mt6899_data);

bool mtk_wifibt_mt6899_layout_valid(const struct mtk_wifibt_child_data *data)
{
	unsigned int i, j;

	if (!data || !data->regs || !data->num_regs)
		return false;
	if (!data->irqs[0] || !data->irqs[1] ||
	    data->irqs[0] == data->irqs[1])
		return false;

	for (i = 0; i < data->num_regs; i++) {
		phys_addr_t base = data->regs[i].base;
		resource_size_t size = data->regs[i].size;

		if (!size || (base & 0xfff) || (size & 0xfff))
			return false;
		for (j = i + 1; j < data->num_regs; j++) {
			phys_addr_t obase = data->regs[j].base;
			resource_size_t osize = data->regs[j].size;

			if (base < obase + osize && obase < base + size)
				return false;
		}
	}

	if (data->kind == MTK_WIFIBT_WIFI) {
		if (!data->emi_size || !data->emi_alignment)
			return false;
		if (data->emi_alignment & (data->emi_alignment - 1))
			return false;
		/* alignment is address alignment; 20MiB size need not be a multiple */
		if (data->emi_max_addr < data->emi_size)
			return false;
	} else if (data->emi_size || data->emi_alignment ||
		   data->emi_max_addr) {
		return false;
	}
	return true;
}
EXPORT_SYMBOL_GPL(mtk_wifibt_mt6899_layout_valid);

static int mtk_wifibt_validate_dt(struct platform_device *pdev,
				  const struct mtk_wifibt_child_data *data)
{
	unsigned int i;

	if (!pdev->dev.of_node || !mtk_wifibt_mt6899_layout_valid(data))
		return -EINVAL;

	for (i = 0; i < data->num_regs; i++) {
		struct resource *res;

		res = platform_get_resource(pdev, IORESOURCE_MEM, i);
		if (!res || res->start != data->regs[i].base ||
		    resource_size(res) != data->regs[i].size)
			return -EINVAL;
	}
	/* No extra reg windows beyond the vendor description. */
	if (platform_get_resource(pdev, IORESOURCE_MEM, data->num_regs))
		return -EINVAL;
	return 0;
}

static int mtk_wifibt_probe(struct platform_device *pdev)
{
	const struct mtk_wifibt_child_data *data;
	int ret;

	data = of_device_get_match_data(&pdev->dev);
	if (!data)
		return -ENODEV;
	ret = mtk_wifibt_validate_dt(pdev, data);
	if (ret)
		return ret;

	/* DT is consistent, but power/clock/firmware are not ported. */
	dev_err(&pdev->dev,
		"%s: DT validated (%u reg windows), connsys power/clock/firmware not ported, refusing to bind\n",
		data->name, data->num_regs);
	return -EOPNOTSUPP;
}

static const struct of_device_id mtk_wifi_mt6899_of_match[] = {
	{ .compatible = "mediatek,wifi", .data = &mtk_wifi_mt6899_data },
	{ }
};
MODULE_DEVICE_TABLE(of, mtk_wifi_mt6899_of_match);

static const struct of_device_id mtk_bt_mt6899_of_match[] = {
	{ .compatible = "mediatek,bt", .data = &mtk_bt_mt6899_data },
	{ }
};
MODULE_DEVICE_TABLE(of, mtk_bt_mt6899_of_match);

static struct platform_driver mtk_wifi_mt6899_driver = {
	.probe = mtk_wifibt_probe,
	.driver = {
		.name = "mtk-wifi-mt6899",
		.of_match_table = mtk_wifi_mt6899_of_match,
	},
};

static struct platform_driver mtk_bt_mt6899_driver = {
	.probe = mtk_wifibt_probe,
	.driver = {
		.name = "mtk-bt-mt6899",
		.of_match_table = mtk_bt_mt6899_of_match,
	},
};

static int __init mtk_wifibt_mt6899_init(void)
{
	int ret;

	ret = platform_driver_register(&mtk_wifi_mt6899_driver);
	if (ret)
		return ret;
	ret = platform_driver_register(&mtk_bt_mt6899_driver);
	if (ret)
		platform_driver_unregister(&mtk_wifi_mt6899_driver);
	return ret;
}
module_init(mtk_wifibt_mt6899_init);

static void __exit mtk_wifibt_mt6899_exit(void)
{
	platform_driver_unregister(&mtk_bt_mt6899_driver);
	platform_driver_unregister(&mtk_wifi_mt6899_driver);
}
module_exit(mtk_wifibt_mt6899_exit);

MODULE_DESCRIPTION("MediaTek MT6899 Wi-Fi/BT child objects (fail-closed)");
MODULE_LICENSE("GPL");
