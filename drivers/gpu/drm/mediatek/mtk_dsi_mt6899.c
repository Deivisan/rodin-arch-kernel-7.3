// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 DSI host driver skeleton -- rodin Linux 7.3.
 *
 * NAO-FLASHABLE, fail-closed by design:
 *  - the DTS node (dsi@1420a000, "mediatek,mt6899-dsi") is
 *    status="disabled", so probe normally never runs;
 *  - if somebody flips it to "okay" early, probe validates the
 *    vendor-described resources (reg size, IRQ, engine/digital/hs
 *    clocks, dphy) and then still refuses with -ENODEV, because
 *    the display pipeline it must attach to (0119 syscons, 0120
 *    mutex/ovl/dsc, 0121 clocks/phys/supplies, 0122 gate) is not
 *    ported yet.  No register is ever written, no clock enabled,
 *    no PHY powered from this skeleton.
 *
 * What is real here: the compatible, the resource contract, the
 * vendor driver_data and the two-candidate O10 panel child
 * contract (see mtk_dsi_mt6899.h).  What is deliberately absent:
 * modeset, bridge attach, DCS command path, IRQ handling and
 * panel sequencing -- all of that lands with 0120/0122, measured
 * on the local build first.
 */

#include <linux/build_bug.h>
#include <linux/clk.h>
#include <linux/err.h>
#include <linux/ioport.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/phy/phy.h>
#include <linux/platform_device.h>
#include <linux/string.h>

#include "mtk_dsi_mt6899.h"

/* No consumer yet: keep file-local, do not export a skeleton ABI. */
static const struct mtk_dsi_mt6899_data mt6899_dsi_data = {
	.reg_cmdq0_ofs = MT6899_DSI_REG_CMDQ0,
	.reg_cmdq1_ofs = MT6899_DSI_REG_CMDQ1,
	.reg_vm_cmd_con_ofs = MT6899_DSI_REG_VM_CMD_CON,
	.reg_vm_cmd_data_ofs = {
		MT6899_DSI_REG_VM_CMD_DATA0,
		MT6899_DSI_REG_VM_CMD_DATA10,
		MT6899_DSI_REG_VM_CMD_DATA20,
		MT6899_DSI_REG_VM_CMD_DATA30,
	},
	.dsi_buffer = true,
	.smi_dbg_disable = true,
	.support_shadow = false,
	.need_bypass_shadow = false,
	.need_wait_fifo = false,
	.require_phy_reset = true,
	.buffer_unit = 32,
	.sram_unit = 32,
	.urgent_lo_fifo_us = 14,
	.urgent_hi_fifo_us = 15,
	.max_vfp = 0x7ffe,
	.bubble_rate = 115,
};

/*
 * Every vendor offset must be 4-aligned and stay inside the
 * 0x1000-byte block, with the vendor strides intact.  Compile-time
 * mirror of mtk_dsi_mt6899_data_valid(): a bad edit fails the build
 * before it can fail on hardware.  (Onda2/3: was 2 of 7 offsets.)
 */
static_assert(!(MT6899_DSI_REG_CMDQ0 & 0x3) &&
	      MT6899_DSI_REG_CMDQ0 + 4 <= MT6899_DSI_REG_SIZE);
static_assert(MT6899_DSI_REG_CMDQ1 - MT6899_DSI_REG_CMDQ0 == 4 &&
	      MT6899_DSI_REG_CMDQ1 + 4 <= MT6899_DSI_REG_SIZE);
static_assert(!(MT6899_DSI_REG_VM_CMD_CON & 0x3) &&
	      MT6899_DSI_REG_VM_CMD_CON + 4 <= MT6899_DSI_REG_SIZE);
static_assert(MT6899_DSI_REG_VM_CMD_DATA0 - MT6899_DSI_REG_VM_CMD_CON == 8);
static_assert(MT6899_DSI_REG_VM_CMD_DATA10 - MT6899_DSI_REG_VM_CMD_DATA0 == 0x10);
static_assert(MT6899_DSI_REG_VM_CMD_DATA20 - MT6899_DSI_REG_VM_CMD_DATA0 == 0x20);
static_assert(MT6899_DSI_REG_VM_CMD_DATA30 - MT6899_DSI_REG_VM_CMD_DATA0 == 0x30 &&
	      MT6899_DSI_REG_VM_CMD_DATA30 + 4 <= MT6899_DSI_REG_SIZE);
static_assert(MT6899_DSI_REG_BASE == 0x1420a000 &&
	      MT6899_DSI_REG_SIZE == 0x1000);
static_assert(RODIN_DISP_PANEL_WIDTH == 1220 &&
	      RODIN_DISP_PANEL_HEIGHT == 2712);
