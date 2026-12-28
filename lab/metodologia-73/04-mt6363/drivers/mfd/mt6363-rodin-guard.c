// SPDX-License-Identifier: GPL-2.0
/*
 * MT6363 main PMIC (rodin/MT6899, SPMI slave 4) -- fail-closed guard.
 * NAO-FLASHABLE, HW=0.  Staging only: do NOT merge as-is.
 *
 * Why a guard and not a regulator driver: the real Linux 7.3 tree
 * already ships drivers/regulator/mt6363-regulator.c (Collabora,
 * CONFIG_REGULATOR_MT6363=y, .o built in build-7.3-shared), a
 * platform driver matching "mediatek,mt6363-regulator" as a child
 * of the SPMI device.  Writing a second SPMI/regulator driver here
 * would duplicate it.  What does not exist upstream is a driver or
 * binding for the parent "mediatek,mt6363" node itself.
 *
 * This skeleton therefore does exactly one thing: if the parent
 * node is ever enabled before the DTS is reshaped to the upstream
 * binding (regulators child with compatible + reg base, upstream
 * rail node names, SPMI IRQ domain present), probe refuses with
 * -ENODEV.  Zero SPMI/regmap access, zero regulator registration,
 * zero always-on/boot-on: no rail can be powered through here.
 *
 * Removal condition: DTS matches
 * Documentation/devicetree/bindings/regulator/
 * mediatek,mt6363-regulator.yaml, spmi bus + IRQ domain measured
 * on the local build machine, consumers still disabled, Deivison's explicit OK.
 */
#include <linux/errno.h>
#include <linux/mod_devicetable.h>
#include <linux/module.h>
#include <linux/spmi.h>

static int mt6363_rodin_guard_probe(struct spmi_device *sdev)
{
	/* Fail closed: never touch the PMIC from this skeleton. */
	dev_err(&sdev->dev,
		"mt6363 guard: refusing probe (-ENODEV), upstream mt6363-regulator DTS shape not in place\n");
	return -ENODEV;
}

static const struct of_device_id mt6363_rodin_guard_match[] = {
	{ .compatible = "mediatek,mt6363" },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, mt6363_rodin_guard_match);

static struct spmi_driver mt6363_rodin_guard_driver = {
	.driver = {
		.name = "mt6363-rodin-guard",
		.of_match_table = mt6363_rodin_guard_match,
	},
	.probe = mt6363_rodin_guard_probe,
};
module_spmi_driver(mt6363_rodin_guard_driver);

MODULE_AUTHOR("Deivinho (Muse) <deivinho@muse.ai>");
MODULE_DESCRIPTION("Fail-closed guard for MediaTek MT6363 main PMIC (rodin)");
MODULE_LICENSE("GPL");
