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

#define RODIN_CAMERA_COMPAT "mediatek,mt6899-rodin-camera"

/*
 * Shape of the future device state.  Never allocated while probe is
 * fail-closed; kept so reviewers can see where V4L2/media state will
 * live once hardware description exists.
 */
struct rodin_camera {
	struct v4l2_device v4l2_dev;
	struct media_device mdev;
};

/*
 * Sensor graph shape only, nothing acquired: a remote endpoint
 * must exist AND its sensor node must be enabled.  An endpoint
 * pointing at a disabled sensor, or a port with no remote at
 * all, is a broken graph, not a pipeline.
 */
static void rodin_camera_sensor_state(struct device_node *node,
				      bool *present, bool *enabled)
{
	struct device_node *endpoint;

	*present = false;
	*enabled = false;
	for_each_endpoint_of_node(node, endpoint) {
		struct device_node *remote;

		remote = of_graph_get_remote_endpoint(endpoint);
		if (!remote)
			continue;
		*present = true;
		{
			struct device_node *sensor;
			struct of_endpoint ep;

			/*
			 * of_graph_get_remote_node() takes the local
			 * node plus port/endpoint ids (3 args), not
			 * the endpoint node.  Parse this endpoint's
			 * ids first; unparseable = unknown sensor,
			 * stays disabled (fail-closed).
			 */
			sensor = of_graph_parse_endpoint(endpoint, &ep) ?
				NULL :
				of_graph_get_remote_node(node, ep.port,
							 ep.id);
			if (sensor) {
				if (of_device_is_available(sensor))
					*enabled = true;
				of_node_put(sensor);
			}
		}
		of_node_put(remote);
		if (*enabled) {
			of_node_put(endpoint);
			return;
		}
	}
}

/*
 * Provider described means the first phandle resolves to an
 * enabled provider node: an empty "phys;" / "clocks;" property,
 * a null phandle ("clocks = <0>;") or a dangling phandle arms
 * nothing and proves nothing, and a disabled provider cannot
 * serve.  Length alone must not clear the missing mask.  The
 * reference is put on every path; nothing is acquired.
 */
static bool rodin_camera_prop_described(struct device_node *node,
					const char *name)
{
	struct property *prop = of_find_property(node, name, NULL);
	struct device_node *provider;
	bool described;

	if (!prop || prop->length <= 0 ||
	    prop->length % (int)sizeof(u32))
		return false;
	provider = of_parse_phandle(node, name, 0);
	if (!provider)
		return false;
	described = of_device_is_available(provider);
	of_node_put(provider);
	return described;
}

static bool rodin_camera_name_is_supply(const char *name)
{
	size_t len = strlen(name);
	size_t suffix_len = sizeof("-supply") - 1;

	/* A bare "-supply" has no rail name: not a supply. */
	return len > suffix_len &&
	       !strcmp(name + len - suffix_len, "-supply");
}

static bool rodin_camera_has_supply(struct device_node *node)
{
	struct property *prop;

	for_each_property_of_node(node, prop) {
		if (rodin_camera_name_is_supply(prop->name) &&
		    rodin_camera_prop_described(node, prop->name))
			return true;
	}
	return false;
}

/*
 * Arming properties the binding does not describe yet.  Their
 * presence is drift to refuse as -EINVAL (extend the binding
 * with documented facts first), never a path to MMIO.
 */
static const char * const rodin_camera_arming_props[] = {
	"reg",
	"interrupts",
	"interrupt-parent",
	"resets",
	"reset-names",
	"iommus",
	"power-domains",
	"dmas",
	"dma-names",
	"pinctrl-0",
	"pinctrl-names",
	"assigned-clocks",
	"assigned-clock-rates",
	"assigned-clock-parents",
	"operating-points-v2",
	"mboxes",
	"interconnects",
	"memory-region",
	"firmware-name",
	"wakeup-source",
};

/*
 * Guard fail-closed, before any V4L2/media registration or MMIO:
 * without an enabled sensor remote-endpoint, a CSI-2 PHY
 * ("phys"), clocks and supplies described, probe refuses naming
 * every missing provider instead of registering a ghost media
 * graph.  Even with all of them present the ISP itself is
 * undescribed, so the policy gate still refuses with -ENODEV.
 */
static int rodin_camera_probe(struct platform_device *pdev)
{
	struct device_node *node = pdev->dev.of_node;
	struct rodin_camera_gate_data data = { };
	unsigned int missing;
	unsigned int i;

	/* Manual/modalias bind without the one compatible: refuse. */
	if (!node ||
	    !of_device_is_compatible(node, RODIN_CAMERA_COMPAT))
		return -ENODEV;

	for (i = 0; i < ARRAY_SIZE(rodin_camera_arming_props); i++) {
		if (of_property_present(node,
					rodin_camera_arming_props[i])) {
			dev_err(&pdev->dev,
				"refusing probe: %s described but ISP not in binding (fail-closed)\n",
				rodin_camera_arming_props[i]);
			return -EINVAL;
		}
	}

	data.node_enabled = of_device_is_available(node);
	rodin_camera_sensor_state(node, &data.sensor_remote_present,
				  &data.sensor_remote_enabled);
	data.phy_described = rodin_camera_prop_described(node, "phys");
	data.clocks_described =
		rodin_camera_prop_described(node, "clocks");
	data.supplies_described = rodin_camera_has_supply(node);
	/* isp_described stays false: no reg/IRQ/reset/IOMMU above. */
	missing = rodin_camera_missing_mask(&data);
	if (missing & ~RODIN_CAMERA_MISSING_ISP) {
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
	return rodin_camera_gate(&data);
}

static void rodin_camera_remove(struct platform_device *pdev)
{
	/* Unreachable while probe always fails; nothing was acquired. */
}

static const struct of_device_id rodin_camera_of_match[] = {
	{ .compatible = RODIN_CAMERA_COMPAT },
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
