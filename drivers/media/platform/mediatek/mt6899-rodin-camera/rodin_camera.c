// SPDX-License-Identifier: GPL-2.0
/*
 * MT6899 (rodin) camera / ISP skeleton -- fail-closed, disabled.
 *
 * This is intentionally NOT a working camera driver.  It exists so the
 * V4L2/media plumbing has a reviewed landing spot without inventing
 * hardware facts: there is no register map, clock, regulator, reset,
 * IRQ, IOMMU domain or sensor endpoint described here, and probe
 * always fails with -ENODEV.  Consequently no /dev/video* node is
 * ever created, no MMIO is mapped and no power sequencing occurs.
 *
 * Do not turn this into a real driver by guessing: the ISP block,
 * its clocks/regulators and the sensor graph must first be documented
 * from vendor/validated sources, the binding extended accordingly,
 * and only then may probe register a v4l2_device / media_device.
 */

#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include <media/media-device.h>
#include <media/v4l2-device.h>

#include "rodin_camera_policy.h"

/*
 * Shape of the future device state.  Never allocated while probe is
 * fail-closed; kept so reviewers can see where V4L2/media state will
 * live once hardware description exists.
 */
struct rodin_camera {
	struct v4l2_device v4l2_dev;
	struct media_device mdev;
};

static int rodin_camera_probe(struct platform_device *pdev)
{
	dev_warn(&pdev->dev,
		 "disabled fail-closed: ISP/clock/regulator/sensor not described, refusing probe\n");
	return rodin_camera_probe_result(of_device_is_available(pdev->dev.of_node));
}

static void rodin_camera_remove(struct platform_device *pdev)
{
	/* Unreachable while probe always fails; nothing was acquired. */
}

static const struct of_device_id rodin_camera_of_match[] = {
	{ .compatible = "mediatek,mt6899-rodin-camera" },
	{ }
};
MODULE_DEVICE_TABLE(of, rodin_camera_of_match);

static struct platform_driver rodin_camera_driver = {
	.probe = rodin_camera_probe,
	.remove = rodin_camera_remove,
	.driver = {
		.name = "mt6899-rodin-camera",
		.of_match_table = rodin_camera_of_match,
	},
};
module_platform_driver(rodin_camera_driver);

MODULE_DESCRIPTION("MT6899 (rodin) camera/ISP skeleton, fail-closed disabled");
MODULE_LICENSE("GPL");
