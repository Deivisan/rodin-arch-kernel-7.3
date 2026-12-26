// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 display clock controllers (mmsys0, mmsys1,
 * ovlsys_config) - Linux 7.3 rodin, fail-closed skeleton.
 *
 * NAO-FLASHABLE, HW=0. The DT nodes (series patch 0119, DT
 * vivo HH97) ship status="disabled" and probe defers on
 * purpose: the consolidado corpus carries only the provider
 * compatibles/regs (0x14000000/0x14200000/0x14400000) and the
 * consumer clock ids of 0120/0121 (mutex 3/3/7, ovl 9,
 * dsc 21, dsi engine 29/digital 53, see
 * dt-bindings/clock/mt6899-mmsys-clk.h). The vendor gate
 * table - gate register offsets, bit positions, parent
 * clocks and total count per controller - is not in that
 * corpus, so registering gates here would mean inventing
 * clocks. This driver therefore registers no provider and
 * performs no register writes; it only binds the
 * compatibles so the contract is compile-checked and a
 * future status flip defers instead of publishing orphan
 * clocks.
 *
 * Flip checklist for the lane that removes the guard, all
 * from the vendor primary source, none guessed:
 *  1. vendor gate table per controller (offset/bit/parent)
 *     covering at least the ids in mt6899-mmsys-clk.h;
 *  2. parent clocks described and registering (mm_hw_ccf
 *     vote path for mmsys1, mediatek,mm-hw-ccf in 0119);
 *  3. power domains (hfrpsys) bindable, lane 40 item 2;
 *  4. nodes flipped from disabled only with Deivison OK.
 */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include <dt-bindings/clock/mt6899-mmsys-clk.h>

struct mt6899_mmsys_data {
	const unsigned int *known_ids;
	unsigned int nr_known_ids;
};

static const unsigned int mt6899_mmsys0_ids[] = {
	CLK_MMSYS0_DISP_MUTEX,
};

static const unsigned int mt6899_mmsys1_ids[] = {
	CLK_MMSYS1_DISP_MUTEX,
	CLK_MMSYS1_DISP_DSC,
	CLK_MMSYS1_DSI_ENGINE,
	CLK_MMSYS1_DSI_DIGITAL,
};

static const unsigned int mt6899_ovlsys_ids[] = {
	CLK_OVLSYS_DISP_MUTEX,
	CLK_OVLSYS_DISP_OVL,
};

static const struct mt6899_mmsys_data mt6899_mmsys0_data = {
	.known_ids = mt6899_mmsys0_ids,
	.nr_known_ids = ARRAY_SIZE(mt6899_mmsys0_ids),
};

static const struct mt6899_mmsys_data mt6899_mmsys1_data = {
	.known_ids = mt6899_mmsys1_ids,
	.nr_known_ids = ARRAY_SIZE(mt6899_mmsys1_ids),
};

static const struct mt6899_mmsys_data mt6899_ovlsys_data = {
	.known_ids = mt6899_ovlsys_ids,
	.nr_known_ids = ARRAY_SIZE(mt6899_ovlsys_ids),
};

static int clk_mt6899_mmsys_probe(struct platform_device *pdev)
{
	const struct mt6899_mmsys_data *data;

	data = of_device_get_match_data(&pdev->dev);
	if (!data || !data->nr_known_ids)
		return -ENODEV;

	/*
	 * Fail-closed: no vendor gate table in tree (see file
	 * header). Defer instead of registering invented
	 * gates or a provider that resolves ids to orphans.
	 */
	return dev_err_probe(&pdev->dev, -EPROBE_DEFER,
			     "mmsys gate table unverified: %u consumer ids known, no provider registered\n",
			     data->nr_known_ids);
}

static const struct of_device_id of_match_clk_mt6899_mmsys[] = {
	{ .compatible = "mediatek,mt6899-mmsys0",
	  .data = &mt6899_mmsys0_data },
	{ .compatible = "mediatek,mt6899-mmsys1",
	  .data = &mt6899_mmsys1_data },
	{ .compatible = "mediatek,mt6899-ovlsys_config",
	  .data = &mt6899_ovlsys_data },
	{ }
};
MODULE_DEVICE_TABLE(of, of_match_clk_mt6899_mmsys);

static struct platform_driver clk_mt6899_mmsys_drv = {
	.probe = clk_mt6899_mmsys_probe,
	.driver = {
		.name = "clk-mt6899-mmsys",
		.of_match_table = of_match_clk_mt6899_mmsys,
	},
};
module_platform_driver(clk_mt6899_mmsys_drv);

MODULE_DESCRIPTION("MediaTek MT6899 display (mmsys) clock driver, fail-closed skeleton");
MODULE_LICENSE("GPL");
