// SPDX-License-Identifier: GPL-2.0-only
/*
 * Rodin (MT6899 + MT6363) audio skeleton, disabled by construction.
 *
 * Probe only collects facts (node state, provider phandle, reg,
 * clocks) and defers to rodin_audio_probe_decision(), which never
 * returns success in this stage.  Nothing is registered with the
 * audio core, no PCM path exists, and no hardware register is
 * touched.  Compatible strings are placeholders pending a reviewed
 * binding; they are not a claim about the stock firmware layout.
 */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/property.h>

#include "rodin-mt6899-mt6363.h"

static int rodin_audio_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct device_node *provider;
	struct rodin_audio_probe_facts facts = { };
	int ret;

	facts.node_enabled = dev->of_node &&
			     of_device_is_available(dev->of_node);
	provider = dev->of_node ?
		of_parse_phandle(dev->of_node,
				 "mediatek,audio-provider", 0) : NULL;
	facts.has_provider = provider != NULL;
	of_node_put(provider);
	facts.has_reg = device_property_present(dev, "reg");
	facts.has_clocks = device_property_present(dev, "clocks");

	ret = rodin_audio_probe_decision(&facts);
	dev_warn(dev,
		 "audio disabled (enabled=%d provider=%d reg=%d clocks=%d): %d\n",
		 facts.node_enabled, facts.has_provider,
		 facts.has_reg, facts.has_clocks, ret);
	return ret;
}

static const struct of_device_id rodin_audio_of_match[] = {
	{ .compatible = "mediatek,mt6899-mt6363-audio-rodin" },
	{ .compatible = "mediatek,mt6363-codec-rodin" },
	{ }
};
MODULE_DEVICE_TABLE(of, rodin_audio_of_match);

static struct platform_driver rodin_audio_driver = {
	.probe = rodin_audio_probe,
	.driver = {
		.name = "rodin-mt6899-mt6363-audio",
		.of_match_table = rodin_audio_of_match,
	},
};
module_platform_driver(rodin_audio_driver);

MODULE_DESCRIPTION("Rodin MT6899/MT6363 audio skeleton (disabled)");
MODULE_LICENSE("GPL");
