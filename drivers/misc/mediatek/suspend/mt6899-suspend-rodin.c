// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 (rodin) system-suspend skeleton -- Linux 7.3.
 *
 * NAO-FLASHABLE, HW=0, fail-closed by construction.  There is no
 * measured suspend/cpuidle path on rodin yet: CONFIG_SUSPEND,
 * CONFIG_PM_SLEEP, CONFIG_CPU_IDLE and CONFIG_ARM_PSCI_CPUIDLE are
 * all off in rodin_defconfig and in rodin-73-power-failclosed.config,
 * and every state under idle-states in mt6899.dtsi (cpuoff, clusteroff,
 * mcusysoff, system-vcore, s2idle) is status = "disabled".  The
 * arm,psci-suspend-param values below are vendor data mirrored from
 * that DTS block; they have never been exercised on hardware.
 *
 * This skeleton therefore refuses to do anything: probe() returns
 * -EOPNOTSUPP, the platform suspend ops are never registered (no
 * suspend_set_ops()), no cpuidle driver is registered, and no PSCI
 * CPU_SUSPEND is ever issued.  The "mediatek,mt6899-suspend" DTS
 * node in mt6899.dtsi is status = "disabled" (binding
 * power/mediatek,mt6899-suspend.yaml pins that const), so
 * probe() cannot bind today; if the node is ever enabled,
 * probe() still refuses until the flip conditions below.
 *
 * Flip conditions (all of them, together): SPM/SPM-fw and SCP power
 * sequencing ported and measured, wakeup sources (EINT/RTC/modem)
 * proven, idle-states re-enabled state by state with measured
 * entry/exit latency, CONFIG_SUSPEND/CPU_IDLE enabled in the
 * defconfig, and explicit OK from Deivison for any hardware step.
 * cpuidle idle-states are NOT system suspend: do not credit this
 * file, or the cpuidle binding, as a suspend implementation.
 */

#include <linux/errno.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/string.h>
#include <linux/suspend.h>
#include <linux/types.h>

#include "mt6899-suspend-gate.h"

#ifdef __KERNEL__
/* Gate state domain mirrors enum suspend_state; drift breaks. */
static_assert(MT6899_SUSPEND_ON == PM_SUSPEND_ON);
static_assert(MT6899_SUSPEND_FREEZE == PM_SUSPEND_TO_IDLE);
static_assert(MT6899_SUSPEND_STANDBY == PM_SUSPEND_STANDBY);
static_assert(MT6899_SUSPEND_MEM == PM_SUSPEND_MEM);
#endif

/*
 * Vendor arm,psci-suspend-param values, mirrored 1:1 from the
 * disabled idle-states block in arch/arm64/boot/dts/mediatek/
 * mt6899.dtsi.  Data only: nothing here issues these params.
 * scripts/check-rodin-suspend-driver.py pins table == DTS.
 */
struct mt6899_idle_state_param {
	const char *name;
	u32 psci_suspend_param;
};

static const struct mt6899_idle_state_param mt6899_idle_params[] = {
	{ "cpuoff-l",     0x00010000 },
	{ "cpuoff-m",     0x00010000 },
	{ "cpuoff-b",     0x00010000 },
	{ "clusteroff-l", 0x01010001 },
	{ "clusteroff-m", 0x01010001 },
	{ "clusteroff-b", 0x01010001 },
	{ "mcusysoff-l",  0x02010007 },
	{ "mcusysoff-m",  0x02010007 },
	{ "mcusysoff-b",  0x02010007 },
	{ "system-vcore", 0x020100ff },
	{ "s2idle",       0x020180ff },
};

