// SPDX-License-Identifier: GPL-2.0
/*
 * MT6899 (rodin) watchdog skeleton -- Linux 7.3, NAO-FLASHABLE,
 * HW=0.  Issue #42: binding, driver and no-surprise-reset policy.
 *
 * Fail-closed by construction: probe() refuses every bind (see
 * mtk-wdt-mt6899-rodin-gate.h).  It maps no MMIO, writes no
 * register, requests no clock or IRQ, registers no watchdog
 * device and exposes no /dev/watchdog, sysfs or ioctl path, so
 * there is no arm, pet, stop, timeout or reset path here at
 * all -- not even a disabled one.  The upstream mtk_wdt object
 * already compile-checks in the mini-build; what was missing in
 * this tree is the MT6899 claim plus the explicit policy, and
 * CONFIG_MEDIATEK_WATCHDOG / CONFIG_WATCHDOG stay off.
 *
 * Why refuse: the binding (mediatek,mt6899-wdt.yaml) describes
 * only compatible/reg/status=disabled at 0x1c00b000 -- no clocks,
 * no interrupts, no timeout.  The bootloader handoff is unknown
 * (it may or may not have armed the WDT), nowayout is undecided
 * and no pet path is proven on 7.3 (docs/swarm/
 * w9-73-watchdog9.md).  Arming on guesses, or importing a
 * timeout from another SoC, is how a board resets with no
 * warning.  The DTS node stays status = "disabled" in both
 * mt6899.dtsi and mt6899-rodin.dts, so this probe does not run
 * on hardware; if the status is ever flipped, the gate turns
 * the drift into -EINVAL instead of a bind.
 *
 * Only the MT6899 compatible is claimed, never the
 * mediatek,mt6589-wdt fallback: that string belongs to the
 * upstream driver, and claiming it here could steal binds from
 * other SoCs.  Removing the refusal needs, together: primary-
 * source clocks/IRQ/timeout, known bootloader handoff, a
 * recorded nowayout decision, a proven pet path, an authorised
 * HW window and Deivison's explicit OK for the hardware step.
 */

#include <linux/err.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_device.h>
#include <linux/platform_device.h>
#include <linux/string.h>

#include "mtk-wdt-mt6899-rodin-gate.h"

/*
 * Property names whose mere presence means wiring or policy was
 * described beyond the binding.  Presence is inspected only;
 * nothing is acquired.  The disabled node carries none of these
 * today, so a future edit trips the gate as -EINVAL drift.
 */
static const char * const mt6899_wdt_wiring_props[] = {
	"interrupts",
	"interrupt-parent",
	"clocks",
	"clock-names",
	"resets",
	"timeout-sec",
	"pretimeout-sec",
	"nowayout",
	"wakeup-source",
	"power-domains",
};

static const struct of_device_id mt6899_wdt_of_match[] = {
	{ .compatible = MT6899_WDT_COMPAT },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6899_wdt_of_match);

static int mt6899_wdt_probe(struct platform_device *pdev)
{
	const struct of_device_id *match =
		of_match_device(mt6899_wdt_of_match, &pdev->dev);
	struct resource *res =
		platform_get_resource(pdev, IORESOURCE_MEM, 0);
	struct mt6899_wdt_gate_data data = {
		.compatible = match ? match->compatible : NULL,
		.reg_base = res ? res->start : 0,
		.reg_size = res ? resource_size(res) : 0,
	};
	struct device_node *child;
	unsigned int i;

	/*
	 * Refusal before touching anything: only DT property
	 * presence, the status string and the (unmapped) reg
	 * resource are inspected, feeding the gate, which has
	 * no success path.  No ioremap, no clock/IRQ request.
	 */
	if (of_property_read_string(pdev->dev.of_node, "status",
				    &data.status))
		data.status = NULL;
	for (i = 0; i < ARRAY_SIZE(mt6899_wdt_wiring_props); i++) {
		if (of_property_present(pdev->dev.of_node,
					mt6899_wdt_wiring_props[i]))
			data.wiring_described = true;
	}
	/* A reboot-mode child would be a reset path: drift. */
	for_each_child_of_node(pdev->dev.of_node, child) {
		if (!strcmp(child->name, "reboot-mode"))
			data.wiring_described = true;
	}

	dev_err(&pdev->dev,
		"MT6899 WDT: never-arm skeleton status=%s wiring=%d\n",
		data.status ? data.status : "(absent)",
		data.wiring_described);
	return mt6899_wdt_probe_gate(&data);
}

static struct platform_driver mt6899_wdt_driver = {
	.probe = mt6899_wdt_probe,
	.driver = {
		.name = "mtk-wdt-mt6899-rodin",
		.of_match_table = mt6899_wdt_of_match,
	},
};
module_platform_driver(mt6899_wdt_driver);

MODULE_DESCRIPTION("MT6899 rodin watchdog fail-closed skeleton (never arm)");
MODULE_LICENSE("GPL");
