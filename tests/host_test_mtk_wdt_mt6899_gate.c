/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Host test: mtk-wdt-mt6899-rodin-gate.h fail-closed gate.
 * NAO-FLASHABLE, HW=0: every op (arm/pet/stop/timeout/
 * pretimeout/nowayout/reset/register/unknown) refuses with
 * -EPERM, the exact disabled identity refuses probe with
 * -ENODEV, any DT drift is -EINVAL, and all three compile-time
 * locks stay 0 (flipping one #errors the build).
 */
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "../drivers/watchdog/mtk-wdt-mt6899-rodin-gate.h"

static struct mt6899_wdt_gate_data exact(void)
{
	struct mt6899_wdt_gate_data d = {
		.compatible = MT6899_WDT_COMPAT,
		.status = "disabled",
		.reg_base = MT6899_WDT_REG_BASE,
		.reg_size = MT6899_WDT_REG_SIZE,
	};

	return d;
}

int main(void)
{
	struct mt6899_wdt_gate_data d;
	enum mt6899_wdt_op op;

	assert(MT6899_WDT_ARM_ENABLED == 0);
	assert(MT6899_WDT_RESET_ENABLED == 0);
	assert(MT6899_WDT_NOWAYOUT_DECIDED == 0);

	/* No op succeeds, ever -- not even stop/disarm. */
	for (op = MT6899_WDT_OP_ARM; op <= MT6899_WDT_OP_UNKNOWN; op++)
		assert(mt6899_wdt_gate_check(op) == -EPERM);
	assert(mt6899_wdt_gate_check((enum mt6899_wdt_op)99) == -EPERM);
	assert(mt6899_wdt_gate_check((enum mt6899_wdt_op)-1) == -EPERM);

	/* Exact disabled identity: honest refusal, never a bind. */
	d = exact();
	assert(mt6899_wdt_probe_gate(&d) == -ENODEV);

	/* Drift is -EINVAL, distinguishable from the refusal. */
	assert(mt6899_wdt_probe_gate(NULL) == -EINVAL);
	d = exact(); d.compatible = NULL;
	assert(mt6899_wdt_probe_gate(&d) == -EINVAL);
	d = exact(); d.compatible = "mediatek,mt6589-wdt";
	assert(mt6899_wdt_probe_gate(&d) == -EINVAL);
	d = exact(); d.status = NULL;
	assert(mt6899_wdt_probe_gate(&d) == -EINVAL);
	d = exact(); d.status = "okay";
	assert(mt6899_wdt_probe_gate(&d) == -EINVAL);
	d = exact(); d.reg_base = 0x1c00c000ULL;
	assert(mt6899_wdt_probe_gate(&d) == -EINVAL);
	d = exact(); d.reg_size = 0x1000ULL;
	assert(mt6899_wdt_probe_gate(&d) == -EINVAL);
	d = exact(); d.wiring_described = true;
	assert(mt6899_wdt_probe_gate(&d) == -EINVAL);
	d = exact(); d.hw_validated = true;
	assert(mt6899_wdt_probe_gate(&d) == -EINVAL);
	d = exact(); d.handoff_known = true;
	assert(mt6899_wdt_probe_gate(&d) == -EINVAL);

	puts("host_test_mtk_wdt_mt6899_gate: PASS");
	return 0;
}