/*
 * Suspend ops exist only so the eventual port has a typed home.
 * They are never registered: .valid rejects every state and
 * .begin/.prepare/.enter all refuse, so even a stray registration
 * aborts at the earliest gate, before devices are suspended.
 *
 * Resume policy is fail-closed by absence: no .wake/.finish/.end/
 * .recover/.prepare_late/.suspend_again callback exists, because
 * there is no measured resume path to run -- a partial resume
 * callback would fake one.  Likewise no wakeup source is ever
 * registered or armed here (no wakeup-source, EINT/RTC/modem
 * wakeup routing is proven), so nothing can wake a suspend that
 * must never happen.  scripts/check-rodin-suspend-resume-policy.py
 * pins this exact ops field set and the absence of wakeup /
 * pm-notifier / cpuidle-registration actuation in this file.
 */
static int mt6899_suspend_valid(suspend_state_t state)
{
	return mt6899_suspend_gate_valid(state);
}

static int mt6899_suspend_begin(suspend_state_t state)
{
	return mt6899_suspend_gate_begin(state);
}

static int mt6899_suspend_prepare(void)
{
	return mt6899_suspend_gate_prepare();
}

static int mt6899_suspend_enter(suspend_state_t state)
{
	return mt6899_suspend_gate_enter(state);
}

static const struct platform_suspend_ops mt6899_suspend_ops __maybe_unused = {
	.valid = mt6899_suspend_valid,
	.begin = mt6899_suspend_begin,
	.prepare = mt6899_suspend_prepare,
	.enter = mt6899_suspend_enter,
};

/*
 * Properties the pinned binding forbids (unevaluatedProperties:
 * false). Presence of any of them means an invented SPM window,
 * wakeup routing or power sequencing description: refuse with
 * -EINVAL via the gate instead of silently ignoring it and
 * faking support. Read-only OF inspection only: no iomap, no
 * clock/irq/regulator acquisition, no wakeup arming.
 */
static const char * const mt6899_suspend_forbidden_props[] = {
	"reg", "interrupts", "clocks", "wakeup-source",
	"power-domains", "resets", "dmas", "iommus", "phys",
};

static unsigned int mt6899_suspend_dt_shape(struct device_node *np)
{
	const char *status = NULL;
	unsigned int shape = 0;
	unsigned int i;

	if (!np)
		return MT6899_SUSPEND_DT_FORBIDDEN_PROP;
	if (of_property_read_string(np, "status", &status) ||
	    strcmp(status, "disabled"))
		shape |= MT6899_SUSPEND_DT_STATUS_NOT_DISABLED;
	if (of_property_count_strings(np, "compatible") != 1)
		shape |= MT6899_SUSPEND_DT_EXTRA_COMPATIBLE;
	if (of_get_child_count(np))
		shape |= MT6899_SUSPEND_DT_CHILD_NODE;
	for (i = 0; i < ARRAY_SIZE(mt6899_suspend_forbidden_props); i++)
		if (of_property_present(np,
					mt6899_suspend_forbidden_props[i]))
			shape |= MT6899_SUSPEND_DT_FORBIDDEN_PROP;
	return shape;
}

static int mt6899_suspend_probe(struct platform_device *pdev)
{
	unsigned int shape = mt6899_suspend_dt_shape(pdev->dev.of_node);

	dev_err(&pdev->dev,
		"mt6899 suspend: %zu params, dt_shape=0x%x, "
		"no SPM/SCP/wakeup; refusing to bind\n",
		ARRAY_SIZE(mt6899_idle_params), shape);
	return mt6899_suspend_gate_probe(shape);
}

static const struct of_device_id mt6899_suspend_of_match[] = {
	{ .compatible = "mediatek,mt6899-suspend" },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6899_suspend_of_match);

static struct platform_driver mt6899_suspend_driver = {
	.probe = mt6899_suspend_probe,
	.driver = {
		.name = "mt6899-suspend-rodin",
		.of_match_table = mt6899_suspend_of_match,
	},
};
module_platform_driver(mt6899_suspend_driver);

MODULE_DESCRIPTION("MediaTek MT6899 rodin suspend skeleton (fail-closed)");
MODULE_LICENSE("GPL");
