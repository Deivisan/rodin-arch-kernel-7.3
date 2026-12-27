// SPDX-License-Identifier: GPL-2.0-only
/*
 * Rodin MT6368 audio codec skeleton, disabled by construction.
 *
 * The MT6368 is the sub-PMIC (SPMI second-pmic@5, already described
 * disabled in mt6899.dtsi with its vaud18 rail); its codec block is
 * not HW-validated on rodin.  Probe only inspects which properties
 * the DT node carries (existence, never acquisition) and defers to
 * rodin_audio_part_decision(), which never returns success here.
 * Nothing is registered with ASoC, no regmap/SPMI access happens,
 * no clock or regulator is acquired and no PCM path exists.
 * Compatible is a placeholder pending a reviewed binding.
 */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/property.h>

#include "rodin-mt6368-aw882xx.h"

static int rodin_mt6368_codec_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct device_node *provider;
	struct rodin_audio_part_facts facts = {
		.part = RODIN_AUDIO_PART_MT6368_CODEC,
	};
	int ret;

	facts.node_enabled = dev->of_node &&
			     of_device_is_available(dev->of_node);
	provider = dev->of_node ?
		of_parse_phandle(dev->of_node, "mediatek,afe-provider", 0) :
		NULL;
	facts.has_provider = provider != NULL;
	of_node_put(provider);
	facts.has_reg = device_property_present(dev, "reg");
	facts.has_supply = device_property_present(dev, "vaud18-supply");

	ret = rodin_audio_part_decision(&facts);
	dev_warn(dev,
		 "MT6368 codec disabled (enabled=%d provider=%d reg=%d supply=%d): %d\n",
		 facts.node_enabled, facts.has_provider,
		 facts.has_reg, facts.has_supply, ret);
	return ret;
}

static const struct of_device_id rodin_mt6368_codec_of_match[] = {
	{ .compatible = "mediatek,mt6368-codec-rodin" },
	{ }
};
MODULE_DEVICE_TABLE(of, rodin_mt6368_codec_of_match);

static struct platform_driver rodin_mt6368_codec_driver = {
	.probe = rodin_mt6368_codec_probe,
	.driver = {
		.name = "rodin-mt6368-codec",
		.of_match_table = rodin_mt6368_codec_of_match,
	},
};
module_platform_driver(rodin_mt6368_codec_driver);

MODULE_DESCRIPTION("Rodin MT6368 codec skeleton (disabled)");
MODULE_AUTHOR("Deivinho (Muse) <deivinho@muse.ai>");
MODULE_LICENSE("GPL");
