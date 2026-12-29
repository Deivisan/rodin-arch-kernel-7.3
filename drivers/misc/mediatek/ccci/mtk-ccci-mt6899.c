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
#include <linux/ioport.h>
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

/* Existing compatibles only (binding mediatek,mt6899-ccci.yaml);
 * the diag gate checks identity against these, invents none.
 */
/* Indexed by enum mtk_ccci_stage (ccif, mddriver, dpmaif). */
static const char *const mtk_ccci_stage_compat[MTK_CCCI_NR_STAGES] = {
	"mediatek,ccci_ccif", "mediatek,mddriver", "mediatek,dpmaif",
};

/*
 * The only modem ops that exist: boot, reset and CCCI write
 * are -EPERM by construction (see the header).  There is no
 * other entry point to arm, and nothing calls these to touch
 * hardware; the table pins the refusal surface for the
 * checker instead of leaving it implicit.
 */
static const struct mtk_ccci_diag_ops mtk_ccci_mt6899_diag_ops
	__maybe_unused = {
	.boot = mtk_ccci_diag_boot,
	.reset = mtk_ccci_diag_reset,
	.write = mtk_ccci_diag_write,
};

/*
 * Identity/resource/provider gate, checked before anything
 * else in probe(): the snapshot is filled from DT/platform
 * descriptors only (no mapping, no IRQ request, no provider
 * enable), then mtk_ccci_diag_gate() compares stage identity
 * (existing compatible), pinned reg/IRQ/sram resources and
 * clock/power-domain provider presence.  A disabled node,
 * a mismatched resource (dpmaif size is unknown, so it can
 * never complete identity today) or the deliberately absent
 * providers in the disabled-only binding
 * (mediatek,mt6899-ccci.yaml) all refuse -ENODEV; even a
 * fully pinned snapshot only reaches DIAG_ONLY_OK and the
 * unconditional final -ENODEV below still refuses to bind.
 * Order guarded by
 * scripts/check-rodin-modem-ccci-probe-gate.py and
 * scripts/check-rodin-modem-ccci-diag-gate.py.
 */
static int mtk_ccci_gate_providers(struct device *dev)
{
	struct platform_device *pdev = to_platform_device(dev);
	enum mtk_ccci_stage stage =
		(enum mtk_ccci_stage)(uintptr_t)
		of_device_get_match_data(dev);
	struct mtk_ccci_diag_snapshot snap = { };
	int cells;
	u32 i;

	snap.stage = (int)stage;
	snap.available = of_device_is_available(dev->of_node);
	snap.compat_ok = (unsigned int)stage < MTK_CCCI_NR_STAGES &&
		of_device_is_compatible(dev->of_node,
					mtk_ccci_stage_compat[stage]);
	snap.clocks_present =
		of_property_present(dev->of_node, "clocks");
	snap.power_domains_present =
		of_property_present(dev->of_node, "power-domains");
	snap.num_res = (u32)pdev->num_resources;
	for (i = 0; i < snap.num_res && i < MTK_CCCI_DIAG_MAX_RES;
	     i++) {
		struct resource *res = &pdev->resource[i];

		snap.res[i].is_mem =
			!!(res->flags & IORESOURCE_MEM);
		snap.res[i].start = res->start;
		snap.res[i].size = resource_size(res);
	}
	/* interrupts = <GIC_SPI spi type> cells; descriptor
	 * read only, the SPI numbers are inventory identity.
	 */
	cells = of_property_count_u32_elems(dev->of_node,
					    "interrupts");
	bool has_interrupts =
		of_property_present(dev->of_node, "interrupts");

	snap.num_irqs = mtk_ccci_diag_num_irqs(has_interrupts, cells);
	/* Whole triplet per IRQ: <type spi trigger>. */
	if (snap.num_irqs >= 1) {
		of_property_read_u32_index(dev->of_node, "interrupts",
					   0, &snap.irq_type[0]);
		of_property_read_u32_index(dev->of_node, "interrupts",
					   1, &snap.irq[0]);
		of_property_read_u32_index(dev->of_node, "interrupts",
					   2, &snap.irq_trigger[0]);
	}
	if (snap.num_irqs >= 2) {
		of_property_read_u32_index(dev->of_node, "interrupts",
					   3, &snap.irq_type[1]);
		of_property_read_u32_index(dev->of_node, "interrupts",
					   4, &snap.irq[1]);
		of_property_read_u32_index(dev->of_node, "interrupts",
					   5, &snap.irq_trigger[1]);
	}
	snap.sram_present =
		of_property_read_u32(dev->of_node,
				     "mediatek,sram-size",
				     &snap.sram_size) == 0;

	if (!snap.available)
		return -ENODEV;
	if (mtk_ccci_diag_gate(&snap) != MTK_CCCI_DIAG_ONLY_OK)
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
