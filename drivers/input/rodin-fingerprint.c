// SPDX-License-Identifier: GPL-2.0
/*
 * rodin (MT6899) fingerprint skeleton -- fail-closed.
 *
 * NAO-FLASHABLE, HW=0, both nodes disabled in DTS.  This driver
 * exists so the two exact vendor compatibles already described
 * in mt6899-fingerprint.dtsi are claimed by an explicit refusal
 * instead of silently falling through to a vendor module.
 *
 * Deliberately absent, and not to be added without a reviewed
 * sensor lane plus Deivison's explicit OK: bus transfers of any
 * kind, interrupt requests, pin or supply or clock acquisition,
 * input or misc device registration, firmware loading, and
 * every secure-world or identity-matching path.  Probe only
 * inspects which properties the device tree carries (existence
 * and the exact vendor values, never acquisition), feeds them
 * to the identity gate in rodin-fingerprint-gate.h, and returns
 * its refusal.  The gate has no success path.
 */

#include <linux/errno.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/string.h>

#include "rodin-fingerprint-gate.h"

static const struct rodin_fingerprint_gate_data rodin_fp_xiaomi_data = {
	.compatible = RODIN_FP_COMPAT_XIAOMI,
	.spi_max_frequency_hz = RODIN_FP_SPI_MAX_FREQUENCY_HZ,
	.netlink_event = RODIN_FP_NETLINK_EVENT,
	.power_type = RODIN_FP_POWER_TYPE,
};

static const struct rodin_fingerprint_gate_data rodin_fp_placeholder_data = {
	.compatible = RODIN_FP_COMPAT_PLACEHOLDER,
};

/*
 * Property names whose mere presence means board wiring was
 * described.  Presence is inspected only; nothing is acquired.
 * The vendor nodes carry none of these today, and the checker
 * (scripts/check_fingerprint_disabled.py) rejects them in DTS
 * as well, so a future wiring edit trips both guards.
 */
static const char * const rodin_fp_wiring_props[] = {
	"interrupts",
	"interrupt-parent",
	"clocks",
	"resets",
	"pinctrl-0",
	"power-domains",
	"vfp-supply",
	"vibr-supply",
	"vdd-supply",
	"reset-gpios",
	"irq-gpios",
	"enable-gpios",
	"dmas",
	"iommus",
	"wakeup-source",
	"interrupt-names",
	"clock-names",
	"pinctrl-names",
	"vufs18-supply",
	"xiaomi,gpio_irq",
	/* Provider wiring the checker already rejects in DTS
	 * (assigned-*, memory-region, firmware) plus mailbox /
	 * interconnect / extended-interrupt phandles: a node
	 * carrying any of these is wired to another block (or a
	 * secure-world peer), not the inert vendor placeholder.
	 */
	"interrupts-extended",
	"memory-region",
	"memory-regions",
	"mboxes",
	"mbox-names",
	"interconnects",
	"interconnect-names",
	"firmware-name",
	"dma-names",
	"reset-names",
	"power-domain-names",
};

/*
 * Suffix shapes of wiring, so the explicit list above cannot be
 * bypassed by a provider property it forgot to name (a second
 * supply, pinctrl-1..5, a vendor *-gpio).  Presence only.
 */
static bool rodin_fp_name_is_wiring(const char *name)
{
	static const char * const suffixes[] = {
		"-supply", "-gpios", "-gpio",
	};
	size_t len = strlen(name);
	unsigned int i;

	if (!strncmp(name, "pinctrl-", sizeof("pinctrl-") - 1) ||
	    !strncmp(name, "assigned-", sizeof("assigned-") - 1))
		return true;
	for (i = 0; i < ARRAY_SIZE(suffixes); i++) {
		size_t slen = strlen(suffixes[i]);

		if (len > slen && !strcmp(name + len - slen, suffixes[i]))
			return true;
	}
	return false;
}

/*
 * Read one vendor u32 exactly.  Absent keeps the match-data
 * default (@present false); present but malformed -- wrong
 * length (extra cells included) or unreadable -- is drift and
 * must refuse as -EINVAL, never be silently normalised to the
 * match values the way a bare of_property_read_u32() failure
 * was.  Same present-but-unreadable rule the FT3683G skeleton
 * already applies to its board properties.
 */