static_assert(RODIN_DISP_STAGE_ALL == 0x1f);

struct mtk_dsi_mt6899 {
	struct device *dev;
	const struct mtk_dsi_mt6899_data *data;
	struct clk *engine_clk;
	struct clk *digital_clk;
	struct clk *hs_clk;
	struct phy *dphy;
	int irq;
};

/*
 * Verify the described panel set is exactly the measured vendor
 * pair (panel1@0/panel2@1, both disabled, gate-ic 4831) plus the
 * single ports node.  Read-only OF inspection: no panel is bound,
 * powered or sequenced, and probe() still refuses afterwards.
 * Unknown children are refused instead of ignored, so a mutated
 * DTS cannot smuggle a third panel past the future pipeline port.
 */
static int mtk_dsi_mt6899_check_panels(struct device *dev)
{
	struct mtk_dsi_mt6899_panel_desc panels[MT6899_DSI_PANEL_COUNT];
	struct device_node *child;
	unsigned int count = 0;
	unsigned int ports = 0;

	for_each_child_of_node(dev->of_node, child) {
		struct mtk_dsi_mt6899_panel_desc *desc;

		if (of_node_name_eq(child, "ports")) {
			ports++;
			continue;
		}
		if (count >= MT6899_DSI_PANEL_COUNT) {
			dev_err(dev, "unexpected extra DSI child %pOFn\n",
				child);
			of_node_put(child);
			return -EINVAL;
		}
		desc = &panels[count];
		if (of_device_is_compatible(child,
					    "o10_42_02_0a_dsc_vdo,lcm")) {
			desc->compat_id = MT6899_DSI_PANEL_COMPAT_42_02_0A;
		} else if (of_device_is_compatible(child,
						   "o10_36_02_0b_dsc_vdo,lcm")) {
			desc->compat_id = MT6899_DSI_PANEL_COMPAT_36_02_0B;
		} else {
			dev_err(dev, "unknown DSI panel child %pOFn\n", child);
			of_node_put(child);
			return -EINVAL;
		}
		if (of_property_read_u32(child, "reg", &desc->reg) ||
		    of_property_read_u32(child, "gate-ic", &desc->gate_ic)) {
			dev_err(dev, "panel %pOFn without reg/gate-ic\n",
				child);
			of_node_put(child);
			return -EINVAL;
		}
		desc->disabled = !of_device_is_available(child);
		count++;
	}
	if (ports != 1 || !mtk_dsi_mt6899_panels_valid(panels, count)) {
		dev_err(dev,
			"panel set is not the measured disabled O10 pair (ports=%u panels=%u)\n",
			ports, count);
		return -EINVAL;
	}
	return 0;
}

