// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 AFE skeleton (rodin) -- fail-closed.
 *
 * NAO-FLASHABLE, HW=0, every audio node disabled in DTS, zero
 * dai-link.  HARD RULE: no DL0 playback, no FS19xx amp until
 * Deivison re-authorises that path by name.  This driver exists
 * so "mediatek,mt6899-sound" is claimed by an explicit refusal
 * instead of silently falling through to a vendor module.
 *
 * Deliberately absent, and not to be added without the gates
 * in mt6899-afe.h: mapping the reg window, any register read
 * or write, clock/reset/power-domain/DMA/pinctrl acquisition,
 * IRQ requests, ASoC component/PCM/link registration and every
 * form of routing or mixer control.  Probe only inspects which
 * provider properties the device tree carries (existence, never
 * acquisition) so the refusal log names what is missing, then
 * returns -ENODEV.  The nested afe_clk syscon child is likewise
 * never populated or touched.
 */

#include <linux/errno.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include "mt6899-afe.h"

static int mt6899_afe_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	const struct mt6899_afe_data *data;
	struct mt6899_afe_dt_presence dt = {
		.has_clocks =
			of_property_present(dev->of_node, "clocks"),
		.has_power_domains =
			of_property_present(dev->of_node, "power-domains"),
		.has_dmas =
			of_property_present(dev->of_node, "dmas"),
		.has_pinctrl =
			of_property_present(dev->of_node, "pinctrl-0"),
	};

	data = of_device_get_match_data(dev);

	dev_err(dev,
		"MT6899 AFE not HW-validated on rodin "
		"(clocks=%d power-domains=%d dmas=%d pinctrl=%d); "
		"refusing to probe (fail-closed, no audio)\n",
		dt.has_clocks, dt.has_power_domains,
		dt.has_dmas, dt.has_pinctrl);

	return mt6899_afe_probe_guard(data, &dt);
}

static const struct of_device_id mt6899_afe_of_match[] = {
	{ .compatible = "mediatek,mt6899-sound",
	  .data = &mt6899_afe_data },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6899_afe_of_match);

static struct platform_driver mt6899_afe_driver = {
	.probe = mt6899_afe_probe,
	.driver = {
		.name = "mt6899-afe",
		.of_match_table = mt6899_afe_of_match,
	},
};
module_platform_driver(mt6899_afe_driver);

MODULE_DESCRIPTION("MediaTek MT6899 AFE skeleton (fail-closed)");
MODULE_AUTHOR("Deivinho (Muse) <deivinho@muse.ai>");
MODULE_LICENSE("GPL");
