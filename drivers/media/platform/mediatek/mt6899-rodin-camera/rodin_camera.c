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
#include <linux/of_graph.h>
#include <linux/platform_device.h>
#include <linux/string.h>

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

static bool rodin_camera_has_sensor(struct device_node *node)
{
	struct device_node *endpoint, *remote;

	for_each_endpoint_of_node(node, endpoint) {
		remote = of_graph_get_remote_endpoint(endpoint);
		if (remote) {
			of_node_put(remote);
			of_node_put(endpoint);
			return true;
		}
	}
	return false;
}

static bool rodin_camera_name_is_supply(const char *name)
{
	size_t len = strlen(name);
	size_t suffix_len = sizeof("-supply") - 1;

	return len >= suffix_len &&
	       !strcmp(name + len - suffix_len, "-supply");
}

static bool rodin_camera_has_supply(struct device_node *node)
{
	struct property *prop;

	for_each_property_of_node(node, prop) {
		if (rodin_camera_name_is_supply(prop->name))
			return true;
	}
	return false;
}

/*
 * Guard fail-closed, before any V4L2/media registration or MMIO:
 * without a sensor remote-endpoint, a CSI-2 PHY ("phys"), clocks
 * and supplies described, probe refuses naming every missing
 * provider instead of registering a ghost media graph.  Even with
 * all of them present the ISP itself is undescribed, so the policy
 * below still refuses with -ENODEV.
 */
static int rodin_camera_probe(struct platform_device *pdev)
{
	struct device_node *node = pdev->dev.of_node;
	unsigned int missing = 0;

	if (!node || !rodin_camera_has_sensor(node))
		missing |= RODIN_CAMERA_MISSING_SENSOR;
	if (!node || !of_property_present(node, "phys"))
		missing |= RODIN_CAMERA_MISSING_PHY;
	if (!node || !of_property_present(node, "clocks"))
		missing |= RODIN_CAMERA_MISSING_CLOCKS;
	if (!node || !rodin_camera_has_supply(node))
		missing |= RODIN_CAMERA_MISSING_SUPPLIES;
	if (missing) {
		dev_err(&pdev->dev,
			"refusing probe, missing provider(s):%s%s%s%s\n",
			missing & RODIN_CAMERA_MISSING_SENSOR ?
				" sensor remote-endpoint" : "",
			missing & RODIN_CAMERA_MISSING_PHY ?
				" CSI-2 PHY (phys)" : "",
			missing & RODIN_CAMERA_MISSING_CLOCKS ?
				" clocks" : "",
			missing & RODIN_CAMERA_MISSING_SUPPLIES ?
				" supplies (*-supply)" : "");
		return -ENODEV;
	}
	dev_warn(&pdev->dev,
		 "disabled fail-closed: ISP not described, refusing probe\n");
	return rodin_camera_probe_result(of_device_is_available(node));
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
