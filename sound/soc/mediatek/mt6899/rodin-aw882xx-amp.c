// SPDX-License-Identifier: GPL-2.0-only
/*
 * Rodin AW882xx smart-PA skeleton, disabled by construction.
 *
 * Vendor rodin carries an AW882XX-class amp on the DL0 speaker
 * path; that path (DL0/FS19xx) is hard-blocked until Deivison
 * re-authorises it by name.  The I2C bus/address on rodin are
 * unconfirmed and are not invented here.  Probe only inspects DT
 * property existence and defers to rodin_audio_part_decision(),
 * which never returns success here: no I2C transfer, no regmap,
 * no reset/enable GPIO, no regulator, no ASoC registration and
 * zero playback.  Compatible is a placeholder pending a binding.
 */
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/property.h>

#include "rodin-mt6368-aw882xx.h"

static int rodin_aw882xx_amp_probe(struct i2c_client *client)
{
	struct device *dev = &client->dev;
	struct device_node *provider;
	struct rodin_audio_part_facts facts = {
		.part = RODIN_AUDIO_PART_AW882XX_AMP,
	};
	int ret;

	facts.node_enabled = dev->of_node &&
			     of_device_is_available(dev->of_node);
	provider = dev->of_node ?
		of_parse_phandle(dev->of_node, "mediatek,codec-provider", 0) :
		NULL;
	facts.has_provider = !!provider;
	of_node_put(provider);
	facts.has_reg = device_property_present(dev, "reg");
	facts.has_supply = device_property_present(dev, "vbat-supply");
	facts.has_dai_link = device_property_present(dev, "dai-link") ||
		rodin_audio_has_link_child(dev->of_node);
	facts.has_audio_routing =
		device_property_present(dev, "audio-routing");

	ret = rodin_audio_gate(RODIN_AUDIO_OP_PROBE, &facts);
	dev_warn(dev,
		 "AW882xx amp off en=%d prov=%d reg=%d sup=%d dai=%d pb=%d amp=%d: %d\n",
		 facts.node_enabled, facts.has_provider,
		 facts.has_reg, facts.has_supply, facts.has_dai_link,
		 rodin_audio_gate(RODIN_AUDIO_OP_PLAYBACK, &facts),
		 rodin_audio_gate(RODIN_AUDIO_OP_AMP_ENABLE, &facts), ret);
	return ret;
}

static const struct of_device_id rodin_aw882xx_amp_of_match[] = {
	{ .compatible = "awinic,aw882xx-rodin" },
	{ }
};
MODULE_DEVICE_TABLE(of, rodin_aw882xx_amp_of_match);

static struct i2c_driver rodin_aw882xx_amp_driver = {
	.probe = rodin_aw882xx_amp_probe,
	.driver = {
		.name = "rodin-aw882xx-amp",
		.of_match_table = rodin_aw882xx_amp_of_match,
	},
};
module_i2c_driver(rodin_aw882xx_amp_driver);

MODULE_DESCRIPTION("Rodin AW882xx amp skeleton (disabled, zero playback)");
MODULE_AUTHOR("Deivinho (Muse) <deivinho@muse.ai>");
MODULE_LICENSE("GPL");
