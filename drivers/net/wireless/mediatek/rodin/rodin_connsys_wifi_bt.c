// SPDX-License-Identifier: GPL-2.0
/*
 * Esqueleto connsys Wi-Fi/BT do rodin (POCO X7 Pro, MT6899) - kernel 7.3.
 *
 * NAO-FLASHABLE / HW0: objeto compile-only (lane9: Kconfig/
 * Makefile neste dir, inject + OBJECTS no mini-build, simbolo
 * off, fora do Image/.ko; os esqueletos vivos sao
 * mtk-connsys-mt6899.c e mtk-wifi-bt-mt6899.c).  O probe e
 * fail-closed (-ENODEV): nao
 * toca MMIO, nao pede firmware, nao liga clock/regulator/reset,
 * nao registra cfg80211 nem HCI.  Ligar qualquer uma dessas
 * coisas exige oraculo de hardware (DT/regmap do 6.6 validado),
 * firmware auditado e OK nomeado do Deivison; nada aqui autoriza
 * flash nem flip de celula.
 *
 * O compatible e so o proprio (xiaomi,rodin-connsys-wifi-bt), que
 * nenhum no do DTS descreve: reivindicar o compatible do consys
 * seria double-claim com mtk-connsys-mt6899, e a grafia antiga
 * com "connsys" nao casava no nenhum.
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
	const struct rodin_conn_data *data;

	data = of_device_get_match_data(&pdev->dev);
	if (!data || !pdev->dev.of_node ||
	    data->functions != (RODIN_CONN_WIFI | RODIN_CONN_BT))
		return -ENODEV;

	dev_err(&pdev->dev,
		"rodin-connsys-wifi-bt: NAO-FLASHABLE HW0 skeleton, no audited firmware/provider, refusing to bind\n");
	return -ENODEV;
}

static const struct of_device_id rodin_connsys_of_match[] = {
	{ .compatible = "xiaomi,rodin-connsys-wifi-bt",
	  .data = &rodin_conn_data },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, rodin_connsys_of_match);

static struct platform_driver rodin_connsys_driver = {
	.probe = rodin_connsys_probe,
	.driver = {
		.name = "rodin-connsys-wifi-bt",
		.of_match_table = rodin_connsys_of_match,
	},
};
module_platform_driver(rodin_connsys_driver);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Deivinho (Muse)");
MODULE_DESCRIPTION("rodin MT6899 connsys Wi-Fi/BT skeleton - NAO-FLASHABLE HW0");
