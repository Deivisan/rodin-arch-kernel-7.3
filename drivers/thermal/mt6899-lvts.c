// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 LVTS thermal sensor skeleton (rodin) --
 * fail-closed.
 *
 * NAO-FLASHABLE, HW=0, node disabled in DTS.  This driver
 * exists so "mediatek,mt6899-lvts" is claimed by an explicit
 * refusal instead of silently falling through to a vendor
 * module or to the upstream lvts_thermal driver, which has no
 * MT6899 match.
 *
 * Deliberately absent, and not to be added without the gates
 * in mt6899-lvts.h: mapping the reg windows, any register read
 * or write, clock/reset/power-domain acquisition, nvmem
 * calibration reads, IRQ requests, thermal zone or sensor
 * registration, and every form of cooling device.  Probe only
 * inspects which provider/calibration properties the device
 * tree carries (existence, never acquisition) so the refusal
 * log names what is missing, then returns -ENODEV.  No
 * temperature is ever reported: an uncalibrated number feeding
 * the described critical trip would be worse than no sensor.
 */

#include <linux/errno.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include "mt6899-lvts.h"

static int mt6899_lvts_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	const struct mt6899_lvts_data *data;
	struct mt6899_lvts_dt_presence dt = {
		.has_nvmem_cells =
			of_property_present(dev->of_node, "nvmem-cells"),
		.has_clocks =
			of_property_present(dev->of_node, "clocks"),
		.has_resets =
			of_property_present(dev->of_node, "resets"),
		.has_power_domains =
			of_property_present(dev->of_node, "power-domains"),
	};

	data = of_device_get_match_data(dev);

	dev_err(dev,
		"MT6899 LVTS not HW-validated on rodin "
		"(nvmem-cells=%d clocks=%d resets=%d power-domains=%d); "
		"refusing to probe (fail-closed, no thermal sensor)\n",
		dt.has_nvmem_cells, dt.has_clocks, dt.has_resets,
		dt.has_power_domains);

	return mt6899_lvts_probe_guard(data, &dt);
}

static const struct of_device_id mt6899_lvts_of_match[] = {
	{ .compatible = "mediatek,mt6899-lvts",
	  .data = &mt6899_lvts_data },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6899_lvts_of_match);

static struct platform_driver mt6899_lvts_driver = {
	.probe = mt6899_lvts_probe,
	.driver = {
		.name = "mt6899-lvts",
		.of_match_table = mt6899_lvts_of_match,
	},
};
module_platform_driver(mt6899_lvts_driver);

MODULE_DESCRIPTION("MediaTek MT6899 LVTS thermal skeleton (fail-closed)");
MODULE_AUTHOR("Deivinho (Muse) <deivinho@muse.ai>");
MODULE_LICENSE("GPL");