static int rodin_fp_read_u32(struct device *dev, const char *prop,
			     u32 *out, bool *present)
{
	struct property *p = of_find_property(dev->of_node, prop, NULL);

	*present = !!p;
	if (!p || p->length != sizeof(u32) ||
	    of_property_read_u32(dev->of_node, prop, out))
		return p ? -EINVAL : 0;
	return *present ? 0 : -EINVAL; /* present and exact */
}

static int rodin_fingerprint_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	const struct rodin_fingerprint_gate_data *match;
	struct rodin_fingerprint_gate_data data;
	unsigned int i;
	u32 value;
	bool present;

	match = of_device_get_match_data(dev);
	if (!match)
		return -EINVAL;
	data = *match;
	data.ambiguous_compatible =
		of_device_is_compatible(dev->of_node,
					RODIN_FP_COMPAT_XIAOMI) &&
		of_device_is_compatible(dev->of_node,
					RODIN_FP_COMPAT_PLACEHOLDER);

	/*
	 * Read back the exact vendor values when present so drift
	 * is refused as -EINVAL instead of being silently
	 * normalised to the match data.  Absence keeps the match
	 * values for the xiaomi node and zeroes for the
	 * placeholder, which the gate then judges.  Present but
	 * malformed is drift too: rodin_fp_read_u32() refuses it
	 * instead of treating it as absent.
	 */
	if (rodin_fp_read_u32(dev, "spi-max-frequency", &value, &present))
		return -EINVAL;
	if (present)
		data.spi_max_frequency_hz = value;
	if (rodin_fp_read_u32(dev, "netlink-event", &value, &present))
		return -EINVAL;
	if (present)
		data.netlink_event = value;
	if (rodin_fp_read_u32(dev, "power-type", &value, &present))
		return -EINVAL;
	if (present)
		data.power_type = value;
	if (rodin_fp_read_u32(dev, "reg", &value, &present))
		return -EINVAL;
	if (present) {
		data.reg_described = true;
		data.reg = value;
	}

	/*
	 * Presence is part of identity, not a default to invent:
	 * the xiaomi node must describe reg + all three vendor
	 * values (its binding requires them), and the placeholder
	 * must describe none of them -- not even as zero, which
	 * the value-only gate cannot tell from absence.  Re-read
	 * presence directly; values were judged above.
	 */
	{
		bool any = of_property_present(dev->of_node, "reg") ||
			   of_property_present(dev->of_node,
					       "spi-max-frequency") ||
			   of_property_present(dev->of_node,
					       "netlink-event") ||
			   of_property_present(dev->of_node,
					       "power-type");
		bool all = of_property_present(dev->of_node, "reg") &&
			   of_property_present(dev->of_node,
					       "spi-max-frequency") &&
			   of_property_present(dev->of_node,
					       "netlink-event") &&
			   of_property_present(dev->of_node,
					       "power-type");

		if (!strcmp(data.compatible, RODIN_FP_COMPAT_XIAOMI) ?
		    !all : any)
			return -EINVAL;
	}

	for (i = 0; i < ARRAY_SIZE(rodin_fp_wiring_props); i++) {
		if (of_property_present(dev->of_node,
					rodin_fp_wiring_props[i]))
			data.wiring_described = true;
	}
	{
		struct property *prop;

		for_each_property_of_node(dev->of_node, prop) {
			if (rodin_fp_name_is_wiring(prop->name))
				data.wiring_described = true;
		}
	}

	dev_err(dev,
		"rodin fingerprint not HW-validated (compatible=%s wiring=%d); refusing to probe (fail-closed, no sensor)\n",
		data.compatible, data.wiring_described);

	return rodin_fingerprint_identity_gate(&data);
}

static const struct of_device_id rodin_fingerprint_of_match[] = {
	{ .compatible = RODIN_FP_COMPAT_XIAOMI,
	  .data = &rodin_fp_xiaomi_data },
	{ .compatible = RODIN_FP_COMPAT_PLACEHOLDER,
	  .data = &rodin_fp_placeholder_data },
	{ }
};
MODULE_DEVICE_TABLE(of, rodin_fingerprint_of_match);

static struct platform_driver rodin_fingerprint_driver = {
	.probe = rodin_fingerprint_probe,
	.driver = {
		.name = "rodin-fingerprint",
		.of_match_table = rodin_fingerprint_of_match,
	},
};
module_platform_driver(rodin_fingerprint_driver);

MODULE_DESCRIPTION("rodin fingerprint skeleton (fail-closed)");
MODULE_AUTHOR("Deivinho (Muse) <deivinho@muse.ai>");
MODULE_LICENSE("GPL");
