// SPDX-License-Identifier: GPL-2.0
/*
 * MT6899 (rodin) NFC skeleton -- Linux 7.3, NAO-FLASHABLE, HW=0.
 *
 * Fail-closed by construction: probe() refuses every bind with
 * -ENODEV.  It performs no I2C transaction, requests no GPIO, IRQ,
 * clock or regulator, loads no firmware and registers no NFC/NCI
 * device, so there is no polling, card emulation or secure-element
 * path here at all -- not even a disabled one.
 *
 * Why refuse: the NFCC on i2c3 at 0x28 (vendor compatible
 * "qcom,nq-nci", see mt6899-nfc.dtsi) is not identified.  The 6.6
 * vendor boot enumerated it as 3-0028 with a char-device driver
 * (/dev/nq-nci); that does not identify the chip model, and the
 * 7.3 tree has no VEN/IRQ/clock/supply wiring described for it.
 * Guessing a chip (PN7150/SN100/SN220/ST21/...) or a power sequence
 * would be inventing hardware behaviour.  The eSE on
 * spi3 is a secure element and is never a bring-up target; this
 * driver deliberately does not bind it.
 *
 * The DTS node stays status = "disabled" and
 * CONFIG_NFC_MT6899_RODIN stays off (latent skeleton, see
 * scripts/ci/mini-build.sh).  Removing the -ENODEV refusal needs,
 * together: chip identification, described VEN/IRQ/clock/supply
 * providers, a measured power-off path, a real NCI transport and
 * Deivison's explicit OK for any hardware step.
 */

#include <linux/err.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_device.h>

/* Sole compatible literal in drivers/: the eSE fence
 * (check-rodin-nfc-ese.py) allows it only in this file.
 * The gate header and the of_match table both consume
 * this macro, so they cannot diverge.
 */
#define RODIN_NFC_COMPAT "qcom,nq-nci"
#include "nfc-mt6899-rodin-gate.h"

/*
 * Property names whose mere presence means board wiring was
 * described.  Presence is inspected only; nothing is acquired.
 * The disabled vendor node carries none of these today, so a
 * future wiring edit trips this guard as -EINVAL drift instead
 * of looking like the honest unidentified-chip refusal.
 */
static const char * const mt6899_nfc_wiring_props[] = {
	"interrupts",
	"interrupt-parent",
	"clocks",
	"resets",
	"pinctrl-0",
	"power-domains",
	"ven-gpios",
	"irq-gpios",
	"enable-gpios",
	"vdd-supply",
	"wakeup-source",
};

static const struct of_device_id mt6899_nfc_of_match[] = {
	{ .compatible = RODIN_NFC_COMPAT },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6899_nfc_of_match);

static int mt6899_nfc_probe(struct i2c_client *client)
{
	const struct of_device_id *match =
		of_match_device(mt6899_nfc_of_match, &client->dev);
	struct rodin_nfc_gate_data data = {
		.compatible = match ? match->compatible : NULL,
		.i2c_addr = client->addr,
	};
	unsigned int i;

	/*
	 * Refusal before touching the bus: with the chip
	 * unidentified there is no safe first transaction (not
	 * even a chip-id read -- the register map is unknown).
	 * Only DT property presence and the client address are
	 * inspected, feeding the identity gate, which has no
	 * success path.
	 */
	for (i = 0; i < ARRAY_SIZE(mt6899_nfc_wiring_props); i++) {
		if (of_property_present(client->dev.of_node,
					mt6899_nfc_wiring_props[i]))
			data.wiring_described = true;
	}

	dev_err(&client->dev,
		"MT6899 NFC skeleton: chip unidentified "
		"addr=0x%02x wiring=%d, refusing bind\n",
		data.i2c_addr, data.wiring_described);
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
