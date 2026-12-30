// SPDX-License-Identifier: GPL-2.0
/*
 * FocalTech FT3683G touchscreen skeleton -- rodin Linux 7.3.
 *
 * NAO-FLASHABLE, fail-closed by design:
 *  - the rodin touch node is status="disabled" and carries the
 *    shared "xiaomi,touch-spi" compatible, which this driver
 *    deliberately does NOT claim: the same spi1 child is fitted
 *    with a Goodix GT9916R on other units, so binding the shared
 *    compatible could probe the wrong controller.  This driver
 *    only matches "focaltech,ft3683g", to be added to the node
 *    once chip identification is proven on hardware;
 *  - if somebody flips the node to "okay" early with that
 *    compatible, probe validates the vendor-described board
 *    contract (15 MHz SPI ceiling, touch points, super-res
 *    coordinates, FOD geometry) and then still refuses with
 *    -ENODEV, because the FT3683G register map / chip-ID /
 *    report protocol is not ported from the vendor driver yet.
 *    No SPI transfer is issued, no GPIO is requested or driven,
 *    no regulator is enabled and no IRQ is registered here.
 *
 * What is real: the board contract above (see the header).
 * What lands next, in order: vendor register/chip-ID port,
 * storm-guarded IRQ handler (contract in the header), input
 * device reporting, then -- only with pinctrl/clock/regulator
 * providers, a local build proof, the GPIO9 storm
 * root-caused and Deivison's OK -- a node flip to "okay".
 */

#include <linux/module.h>
#include <linux/of.h>
#include <linux/spi/spi.h>

#include "focaltech-ft3683g.h"
#include "rodin-touch-dual.h"

/* Exact vendor scalar: absent, extra cells or drift all refuse.
 * Absence is not a default to invent: the vendor node describes
 * every property checked here (mt6899-touch-focaltech.dtsi).
 */
static int ft3683g_check_u32(struct device *dev, const char *prop,
			     u32 expected)
{
	struct property *pr = of_find_property(dev->of_node, prop, NULL);
	u32 val;

	if (!pr || of_property_read_u32(dev->of_node, prop, &val) ||
	    !rodin_touch_u32_exact(pr->length, val, expected)) {
		dev_err(dev, "%s missing/malformed/drifted\n", prop);
		return -EINVAL;
	}
	return 0;
}

static int ft3683g_check_array(struct device *dev, const char *prop,
			       const u32 *expected, unsigned int count)
{
	struct property *pr = of_find_property(dev->of_node, prop, NULL);
	u32 vals[12];
	unsigned int i;

	if (!pr || count > ARRAY_SIZE(vals) ||
	    pr->length != (int)(count * sizeof(u32)) ||
	    of_property_read_u32_array(dev->of_node, prop, vals, count))
		return -EINVAL;
	for (i = 0; i < count; i++) {
		if (expected && vals[i] != expected[i])
			return -EINVAL;
	}
	return 0;
}

static int ft3683g_validate_board(struct device *dev,
				  struct ft3683g_board_data *board)
{
	static const u32 coords[] = { 0, 0, FT3683G_COORD_MAX_X,
				      FT3683G_COORD_MAX_Y };
	static const u32 range[] = { 1, 5, 10, 15, 20 };
	static const u32 def[] = { 3, 3, 3, 3 };
	struct property *pr;
	const char *name;
	u32 val;
	int ret;

	ret = ft3683g_check_u32(dev, "reg", 0);
	if (ret)
		return ret;
	/* Pin exato 15 MHz: taxa menor inventada tambem e drift. */
	ret = ft3683g_check_u32(dev, "spi-max-frequency", FT3683G_SPI_MAX_HZ);
	if (ret)
		return ret;
	/* iovdd name only: no regulator is acquired here. */
	pr = of_find_property(dev->of_node, "focaltech,iovdd-name", NULL);
	if (!pr ||
	    of_property_read_string(dev->of_node, "focaltech,iovdd-name",
				    &name) ||
	    !rodin_touch_string_exact(pr->length, name, "iovdd_focal"))
		return -EINVAL;

	board->max_touch_points = FT3683G_MAX_TOUCH_POINTS;
	ret = ft3683g_check_u32(dev, "focaltech,max-touch-number",
				FT3683G_MAX_TOUCH_POINTS);
	if (ret)
		return ret;
	board->super_resolution = FT3683G_SUPER_RESOLUTION;
	ret = ft3683g_check_u32(dev, "focaltech,super-resolution-factors",
				FT3683G_SUPER_RESOLUTION);
	if (ret)
		return ret;
	board->coord_max_x = FT3683G_COORD_MAX_X;
	board->coord_max_y = FT3683G_COORD_MAX_Y;
	ret = ft3683g_check_array(dev, "focaltech,display-coords",
				  coords, ARRAY_SIZE(coords));
	if (ret)
		return ret;
	ret = ft3683g_check_array(dev, "focaltech,touch-range-array",
				  range, ARRAY_SIZE(range));
	if (ret)
		return ret;
	ret = ft3683g_check_array(dev, "focaltech,touch-def-array",
				  def, ARRAY_SIZE(def));
	if (ret)
		return ret;
	/* Expert tuning values are not asserted: shape only, 12 cells. */
	ret = ft3683g_check_array(dev, "focaltech,touch-expert-array",
				  NULL, 12);
	if (ret)
		return ret;

