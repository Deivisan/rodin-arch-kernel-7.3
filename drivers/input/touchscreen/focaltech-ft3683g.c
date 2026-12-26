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
 * providers, a deivihome build proof, the GPIO9 storm
 * root-caused and Deivison's OK -- a node flip to "okay".
 */

#include <linux/module.h>
#include <linux/of.h>
#include <linux/spi/spi.h>

#include "focaltech-ft3683g.h"

static int ft3683g_validate_board(struct device *dev,
				  struct ft3683g_board_data *board)
{
	struct device_node *np = dev->of_node;
	u32 coords[4];
	u32 val;
	int ret;

	board->max_touch_points = FT3683G_MAX_TOUCH_POINTS;
	ret = of_property_read_u32(np, "focaltech,max-touch-number", &val);
	if (ret && of_property_present(np, "focaltech,max-touch-number"))
		return -EINVAL;
	if (!ret) {
		if (!val || val > FT3683G_MAX_TOUCH_POINTS)
			return -EINVAL;
		board->max_touch_points = val;
	}

	board->super_resolution = FT3683G_SUPER_RESOLUTION;
	ret = of_property_read_u32(np, "focaltech,super-resolution-factors",
				   &val);
	if (ret && of_property_present(np,
				       "focaltech,super-resolution-factors"))
		return -EINVAL;
	if (!ret && val != FT3683G_SUPER_RESOLUTION)
		return -EINVAL;

	board->coord_max_x = FT3683G_COORD_MAX_X;
	board->coord_max_y = FT3683G_COORD_MAX_Y;
	ret = of_property_read_u32_array(np, "focaltech,display-coords",
					 coords, ARRAY_SIZE(coords));
	if (ret && of_property_present(np, "focaltech,display-coords"))
		return -EINVAL;
	if (!ret) {
		if (coords[0] || coords[1] ||
		    coords[2] != FT3683G_COORD_MAX_X ||
		    coords[3] != FT3683G_COORD_MAX_Y)
			return -EINVAL;
	}

	board->support_fod = false;
	ret = of_property_read_u32(np, "focaltech,support-fod", &val);
	if (ret && of_property_present(np, "focaltech,support-fod"))
		return -EINVAL;
	if (!ret) {
		if (val > 1)
			return -EINVAL;
		board->support_fod = !!val;
	}
	if (board->support_fod) {
		/* FOD geometry must match the vendor panel area;
		 * it stays inert: nothing here arms FOD.
		 */
		if (of_property_read_u32(np, "focaltech,fod-lx", &val) ||
		    val != FT3683G_FOD_LX ||
		    of_property_read_u32(np, "focaltech,fod-ly", &val) ||
		    val != FT3683G_FOD_LY ||
		    of_property_read_u32(np, "focaltech,fod-x-size", &val) ||
		    val != FT3683G_FOD_SIZE ||
		    of_property_read_u32(np, "focaltech,fod-y-size", &val) ||
		    val != FT3683G_FOD_SIZE)
			return -EINVAL;
	}

	return 0;
}

static int ft3683g_probe(struct spi_device *spi)
{
	struct ft3683g_board_data board;
	int ret;

	/*
	 * Dual-source gate: only the FocalTech-specific compatible
	 * may probe.  The shared "xiaomi,touch-spi" node (Goodix
	 * GT9916R on other units) and any manual/modalias bind
	 * without that compatible are refused before anything else.
	 * There is deliberately no spi_device_id table below.
	 */
	if (!of_device_is_compatible(spi->dev.of_node,
				     "focaltech,ft3683g"))
		return -ENODEV;

	if (!spi->max_speed_hz || spi->max_speed_hz > FT3683G_SPI_MAX_HZ)
		return -EINVAL;

	ret = ft3683g_validate_board(&spi->dev, &board);
	if (ret)
		return ret;

	/*
	 * Board contract is sane, but the controller protocol is
	 * not ported yet.  Refuse instead of issuing a guessed SPI
	 * transaction at a part that may be the Goodix second
	 * source, and instead of registering an IRQ on the GPIO9
	 * line that storms on 6.6 hardware.
	 */
	dev_warn(&spi->dev,
		 "FT3683G protocol not ported yet (%u points, fod=%d); refusing probe\n",
		 board.max_touch_points, board.support_fod);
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
