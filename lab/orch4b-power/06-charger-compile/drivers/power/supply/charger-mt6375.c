// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6375 charger skeleton (rodin / MT6899) -- fail-closed.
 *
 * NAO-FLASHABLE, HW=0, everything disabled in DTS.
 *
 * Layering: "mediatek,mt6375" is the I2C MFD parent (0x34 on
 * i2c5, disabled); "mediatek,mt6375-chg" is its charger child.
 * This driver binds only the charger child, as a platform
 * device the future MFD would create, so it can never claim
 * the parent, the gauge, the TCPC or any other MT6375 function.
 * Until that MFD exists the child is never instantiated; if it
 * ever is, probe() below refuses with -ENODEV.
 *
 * Deliberately absent, and not to be added without the gates in
 * charger-mt6375.h: any bus access, register read or write,
 * power-supply registration, regulator/GPIO/IRQ handling, and
 * every form of charge-current/CV/OTG/PD actuation.  A charger
 * that cannot prove its register map must not touch the chip.
 */

#include <linux/errno.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include "charger-mt6375.h"

static int mt6375_charger_probe(struct platform_device *pdev)
{
	const struct mt6375_charger_data *data;

	data = of_device_get_match_data(&pdev->dev);

	/*
	 * Unconditional refusal (see charger-mt6375.h).  The log
	 * line exists so a future bring-up that instantiates this
	 * child sees an explicit, greppable reason instead of a
	 * silently unbound device -- and still gets no charging.
	 */
	dev_err(&pdev->dev,
		"MT6375 charger not HW-validated on rodin; "
		"refusing to probe (fail-closed, no charging actuation)\n");

	return mt6375_charger_probe_guard(data);
}

static const struct of_device_id mt6375_charger_of_match[] = {
	{ .compatible = "mediatek,mt6375-chg", .data = &mt6375_chg_data },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6375_charger_of_match);

static struct platform_driver mt6375_charger_driver = {
	.probe = mt6375_charger_probe,
	.driver = {
		.name = "charger-mt6375",
		.of_match_table = mt6375_charger_of_match,
	},
};
module_platform_driver(mt6375_charger_driver);

MODULE_DESCRIPTION("MediaTek MT6375 charger skeleton (fail-closed)");
MODULE_AUTHOR("Deivinho (Muse) <deivinho@muse.ai>");
MODULE_LICENSE("GPL");
