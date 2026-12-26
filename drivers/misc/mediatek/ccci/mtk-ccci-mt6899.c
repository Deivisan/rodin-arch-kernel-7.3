// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 modem (CCCI) skeleton -- Linux 7.3 rodin.
 *
 * NAO-FLASHABLE, HW=0, fail-closed by construction: the DTS
 * nodes in mt6899-modem.dtsi are status = "disabled", the
 * dpmaif reserved-memory pools in mt6899-rodin.dts are
 * disabled with no consumer, and CONFIG_MTK_CCCI_MT6899 is
 * off.  Even if all three gates were flipped by hand, probe()
 * refuses to bind with -ENODEV.
 *
 * Deliberately absent, and guarded by
 * scripts/check-rodin-modem-ccci-skeleton.py: no boot/DO_START
 * sequence, no IPC/CCIF ring, no firmware or NVRAM access, no
 * ioremap, IRQ, clock, regulator, power-domain or mailbox
 * handling.  None of those providers/paths are ported to 7.3
 * or measured on rodin.  A real port needs, together: CCIF
 * clock/power providers, the LK-injected reserved-memory map
 * from an authorised live DT, a measured HS1 handshake and
 * explicit OK from Deivison for any hardware step.
 */

#include <linux/err.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include "mtk-ccci-mt6899.h"

/* Mirrors mt6899-modem.dtsi; cross-checked by the checker. */
static const struct mtk_ccci_window mt6899_ccci_windows[] = {
	[MT6899_CCCI_MDDRIVER] = { "mddriver", 0x0d180000, 0x2000 },
	[MT6899_CCCI_CCIF_AP] = { "ccif-ap", 0x10209000, 0x1000 },
	[MT6899_CCCI_CCIF_MD] = { "ccif-md", 0x1020a000, 0x1000 },
	/* Window size unknown in inventory; 0 = not invented. */
	[MT6899_CCCI_DPMAIF] = { "dpmaif", 0x10014000, 0 },
};

static int mtk_ccci_mt6899_probe(struct platform_device *pdev)
{
	/*
	 * Skeleton only: never bind, never touch hardware.
	 * -ENODEV (not -EPROBE_DEFER) so a hand-flipped DTS
	 * fails loudly instead of retrying forever.
	 */
	dev_warn(&pdev->dev,
		 "CCCI skeleton: modem disabled on rodin 7.3 (HW=0), refusing to bind\n");
	return -ENODEV;
}

static const struct of_device_id mtk_ccci_mt6899_of_match[] = {
	{ .compatible = "mediatek,mddriver" },
	{ .compatible = "mediatek,ccci_ccif" },
	{ .compatible = "mediatek,dpmaif" },
	{ }
};
MODULE_DEVICE_TABLE(of, mtk_ccci_mt6899_of_match);

static struct platform_driver mtk_ccci_mt6899_driver = {
	.probe = mtk_ccci_mt6899_probe,
	.driver = {
		.name = "mtk-ccci-mt6899",
		.of_match_table = mtk_ccci_mt6899_of_match,
	},
};
module_platform_driver(mtk_ccci_mt6899_driver);

MODULE_DESCRIPTION("MediaTek MT6899 CCCI modem skeleton (disabled, -ENODEV)");
MODULE_LICENSE("GPL");
