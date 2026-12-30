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
 * providers, a local build proof, the GPIO9 storm
 * root-caused (PASS: IRQ delta <= 5 in 60 s at rest + real
 * touch) and Deivison's explicit OK -- a node flip to "okay".
 */

#include <linux/module.h>
#include <linux/of.h>
#include <linux/spi/spi.h>

#include "goodix-gt9916r.h"
#include "rodin-touch-dual.h"

static int gt9916r_check_u32(struct device *dev, const char *prop,
			     u32 expected)
{
	struct property *pr = of_find_property(dev->of_node, prop, NULL);
	u32 val;

	/* Absent is a contract violation too, and so are extra
	 * cells: the vendor node describes every property checked
	 * here exactly once, as one cell (mt6899-touch-goodix.dtsi).
	 * Guessing a geometry would be fail-open.
	 */
	if (!pr || of_property_read_u32(dev->of_node, prop, &val) ||
	    !rodin_touch_u32_exact(pr->length, val, expected)) {
		dev_err(dev, "%s missing/malformed/drifted\n", prop);
		return -EINVAL;
	}
	return 0;
}

/* Exact vendor string: a second string or a renamed firmware
 * image is drift.  Names only: nothing is requested or loaded.
 */
static int gt9916r_check_string(struct device *dev, const char *prop,
				const char *expected)
{
	struct property *pr = of_find_property(dev->of_node, prop, NULL);
	const char *name;

	if (!pr || of_property_read_string(dev->of_node, prop, &name) ||
	    !rodin_touch_string_exact(pr->length, name, expected)) {
		dev_err(dev, "%s missing/malformed/drifted\n", prop);
		return -EINVAL;
	}
	return 0;
}

static int gt9916r_validate_board(struct device *dev)
{
	struct property *pr;
	int ret;

	ret = gt9916r_check_u32(dev, "reg", 0);
	if (ret)
		return ret;
	/* Pin exato 15 MHz: taxa menor inventada tambem e drift. */
	ret = gt9916r_check_u32(dev, "spi-max-frequency", GT9916R_SPI_MAX_HZ);
	if (ret)
		return ret;
	ret = gt9916r_check_string(dev, "goodix,iovdd-name", "iovdd");
	if (ret)
		return ret;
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
	ret = gt9916r_check_string(dev, "goodix,firmware-name",
				   "goodix_firmware_rodin");
	if (ret)
		return ret;
	ret = gt9916r_check_string(dev, "goodix,config-name",
				   "goodix_cfg_group_rodin");
	if (ret)
		return ret;
	/* Expert tuning values are not asserted: shape only, 12 cells. */
	pr = of_find_property(dev->of_node, "goodix,touch-expert-array",
			      NULL);
	if (!pr || pr->length != (int)(12 * sizeof(u32)))
		return -EINVAL;
	/*
	 * Report contract sanity (issue #12): the described maxima
	 * must form a valid active contact at the far corner and
	 * scale to the logical panel maxima (1219 x 2711).  This
	 * only validates the constants against each other; no
	 * report is read and probe still refuses below.
	 */
	{
		const struct gt9916r_contact corner = {
			.x = GT9916R_PANEL_MAX_X,
			.y = GT9916R_PANEL_MAX_Y,
			.w = GT9916R_PANEL_MAX_W,
			.p = GT9916R_PANEL_MAX_P,
			.active = true,
		};
		unsigned int logical_x, logical_y;

		if (!gt9916r_contact_logical(&corner, &logical_x,
					     &logical_y) ||
		    logical_x != GT9916R_PANEL_MAX_X /
				 GT9916R_SUPER_RES_FACTOR ||
		    logical_y != GT9916R_PANEL_MAX_Y /
				 GT9916R_SUPER_RES_FACTOR)
			return -EINVAL;
	}
	return 0;
}

static int gt9916r_probe(struct spi_device *spi)
{
	struct device_node *np = spi->dev.of_node;
	struct gt9916r_storm_guard guard;
	struct rodin_touch_gates gates = { };
	enum rodin_touch_vendor vendor;
	int ret;

	/*
	 * Dual-source gate, enforced not just documented: only the
	 * Goodix compatible alone may proceed.  Shared-only is not
	 * ours, shared+vendor or both vendors is drift.  There is
	 * deliberately no spi_device_id table below.
	 */
	ret = rodin_touch_claim_check(RODIN_TOUCH_GOODIX_GT9916R,
				      of_device_is_compatible(np, "xiaomi,touch-spi"),
				      of_device_is_compatible(np, "goodix,gt9916r"),
				      of_device_is_compatible(np, "focaltech,ft3683g"));
	if (ret)
		return ret;

	{
		/* Booleans nao veem compatible extra/duplicado
		 * inventado: lista crua tem que ser so a nossa.
		 */
		const char *compat = NULL;
		int ncompat = of_property_count_strings(np, "compatible");

		if (ncompat == 1)
			of_property_read_string_index(np, "compatible",
						      0, &compat);
		ret = rodin_touch_compatible_exact(RODIN_TOUCH_GOODIX_GT9916R, compat,
						   ncompat);
		if (ret)
			return ret;
	}

	/* CS0/mode0/15MHz exatos: forma DT fora do pin recusa. */
	if (!rodin_touch_spi_shape_exact(spi->chip_select[0], spi->mode,
					 spi->max_speed_hz, GT9916R_SPI_MAX_HZ))
		return -EINVAL;

	ret = gt9916r_validate_board(&spi->dev);
	if (ret)
		return ret;

	/*
	 * Arbitration with honest gates: no chip-ID read exists
	 * (id_match stays false -- DT presence never proves the
	 * fitted part), protocol unported, providers undescribed,
	 * storm guard initialised but not wired to the GPIO9 IRQ
	 * that storms on 6.6.166 hardware.  decide() refuses.
	 */
	gt9916r_storm_guard_init(&guard);
	gates.dt_enabled = of_device_is_available(np);
	ret = rodin_touch_decide(&gates, &vendor);
	dev_warn(&spi->dev,
		 "GT9916R protocol not ported yet (storm guard armed: limit=%u, backoff=%u..%u ms, latch after %u episodes); refusing probe\n",
		 GT9916R_STORM_INVALID_LIMIT, guard.backoff_ms,
		 GT9916R_STORM_BACKOFF_MAX_MS,
		 GT9916R_STORM_MAX_EPISODES);
	if (ret)
		return ret;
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