static int mtk_dsi_mt6899_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct mtk_dsi_mt6899 *dsi;
	struct resource *res;
	int ret;

	/*
	 * Fail-closed first: a disabled node must never probe, even
	 * if a future DTS edit or platform glue instantiates it by
	 * hand.  Refuse before allocating or acquiring anything, so
	 * no clock, PHY or register block is ever touched.
	 */
	if (!of_device_is_available(dev->of_node)) {
		dev_err(dev, "DSI node disabled, refusing probe (NAO-FLASHABLE)\n");
		return -ENODEV;
	}

	dsi = devm_kzalloc(dev, sizeof(*dsi), GFP_KERNEL);
	if (!dsi)
		return -ENOMEM;
	dsi->dev = dev;
	dsi->data = of_device_get_match_data(dev);
	if (!dsi->data)
		return -ENODEV;
	/*
	 * Validate the vendor tuple before acquiring anything: a
	 * corrupted/future-edited driver_data must fail here, not
	 * after clocks/PHY have been looked up.  Still fail-closed
	 * afterwards (final -ENODEV below); this only moves the
	 * refusal earlier and makes it total.
	 */
	if (!mtk_dsi_mt6899_data_valid(dsi->data)) {
		dev_err(dev, "driver_data is not the measured vendor tuple, refusing (NAO-FLASHABLE)\n");
		return -EINVAL;
	}

	res = platform_get_resource(pdev, IORESOURCE_MEM, 0);
	if (!res || res->start != MT6899_DSI_REG_BASE ||
	    resource_size(res) != MT6899_DSI_REG_SIZE) {
		dev_err(dev, "reg must be vendor block 0x%x+0x%x\n",
			MT6899_DSI_REG_BASE, MT6899_DSI_REG_SIZE);
		return -EINVAL;
	}

	dsi->irq = platform_get_irq(pdev, 0);
	if (dsi->irq <= 0)
		return dsi->irq ? dsi->irq : -ENXIO;

	/* Exactly one reg block and one IRQ are the vendor
	 * contract; a second of either is a mutated node, refused
	 * instead of silently ignored by the index-0 lookups.
	 */
	if (platform_get_resource(pdev, IORESOURCE_MEM, 1) ||
	    platform_irq_count(pdev) != 1) {
		dev_err(dev, "DSI node must carry exactly one reg and one IRQ\n");
		return -EINVAL;
	}

	ret = mtk_dsi_mt6899_check_panels(dev);
	if (ret)
		return ret;

	/*
	 * Pipeline gate (lane03-display): only DSI+panel are even
	 * described here, nothing is measured or enabled and HW
	 * work is not authorised, so the gate must refuse -EPERM
	 * and modeset/backlight/power must refuse -EPERM by
	 * construction.  A passing gate today is a bug, not a
	 * licence: fail probe instead of trusting it.  Read-only
	 * resource validation below still runs so missing clock/
	 * PHY providers are named; the final refusal is -ENODEV.
	 */
	{
		const struct rodin_disp_pipeline_state pipe = {
			.stages_described = RODIN_DISP_STAGE_DSI |
					    RODIN_DISP_STAGE_PANEL,
			.stages_measured = 0,
			.stages_enabled = 0,
			.panel_width = RODIN_DISP_PANEL_WIDTH,
			.panel_height = RODIN_DISP_PANEL_HEIGHT,
			.hw_authorized = false,
		};

		ret = rodin_disp_pipeline_gate(&pipe);
		if (ret != -EPERM ||
		    rodin_disp_modeset(&pipe, RODIN_DISP_PANEL_WIDTH,
				       RODIN_DISP_PANEL_HEIGHT) != -EPERM ||
		    rodin_disp_backlight_set(&pipe, 0) != -EPERM ||
		    rodin_disp_power_set(&pipe, false) != -EPERM) {
			dev_err(dev,
				"display pipeline gate open unmeasured, refusing (NAO-FLASHABLE)\n");
			return -EINVAL;
		}
		dev_err(dev,
			"display pipeline gate closed (-EPERM): unmeasured, disabled, no HW OK\n");
	}

	/*
	 * Vendor clock/phy contract: "engine", "digital", "hs" and
	 * phys "dphy".  Providers (dispsys1_config_clk, mipi_tx) are
	 * part of blocked series 0119/0121, so these lookups are
	 * expected to defer/fail today -- that is the fail-closed
	 * behaviour, not a bug to paper over with optional clocks.
	 */
	dsi->engine_clk = devm_clk_get(dev, "engine");
	if (IS_ERR(dsi->engine_clk)) {
		ret = PTR_ERR(dsi->engine_clk);
		dev_err(dev, "missing engine clock provider: %d (fail-closed)\n",
			ret);
		return ret;
	}
	dsi->digital_clk = devm_clk_get(dev, "digital");
	if (IS_ERR(dsi->digital_clk)) {
		ret = PTR_ERR(dsi->digital_clk);
		dev_err(dev, "missing digital clock provider: %d (fail-closed)\n",
			ret);
		return ret;
	}
	dsi->hs_clk = devm_clk_get(dev, "hs");
	if (IS_ERR(dsi->hs_clk)) {
		ret = PTR_ERR(dsi->hs_clk);
		dev_err(dev, "missing hs clock provider: %d (fail-closed)\n",
			ret);
		return ret;
	}
	dsi->dphy = devm_phy_get(dev, "dphy");
	if (IS_ERR(dsi->dphy)) {
		ret = PTR_ERR(dsi->dphy);
		dev_err(dev, "missing dphy PHY provider: %d (fail-closed)\n",
			ret);
		return ret;
	}

	/*
	 * Resources check out but there is still no pipeline to
	 * attach a bridge/panel to.  Refuse instead of half-probing:
	 * a bound-but-dead DSI host would invite modeset attempts
	 * against unpowered hardware.
	 */
	dev_err(dev,
		"MT6899 DSI skeleton: pipeline 0119-0122 not ported, refusing to drive hardware (NAO-FLASHABLE)\n");
	return -ENODEV;
}

static const struct of_device_id mtk_dsi_mt6899_of_match[] = {
	{ .compatible = "mediatek,mt6899-dsi", .data = &mt6899_dsi_data },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, mtk_dsi_mt6899_of_match);

static struct platform_driver mtk_dsi_mt6899_driver = {
	.probe = mtk_dsi_mt6899_probe,
	.driver = {
		.name = "mtk-dsi-mt6899",
		.of_match_table = mtk_dsi_mt6899_of_match,
	},
};
module_platform_driver(mtk_dsi_mt6899_driver);

MODULE_DESCRIPTION("MediaTek MT6899 DSI host skeleton (rodin, NAO-FLASHABLE)");
MODULE_LICENSE("GPL");
