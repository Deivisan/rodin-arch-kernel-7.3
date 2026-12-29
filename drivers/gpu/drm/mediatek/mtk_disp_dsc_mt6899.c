// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 display DSC wrap skeleton -- rodin Linux 7.3.
 *
 * NAO-FLASHABLE, fail-closed by design:
 *  - the DTS node (disp1-dsc-wrap0@14206000,
 *    "mediatek,mt6899-disp-dsc") is status="disabled" and the
 *    Kconfig symbol defaults n, so probe normally never runs;
 *  - if somebody flips it to "okay" early, probe validates the
 *    vendor resource contract (reg block, IRQ, dispsys1 clock)
 *    and then still refuses with -ENODEV: the O10 DSC slice
 *    parameters are unmeasured (see mtk_disp_dsc_mt6899.h) and
 *    the mutex/ovl pipeline it feeds (0120) plus the display
 *    gate (0122) are not ported.  No register is ever mapped or
 *    written, no clock enabled, no IRQ requested here.
 *
 * What is real: the compatible, the resource contract and the
 * parameter gate a future measured tuple must pass.  What is
 * deliberately absent: DSC register programming, bridge/encoder
 * attach and panel sequencing.
 */

#include <linux/clk.h>
#include <linux/err.h>
#include <linux/ioport.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include "mtk_disp_dsc_mt6899.h"

/*
 * Unmeasured on purpose: slice geometry/bpp/chunk of the O10
 * panels were never extracted (data/panel_o10_matriz.json).
 * Filling this in requires vendor-measured values, not guesses.
 */
static const struct mtk_disp_dsc_mt6899_params mt6899_disp_dsc_params = {
	.measured = false,
};

static int mtk_disp_dsc_mt6899_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	const struct mtk_disp_dsc_mt6899_params *params;
	struct resource *res;
	struct clk *clk;
	u64 reg_start, reg_size;
	int irq;

	/*
	 * Fail-closed first, same contract as the MT6899 DSI host
	 * probe: a disabled node must never probe, even if a future
	 * DTS edit or platform glue instantiates it by hand.  Refuse
	 * before acquiring anything, so no clock or register block
	 * is ever touched for a node that is not even enabled.
	 */
	if (!of_device_is_available(dev->of_node)) {
		dev_err(dev, "DSC node disabled, refusing probe (NAO-FLASHABLE)\n");
		return -ENODEV;
	}

	params = of_device_get_match_data(dev);
	if (!params)
		return -ENODEV;

	res = platform_get_resource(pdev, IORESOURCE_MEM, 0);
	reg_start = res ? res->start : 0;
	reg_size = res ? resource_size(res) : 0;
	irq = platform_get_irq(pdev, 0);
	/*
	 * IRQ/clock provider errors propagate, not collapse into
	 * the contract check below as
	 * -EINVAL: that would fail probe permanently instead of
	 * reprobing once the providers appear (same contract the
	 * MT6899 DSI host probe already follows).
	 */
	if (irq < 0)
		return irq;
	if (!irq)
		return -ENXIO;
	/*
	 * Exactly one reg block and one IRQ are the vendor
	 * contract; a second of either is a mutated node, refused
	 * instead of silently ignored by the index-0 lookups above
	 * (same contract the MT6899 DSI host probe already follows).
	 */
	if (platform_get_resource(pdev, IORESOURCE_MEM, 1) ||
	    platform_irq_count(pdev) != 1) {
		dev_err(dev, "DSC node must carry exactly one reg and one IRQ\n");
		return -EINVAL;
	}
	clk = devm_clk_get(dev, NULL);
	if (IS_ERR(clk))
		return PTR_ERR(clk);
	if (!mtk_disp_dsc_mt6899_contract_valid(reg_start, reg_size, irq,
						!IS_ERR(clk))) {
		dev_err(dev,
			"reg/irq/clock is not the vendor DSC contract, refusing (NAO-FLASHABLE)\n");
		return -EINVAL;
	}

	if (!mtk_disp_dsc_mt6899_params_valid(params)) {
		dev_err(dev,
			"O10 DSC parameters unmeasured, refusing to program DSC (NAO-FLASHABLE)\n");
		return -ENODEV;
	}

	/*
	 * Even a measured tuple does not bind yet: without the
	 * mutex/ovl pipeline (0120) and display gate (0122) a
	 * bound DSC block would invite modeset against unpowered
	 * hardware.  Refuse instead of half-probing.
	 */
	dev_err(dev,
		"MT6899 disp-dsc skeleton: pipeline 0120/0122 not ported, refusing (NAO-FLASHABLE)\n");
	return -ENODEV;
}

static const struct of_device_id mtk_disp_dsc_mt6899_of_match[] = {
	{ .compatible = "mediatek,mt6899-disp-dsc",
	  .data = &mt6899_disp_dsc_params },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, mtk_disp_dsc_mt6899_of_match);

static struct platform_driver mtk_disp_dsc_mt6899_driver = {
	.probe = mtk_disp_dsc_mt6899_probe,
	.driver = {
		.name = "mtk-disp-dsc-mt6899",
		.of_match_table = mtk_disp_dsc_mt6899_of_match,
	},
};
module_platform_driver(mtk_disp_dsc_mt6899_driver);

MODULE_DESCRIPTION("MediaTek MT6899 display DSC skeleton (rodin, NAO-FLASHABLE)");
MODULE_LICENSE("GPL");
