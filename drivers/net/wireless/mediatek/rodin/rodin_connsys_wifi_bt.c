// SPDX-License-Identifier: GPL-2.0
/*
 * Esqueleto connsys Wi-Fi/BT do rodin (POCO X7 Pro, MT6899) - kernel 7.3.
 *
 * NAO-FLASHABLE / HW0: objeto compile-only. O probe e fail-closed
 * (-ENODEV) de proposito: nao toca MMIO, nao pede firmware, nao liga
 * clock/regulator/reset, nao registra cfg80211 nem HCI. Ligar qualquer
 * uma dessas coisas exige oraculo de hardware (DT/regmap do 6.6 validado)
 * e OK nomeado do Deivison; nada aqui autoriza flash nem flip de celula.
 */
#include <linux/errno.h>
#include <linux/mod_devicetable.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

enum rodin_conn_function {
	RODIN_CONN_WIFI	= 1U << 0,
	RODIN_CONN_BT	= 1U << 1,
};

struct rodin_conn_data {
	unsigned int functions;
};

static const struct rodin_conn_data rodin_conn_data = {
	.functions = RODIN_CONN_WIFI | RODIN_CONN_BT,
};

static int rodin_connsys_probe(struct platform_device *pdev)
{
	if (!pdev)
		return -EINVAL;

	dev_info(&pdev->dev,
		 "rodin-connsys-wifi-bt: NAO-FLASHABLE HW0 skeleton, probe fail-closed\n");
	return -ENODEV;
}

static void rodin_connsys_remove(struct platform_device *pdev)
{
	(void)pdev;
}

static const struct of_device_id rodin_connsys_of_match[] = {
	{ .compatible = "mediatek,mt6899-connsys", .data = &rodin_conn_data },
	{ .compatible = "xiaomi,rodin-connsys-wifi-bt", .data = &rodin_conn_data },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, rodin_connsys_of_match);

static struct platform_driver rodin_connsys_driver = {
	.probe = rodin_connsys_probe,
	.remove = rodin_connsys_remove,
	.driver = {
		.name = "rodin-connsys-wifi-bt",
		.of_match_table = rodin_connsys_of_match,
	},
};
module_platform_driver(rodin_connsys_driver);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Deivinho (Muse)");
MODULE_DESCRIPTION("rodin MT6899 connsys Wi-Fi/BT skeleton - NAO-FLASHABLE HW0");
