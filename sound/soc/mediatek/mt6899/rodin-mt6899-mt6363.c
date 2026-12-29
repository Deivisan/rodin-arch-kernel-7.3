// SPDX-License-Identifier: GPL-2.0-only
/*
 * Rodin (MT6899 + MT6363) audio skeleton, disabled by construction.
 *
 * Probe only collects facts (node state, provider phandle, reg,
 * clocks, dai-link/audio-routing presence), enumerates the
 * compatibles this tree already carries (pure counting, no
 * hardware) and defers to the shared gate, which never returns
 * success in this stage: playback is -EPERM and DAPM/power/link
 * are -EOPNOTSUPP/-ENODEV by construction.  Nothing is
 * registered with the audio core, no PCM path exists, and no
 * hardware register is touched.  The binding is disabled-only;
 * the compatibles are not a claim about the stock firmware.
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
	facts.has_provider = !!provider;
	of_node_put(provider);
	facts.has_reg = device_property_present(dev, "reg");
	facts.has_clocks = device_property_present(dev, "clocks");
	facts.has_dai_link = device_property_present(dev, "dai-link") ||
		rodin_audio_has_link_child(dev->of_node);
	facts.has_audio_routing =
		device_property_present(dev, "audio-routing");

	ret = rodin_audio_probe_decision(&facts);
	dev_warn(dev, "audio off en=%d prov=%d reg=%d clk=%d dai=%d rout=%d\n",
		 facts.node_enabled, facts.has_provider, facts.has_reg,
		 facts.has_clocks, facts.has_dai_link,
		 facts.has_audio_routing);
	dev_warn(dev, "audio gate enum=%d pb=%d dapm=%d link=%d rc=%d\n",
		 rodin_audio_enumerate(NULL, facts.has_dai_link ? 1 : 0),
		 rodin_audio_machine_gate(RODIN_AUDIO_OP_PLAYBACK, &facts),
		 rodin_audio_machine_gate(RODIN_AUDIO_OP_DAPM_POWER,
					  &facts),
		 rodin_audio_gate(RODIN_AUDIO_OP_LINK_REGISTER, NULL),
		 ret);
	/* Shared gate logged above: a probe that skips it is a
	 * checker failure, not a silent bypass.  Single exit:
	 * the fail-closed decision, never success.
	 */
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
