// SPDX-License-Identifier: GPL-2.0
/*
 * Goodix GT9916R touchscreen skeleton -- rodin Linux 7.3.
 *
 * NAO-FLASHABLE, fail-closed by design, mirroring the FT3683G
 * second-source skeleton already in this tree:
 *  - the rodin touch node (mt6899-touch-goodix.dtsi) is
 *    status = "disabled" and carries the shared
 *    "xiaomi,touch-spi" compatible, which this driver
 *    deliberately does NOT claim: the same spi1 child is fitted
 *    with a FocalTech FT3683G on other units, so binding the
 *    shared compatible could probe the wrong controller.  This
 *    driver only matches "goodix,gt9916r", to be added to the
 *    node once chip identification is proven on hardware;
 *  - if somebody flips the node to "okay" early with that
 *    compatible, probe validates the vendor-described board
 *    contract (15 MHz SPI ceiling, super-resolution geometry,
 *    IRQ flags, firmware/config names) and then still refuses
 *    with -ENODEV, because the GT9916R register map / chip-ID /
 *    report protocol is not ported from the vendor driver yet.
 *    No SPI transfer is issued, no GPIO is requested or driven,
 *    no regulator is enabled and no IRQ is registered here.
 *
 * Why the refusal matters on this board: on the proven 6.6.166
 * hardware this touch IRQ-storms (GPIO9 INT stuck low,
 * ~135 IRQ/s, SPI header all zero).  The storm guard that a
 * future IRQ handler must use is real, pure logic in
 * goodix-gt9916r.h (consecutive-invalid counting, bounded
 * exponential backoff, permanent latch-off), exercised by the
 * lane userspace harness -- but it is NOT wired to a live IRQ
 * here, and nothing in this file enables the part.
 *
 * What lands next, in order: vendor register/chip-ID port,
 * storm-guarded IRQ handler honouring the guard actions, input
 * device reporting, then -- only with pinctrl/clock/regulator
 * providers, a deivihome build proof, the GPIO9 storm
 * root-caused (PASS: IRQ delta <= 5 in 60 s at rest + real
 * touch) and Deivison's explicit OK -- a node flip to "okay".
 */

#include <linux/module.h>
#include <linux/of.h>
#include <linux/spi/spi.h>

#include "goodix-gt9916r.h"

static int gt9916r_check_u32(struct device *dev, const char *prop,
			     u32 expected)
{
	u32 val;
	int ret;

	ret = of_property_read_u32(dev->of_node, prop, &val);
	if (ret) {
		/* Absent is a contract violation too: the vendor
		 * node describes every property checked here, and
		 * guessing a geometry would be fail-open.
		 */
		dev_err(dev, "missing %s\n", prop);
		return -EINVAL;
	}
	if (val != expected) {
		dev_err(dev, "%s=%u, expected %u\n", prop, val, expected);
		return -EINVAL;
	}
	return 0;
}

static int gt9916r_validate_board(struct device *dev)
{
	const char *name;
	int ret;

	ret = gt9916r_check_u32(dev, "goodix,panel-max-x",
				GT9916R_PANEL_MAX_X);
	if (ret)
		return ret;
	ret = gt9916r_check_u32(dev, "goodix,panel-max-y",
				GT9916R_PANEL_MAX_Y);
	if (ret)
		return ret;
	ret = gt9916r_check_u32(dev, "goodix,super-resolution-factor",
				GT9916R_SUPER_RES_FACTOR);
	if (ret)
		return ret;
	ret = gt9916r_check_u32(dev, "goodix,panel-max-w",
				GT9916R_PANEL_MAX_W);
	if (ret)
		return ret;
	ret = gt9916r_check_u32(dev, "goodix,panel-max-p",
				GT9916R_PANEL_MAX_P);
	if (ret)
		return ret;
	ret = gt9916r_check_u32(dev, "goodix,irq-flags",
				GT9916R_IRQ_FLAGS);
	if (ret)
		return ret;

	/* Names only: no firmware is requested or loaded here. */
	if (of_property_read_string(dev->of_node, "goodix,firmware-name",
				    &name) ||
	    of_property_read_string(dev->of_node, "goodix,config-name",
				    &name))
		return -EINVAL;

	return 0;
}

static int gt9916r_probe(struct spi_device *spi)
{
	struct gt9916r_storm_guard guard;
	int ret;

	/*
	 * Dual-source gate: only the Goodix-specific compatible
	 * may probe.  The shared "xiaomi,touch-spi" node (FT3683G
	 * on other units) and any manual/modalias bind without
	 * that compatible are refused before anything else.
	 * There is deliberately no spi_device_id table below.
	 */
	if (!of_device_is_compatible(spi->dev.of_node, "goodix,gt9916r"))
		return -ENODEV;

	if (!spi->max_speed_hz || spi->max_speed_hz > GT9916R_SPI_MAX_HZ)
		return -EINVAL;

	ret = gt9916r_validate_board(&spi->dev);
	if (ret)
		return ret;

	/*
	 * Board contract is sane, but the controller protocol is
	 * not ported yet.  Initialise the storm guard so its
	 * fail-closed defaults are the state any future handler
	 * starts from, then refuse instead of issuing a guessed
	 * SPI transaction or registering an IRQ on the GPIO9
	 * line that storms on 6.6.166 hardware.
	 */
	gt9916r_storm_guard_init(&guard);
	dev_warn(&spi->dev,
		 "GT9916R protocol not ported yet (storm guard armed: limit=%u, backoff=%u..%u ms, latch after %u episodes); refusing probe\n",
		 GT9916R_STORM_INVALID_LIMIT, guard.backoff_ms,
		 GT9916R_STORM_BACKOFF_MAX_MS,
		 GT9916R_STORM_MAX_EPISODES);
	return -ENODEV;
}

static const struct of_device_id gt9916r_of_match[] = {
	{ .compatible = "goodix,gt9916r" },
	{ }
};
MODULE_DEVICE_TABLE(of, gt9916r_of_match);

static struct spi_driver gt9916r_driver = {
	.driver = {
		.name = "goodix-gt9916r",
		.of_match_table = gt9916r_of_match,
	},
	.probe = gt9916r_probe,
};
module_spi_driver(gt9916r_driver);

MODULE_DESCRIPTION("Goodix GT9916R touchscreen (rodin, fail-closed skeleton)");
MODULE_LICENSE("GPL");