	pr = of_find_property(dev->of_node, "focaltech,support-fod", NULL);
	if (!pr ||
	    of_property_read_u32(dev->of_node, "focaltech,support-fod",
				 &val) ||
	    pr->length != (int)sizeof(u32) || val > 1)
		return -EINVAL;
	board->support_fod = !!val;
	if (board->support_fod) {
		/* FOD geometry must match the vendor panel area;
		 * it stays inert: nothing here arms FOD.
		 */
		if (ft3683g_check_u32(dev, "focaltech,fod-lx",
				      FT3683G_FOD_LX) ||
		    ft3683g_check_u32(dev, "focaltech,fod-ly",
				      FT3683G_FOD_LY) ||
		    ft3683g_check_u32(dev, "focaltech,fod-x-size",
				      FT3683G_FOD_SIZE) ||
		    ft3683g_check_u32(dev, "focaltech,fod-y-size",
				      FT3683G_FOD_SIZE))
			return -EINVAL;
	}
	{
		/* Report contract sanity: last slot at the far
		 * corner must validate and scale to the logical
		 * maxima (1219 x 2711).  Constants only; no report
		 * is read and probe still refuses below.
		 */
		const struct ft3683g_contact corner = {
			.id = FT3683G_MAX_TOUCH_POINTS - 1,
			.x = FT3683G_COORD_MAX_X,
			.y = FT3683G_COORD_MAX_Y,
			.active = true,
		};
		unsigned int logical_x, logical_y;

		if (!ft3683g_contact_logical(&corner, &logical_x,
					     &logical_y) ||
		    logical_x != FT3683G_COORD_MAX_X /
				 FT3683G_SUPER_RESOLUTION ||
		    logical_y != FT3683G_COORD_MAX_Y /
				 FT3683G_SUPER_RESOLUTION)
			return -EINVAL;
	}
	if (!board->support_fod &&
	    (of_property_present(dev->of_node, "focaltech,fod-lx") ||
		   of_property_present(dev->of_node, "focaltech,fod-ly") ||
		   of_property_present(dev->of_node,
				       "focaltech,fod-x-size") ||
		   of_property_present(dev->of_node,
				       "focaltech,fod-y-size"))) {
		/* Geometry without FOD is contradictory drift. */
		return -EINVAL;
	}
	return 0;
}

static int ft3683g_probe(struct spi_device *spi)
{
	struct device_node *np = spi->dev.of_node;
	struct ft3683g_board_data board;
	struct ft3683g_storm_guard guard;
	struct rodin_touch_gates gates = { };
	enum rodin_touch_vendor vendor;
	int ret;

	/*
	 * Dual-source gate, enforced not just documented: only the
	 * FocalTech compatible alone may proceed.  Shared-only is
	 * not ours, shared+vendor or both vendors is drift.  There
	 * is deliberately no spi_device_id table below.
	 */
	ret = rodin_touch_claim_check(RODIN_TOUCH_FOCALTECH_FT3683G,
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
		ret = rodin_touch_compatible_exact(RODIN_TOUCH_FOCALTECH_FT3683G, compat,
						   ncompat);
		if (ret)
			return ret;
	}

	/* CS0/mode0/15MHz exatos: forma DT fora do pin recusa. */
	if (!rodin_touch_spi_shape_exact(spi->chip_select[0], spi->mode,
					 spi->max_speed_hz, FT3683G_SPI_MAX_HZ))
		return -EINVAL;

	ret = ft3683g_validate_board(&spi->dev, &board);
	if (ret)
		return ret;

	/*
	 * Arbitration with honest gates: no chip-ID read exists
	 * (id_match stays false -- DT presence never proves the
	 * fitted part), protocol unported, providers undescribed,
	 * storm guard initialised but not wired to any IRQ.  The
	 * decide() contract therefore refuses; nothing below may
	 * turn this into a guessed SPI transaction at a part that
	 * may be the Goodix second source.
	 */
	ft3683g_storm_guard_init(&guard);
	gates.dt_enabled = of_device_is_available(np);
	ret = rodin_touch_decide(&gates, &vendor);
	dev_warn(&spi->dev,
		 "FT3683G protocol not ported yet (%u points, fod=%d, storm latch after %u episodes); refusing probe\n",
		 board.max_touch_points, board.support_fod,
		 FT3683G_STORM_EPISODES_MAX);
	if (ret)
		return ret;
	return -ENODEV;
}

static const struct of_device_id ft3683g_of_match[] = {
	{ .compatible = "focaltech,ft3683g" },
	{ }
};
MODULE_DEVICE_TABLE(of, ft3683g_of_match);

static struct spi_driver ft3683g_driver = {
	.driver = {
		.name = "focaltech-ft3683g",
		.of_match_table = ft3683g_of_match,
	},
	.probe = ft3683g_probe,
};
module_spi_driver(ft3683g_driver);

MODULE_DESCRIPTION("FocalTech FT3683G touchscreen (rodin, fail-closed skeleton)");
MODULE_LICENSE("GPL");
