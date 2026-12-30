// SPDX-License-Identifier: GPL-2.0
/*
 * MT6899 (rodin) NFC skeleton -- Linux 7.3, NAO-FLASHABLE, HW=0.
 * Issue #40: transport, eSE boundary and fail-closed behaviour
 * without promising payment.
 *
 * Fail-closed by construction: probe() refuses every bind.  The
 * exact disabled identity is -ENODEV and any drift (node enabled,
 * transport/resource/eSE/HW claim described) is -EINVAL via the
 * gate drift mask.  It performs no I2C/SPI/UART transaction,
 * requests no GPIO, IRQ, clock or regulator, loads no firmware
 * and registers no NFC/NCI device, so there is no polling, card
 * emulation, RF or secure-element path here at all -- not even a
 * disabled one, and no payment claim of any kind.
 *
 * Why refuse: the NFCC on i2c3 at 0x28 (vendor compatible
 * "qcom,nq-nci", see mt6899-nfc.dtsi) is not identified.  The 6.6
 * vendor boot enumerated it as 3-0028 with a char-device driver
 * (/dev/nq-nci); that does not identify the chip model, does not
 * confirm a transport beyond that I2C enumeration, and the 7.3
 * tree has no VEN/IRQ/clock/supply wiring described for it.
 * Guessing a chip or a power sequence would be inventing hardware
 * behaviour.  The eSE on spi3 is a secure element and is never a
 * bring-up target; this driver deliberately does not bind it and
 * exposes nothing of it.
 *
 * The DTS node stays status = "disabled" and
 * CONFIG_NFC_MT6899_RODIN stays off (latent skeleton, see
 * scripts/ci/mini-build.sh).  Removing the refusal needs,
 * together: chip identification from a declared source, described
 * VEN/IRQ/clock/supply providers, a measured power-off path, a
 * real NCI transport and Deivison's explicit OK for any hardware
 * step.  Fingerprint/TEE bring-up is a separate lane and is not
 * coupled to this one.
 */

#include <linux/err.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_device.h>
#include <linux/string.h>
#include <linux/types.h>

/* Sole compatible literal in drivers/: the eSE fence
 * (check-rodin-nfc-ese.py) allows it only in this file.
 * The gate header and the of_match table both consume
 * this macro, so they cannot diverge.
 */
#define RODIN_NFC_COMPAT "qcom,nq-nci"
#include "nfc-mt6899-rodin-gate.h"

/*
 * Property names whose mere presence means board wiring or a
 * claim was described, grouped by resource category so the gate
 * drift mask names what drifted.  Presence is inspected only;
 * nothing is acquired, enabled or transacted.  The disabled
 * vendor node carries none of these today, so a future wiring
 * edit trips this guard as -EINVAL drift instead of looking like
 * the honest unidentified-chip refusal.  SPI/UART-flavoured props
 * on this I2C node are transport drift, likewise refused.
 */
static const char * const mt6899_nfc_irq_props[] = {
	"interrupts",
	"interrupt-parent",
	"interrupt-names",
};

static const char * const mt6899_nfc_gpios_props[] = {
	"ven-gpios",
	"irq-gpios",
	"enable-gpios",
	"firm-gpios",
	"dwld-gpios",
	"clkreq-gpios",
	"reset-gpios",
	"wake-gpios",
	"gpios",
};

static const char * const mt6899_nfc_clock_props[] = {
	"clocks",
	"clock-names",
	"assigned-clocks",
	"assigned-clock-rates",
	"assigned-clock-parents",
};

static const char * const mt6899_nfc_supply_props[] = {
	"vdd-supply",
	"vbat-supply",
	"vio-supply",
	"pvdd-supply",
	"power-domains",
};

static const char * const mt6899_nfc_pinctrl_props[] = {
	"pinctrl-0",
	"pinctrl-names",
};

static const char * const mt6899_nfc_firmware_props[] = {
	"firmware-name",
};

static const char * const mt6899_nfc_ese_props[] = {
	"secure-element",
	"ese-gpios",
	"nxp,nfcc",
};

static const char * const mt6899_nfc_wiring_props[] = {
	"resets",
	"reset-names",
	"wakeup-source",
	"spi-max-frequency",
	"spi-cpha",
	"spi-cpol",
	"current-speed",
	"dmas",
	"dma-names",
};

static bool mt6899_nfc_any_prop(struct device_node *node,
				const char * const *props,
				unsigned int count)
{
	unsigned int i;

	if (!node)
		return false;
	for (i = 0; i < count; i++) {
		if (of_property_present(node, props[i]))
			return true;
	}
	return false;
}

/*
 * Generic sweep over every described property (lane6): the
 * name lists above are finite, so an unlisted wiring prop
 * ("avdd-supply", singular "ven-gpio", "pinctrl-1") must still
 * trip drift via the gate classifier.  A child node is a
 * described sub-device (eSE-shaped or not) and is wiring drift
 * too.  Presence only; nothing is acquired or transacted.
 *
 * Lane2 exact shape: the classifier is an allowlist (only
 * compatible/reg/status are drift-free, mirroring the binding),
 * and the sweep also counts properties so the shape proof
 * below can require exactly those three.  Counting is part of
 * the same read-only sweep.
 */
static unsigned int mt6899_nfc_prop_drift(struct device_node *node,
					  unsigned int *count)
{
	struct property *prop;
	unsigned int mask = 0U;

	*count = 0U;
	if (!node)
		return mask;
	for_each_property_of_node(node, prop) {
		(*count)++;
		mask |= rodin_nfc_prop_drift_mask(prop->name);
	}
	if (of_get_child_count(node))
		mask |= RODIN_NFC_DRIFT_WIRING;
	return mask;
}

