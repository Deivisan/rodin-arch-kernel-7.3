// SPDX-License-Identifier: GPL-2.0
/*
 * Esqueleto GNSS/GPS do rodin (POCO X7 Pro, MT6899) - kernel 7.3.
 *
 * NAO-FLASHABLE / HW0: objeto compile-only (lane9: fragmentos
 * Kconfig.rodin-gnss/Makefile.rodin-gnss, inject + OBJECTS no
 * mini-build, simbolo off, fora do Image/.ko). O probe e
 * fail-closed
 * (-ENODEV) de proposito: nao abre UART/serdev, nao pede firmware,
 * nao liga clock/regulator, nao registra dispositivo GNSS nem le NMEA.
 * Transporte e protocolo so entram com oraculo de hardware e OK nomeado
 * do Deivison; nada aqui autoriza flash nem flip de celula.
 */
#include <linux/errno.h>
#include <linux/mod_devicetable.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

struct rodin_gnss_data {
	/* 0 = transporte/protocolo desconhecidos em HW0. */
	unsigned int flags;
};

static const struct rodin_gnss_data rodin_gnss_data = {
	.flags = 0,
};

static int rodin_gnss_probe(struct platform_device *pdev)
{
	if (!pdev)
		return -EINVAL;

	dev_info(&pdev->dev,
		 "rodin-gnss: NAO-FLASHABLE HW0 skeleton, probe fail-closed\n");
	return -ENODEV;
}

static void rodin_gnss_remove(struct platform_device *pdev)
{
	(void)pdev;
}

static const struct of_device_id rodin_gnss_of_match[] = {
	{ .compatible = "mediatek,mt6899-gnss", .data = &rodin_gnss_data },
	{ .compatible = "xiaomi,rodin-gnss", .data = &rodin_gnss_data },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, rodin_gnss_of_match);

static struct platform_driver rodin_gnss_driver = {
	.probe = rodin_gnss_probe,
	.remove = rodin_gnss_remove,
	.driver = {
		.name = "rodin-gnss",
		.of_match_table = rodin_gnss_of_match,
	},
};
module_platform_driver(rodin_gnss_driver);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Deivinho (Muse)");
MODULE_DESCRIPTION("rodin MT6899 GNSS skeleton - NAO-FLASHABLE HW0");
