// SPDX-License-Identifier: GPL-2.0
/*
 * Esqueleto camera (camsys/ISP) do rodin (POCO X7 Pro, MT6899) - 7.3.
 *
 * NAO-FLASHABLE / HW0: objeto compile-only. O probe e fail-closed
 * (-ENODEV) de proposito: nao toca MMIO, nao liga CSI-2/PHY, clock,
 * regulator nem reset, nao registra V4L2/media nem sensor I2C. Sensor,
 * lanes e enderecos so entram com oraculo de hardware e OK nomeado do
 * Deivison; nada aqui autoriza flash nem flip de celula.
 */
#include <linux/errno.h>
#include <linux/mod_devicetable.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

struct rodin_camera_data {
	/* 0 = desconhecido em HW0; nao inventar sensor/lanes. */
	unsigned int flags;
};

static const struct rodin_camera_data rodin_camera_data = {
	.flags = 0,
};

static int rodin_camera_probe(struct platform_device *pdev)
{
	if (!pdev)
		return -EINVAL;

	dev_info(&pdev->dev,
		 "rodin-camera: NAO-FLASHABLE HW0 skeleton, probe fail-closed\n");
	return -ENODEV;
}

static void rodin_camera_remove(struct platform_device *pdev)
{
	(void)pdev;
}

static const struct of_device_id rodin_camera_of_match[] = {
	{ .compatible = "mediatek,mt6899-camsys", .data = &rodin_camera_data },
	{ .compatible = "xiaomi,rodin-camera", .data = &rodin_camera_data },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, rodin_camera_of_match);

static struct platform_driver rodin_camera_driver = {
	.probe = rodin_camera_probe,
	.remove = rodin_camera_remove,
	.driver = {
		.name = "rodin-camera",
		.of_match_table = rodin_camera_of_match,
	},
};
module_platform_driver(rodin_camera_driver);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Deivinho (Muse)");
MODULE_DESCRIPTION("rodin MT6899 camera skeleton - NAO-FLASHABLE HW0");