/*
 * Read the exact DT shape into the gate proof: one compatible
 * string and it is the vendor one (a second string is a chip
 * claim, never identity), reg exactly one cell of 0x28, status
 * exactly "disabled" (missing/"fail" is not the disabled
 * identity), three properties total, no child.  Values are
 * read only; a failed read leaves the proof false (drift),
 * never assumed exact.
 */
static bool mt6899_nfc_shape_exact(struct device_node *node,
				   unsigned int prop_count)
{
	struct rodin_nfc_dt_shape shape = {
		.prop_count = prop_count,
	};
	const char *compatible = NULL;
	const char *status = NULL;
	int compatible_count;
	int reg_cells;
	u32 reg_value = 0U;

	if (!node)
		return false;
	shape.child_count = of_get_child_count(node);
	compatible_count = of_property_count_strings(node,
						     "compatible");
	shape.compatible_count =
		compatible_count > 0 ? (unsigned int)compatible_count : 0U;
	shape.compatible_exact =
		!of_property_read_string(node, "compatible",
					 &compatible) &&
		compatible && !strcmp(compatible, RODIN_NFC_COMPAT);
	reg_cells = of_property_count_u32_elems(node, "reg");
	shape.reg_cells = reg_cells > 0 ? (unsigned int)reg_cells : 0U;
	if (!of_property_read_u32(node, "reg", &reg_value))
		shape.reg_value = reg_value;
	if (!of_property_read_string(node, "status", &status))
		shape.status = status;
	return rodin_nfc_dt_shape_exact(&shape);
}

static const struct of_device_id mt6899_nfc_of_match[] = {
	{ .compatible = RODIN_NFC_COMPAT },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6899_nfc_of_match);

static int mt6899_nfc_probe(struct i2c_client *client)
{
	struct device_node *node = client->dev.of_node;
	const struct of_device_id *match =
		of_match_device(mt6899_nfc_of_match, &client->dev);
	unsigned int prop_count = 0U;
	unsigned int prop_mask = mt6899_nfc_prop_drift(node,
						       &prop_count);
	struct rodin_nfc_gate_data data = {
		.compatible = match ? match->compatible : NULL,
		.i2c_addr = client->addr,
		/* This driver only ever sees the vendor I2C
		 * enumeration claim; SPI/UART transports are not
		 * confirmed and have no driver here.
		 */
		.transport = RODIN_NFC_TRANSPORT_I2C,
		.status_okay = node && of_device_is_available(node),
		.secure_element_described =
			mt6899_nfc_any_prop(node, mt6899_nfc_ese_props,
					    ARRAY_SIZE(mt6899_nfc_ese_props)) ||
			(prop_mask & RODIN_NFC_DRIFT_ESE),
		.wiring_described =
			mt6899_nfc_any_prop(node, mt6899_nfc_wiring_props,
					    ARRAY_SIZE(mt6899_nfc_wiring_props)) ||
			(prop_mask & RODIN_NFC_DRIFT_WIRING),
		.irq_described =
			mt6899_nfc_any_prop(node, mt6899_nfc_irq_props,
					    ARRAY_SIZE(mt6899_nfc_irq_props)) ||
			(prop_mask & RODIN_NFC_DRIFT_IRQ),
		.gpios_described =
			mt6899_nfc_any_prop(node, mt6899_nfc_gpios_props,
					    ARRAY_SIZE(mt6899_nfc_gpios_props)) ||
			(prop_mask & RODIN_NFC_DRIFT_GPIO),
		.clock_described =
			mt6899_nfc_any_prop(node, mt6899_nfc_clock_props,
					    ARRAY_SIZE(mt6899_nfc_clock_props)) ||
			(prop_mask & RODIN_NFC_DRIFT_CLOCK),
		.supply_described =
			mt6899_nfc_any_prop(node, mt6899_nfc_supply_props,
					    ARRAY_SIZE(mt6899_nfc_supply_props)) ||
			(prop_mask & RODIN_NFC_DRIFT_SUPPLY),
		.pinctrl_described =
			mt6899_nfc_any_prop(node, mt6899_nfc_pinctrl_props,
					    ARRAY_SIZE(mt6899_nfc_pinctrl_props)) ||
			(prop_mask & RODIN_NFC_DRIFT_PINCTRL),
		.firmware_described =
			mt6899_nfc_any_prop(node, mt6899_nfc_firmware_props,
					    ARRAY_SIZE(mt6899_nfc_firmware_props)) ||
			(prop_mask & RODIN_NFC_DRIFT_FIRMWARE),
		.dt_shape_exact = mt6899_nfc_shape_exact(node,
							prop_count),
	};

	/*
	 * Refusal before touching the bus: with the chip
	 * unidentified there is no safe first transaction (not
	 * even a chip-id read -- the register map is unknown).
	 * Only DT property presence, node availability and the
	 * client address are inspected, feeding the identity
	 * gate, which has no success path.
	 */
	dev_err(&client->dev,
		"MT6899 NFC: chip unidentified addr=0x%02x drift=0x%x\n",
		data.i2c_addr, rodin_nfc_drift_mask(&data));
	return rodin_nfc_identity_gate(&data);
}

static struct i2c_driver mt6899_nfc_driver = {
	.driver = {
		.name = "nfc-mt6899-rodin",
		.of_match_table = mt6899_nfc_of_match,
	},
	.probe = mt6899_nfc_probe,
};
module_i2c_driver(mt6899_nfc_driver);

MODULE_DESCRIPTION("MT6899 rodin NFC fail-closed skeleton (probe refuses)");
MODULE_LICENSE("GPL");
