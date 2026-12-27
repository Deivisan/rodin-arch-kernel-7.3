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

static_assert(MTK_CCCI_STAGE_MDDRIVER - MTK_CCCI_STAGE_CCIF == 1 &&
	      MTK_CCCI_STAGE_DPMAIF - MTK_CCCI_STAGE_MDDRIVER == 1,
	      "CCCI stage order must stay ccif < mddriver < dpmaif");

/*
 * The window table is inventory data for the future port and
 * has no runtime consumer yet; pin its size at compile time
 * so a dropped/added window id fails the build instead of
 * silently shifting the designated initialisers, and so the
 * table is not an unused-const-variable warning in the
 * compile-only mini-build object.
 */
static_assert(ARRAY_SIZE(mt6899_ccci_windows) ==
	      MT6899_CCCI_NR_WINDOWS,
	      "CCCI window table must cover every window id");

static const char *const mtk_ccci_stage_names[MTK_CCCI_NR_STAGES] = {
	[MTK_CCCI_STAGE_CCIF] = "ccci_ccif",
	[MTK_CCCI_STAGE_MDDRIVER] = "mddriver",
	[MTK_CCCI_STAGE_DPMAIF] = "dpmaif",
};

/*
 * Provider gate, checked before anything else in probe():
 * a disabled node, or a node without the clock/power
 * providers a real CCIF port would need, refuses to bind
 * with -ENODEV before any MMIO mapping, IRQ request or
 * doorbell could exist.  The disabled-only binding
 * (mediatek,mt6899-ccci.yaml) deliberately has no clocks or
 * power-domains property, so this gate always refuses
 * today; providers alone never arm the modem either, hence
 * the unconditional final -ENODEV.  A real port replaces
 * that return only together with measured providers, the
 * LK reserved-memory map and explicit OK from Deivison.
 * Order guarded by
 * scripts/check-rodin-modem-ccci-probe-gate.py.
 */
static int mtk_ccci_gate_providers(struct device *dev)
{
	if (!of_device_is_available(dev->of_node))
		return -ENODEV;
	if (!of_property_present(dev->of_node, "clocks") ||
	    !of_property_present(dev->of_node, "power-domains"))
		return -ENODEV;
	return -ENODEV;
}

static int mtk_ccci_mt6899_probe(struct platform_device *pdev)
{
	enum mtk_ccci_stage stage =
		(enum mtk_ccci_stage)(uintptr_t)
		of_device_get_match_data(&pdev->dev);
	int ret = mtk_ccci_gate_providers(&pdev->dev);

	if (ret)
		return ret;

	/*
	 * Skeleton only: never bind, never touch hardware, in
	 * canonical stage order or any other.  -ENODEV (not
	 * -EPROBE_DEFER) so a hand-flipped DTS fails loudly
	 * instead of retrying forever, and a consumer stage
	 * (mddriver/dpmaif) can never run ahead of the CCIF
	 * HIF the way the unbound ccifdriver broke HS1 on 6.6.
	 */
	/*
	 * Unsigned compare: match data is a cast integer, so a
	 * negative/garbage stage must land in "unknown", not
	 * index mtk_ccci_stage_names[] out of bounds (a plain
	 * stage < MTK_CCCI_NR_STAGES passes for stage < 0).
	 */
	dev_warn(&pdev->dev,
		 "CCCI skeleton stage %s: modem disabled on rodin 7.3 (HW=0), refusing to bind\n",
		 (unsigned int)stage < MTK_CCCI_NR_STAGES ?
			 mtk_ccci_stage_names[stage] : "unknown");
	return -ENODEV;
}

/*
 * Canonical order, first entry first: ccci_ccif (HIF),
 * mddriver (MD sequencer), dpmaif (data path).  No
 * MODULE_DEVICE_TABLE on purpose: a modalias would let
 * udev autoload this driver past the disabled DTS nodes
 * and the canonical order.  Built-in only (Kconfig bool).
 */
static const struct of_device_id mtk_ccci_mt6899_of_match[] = {
	{ .compatible = "mediatek,ccci_ccif",
	  .data = (void *)MTK_CCCI_STAGE_CCIF },
	{ .compatible = "mediatek,mddriver",
	  .data = (void *)MTK_CCCI_STAGE_MDDRIVER },
	{ .compatible = "mediatek,dpmaif",
	  .data = (void *)MTK_CCCI_STAGE_DPMAIF },
	{ }
};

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
