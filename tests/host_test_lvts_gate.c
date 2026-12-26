/* SPDX-License-Identifier: GPL-2.0 */
/* Host test: mt6899-lvts-gate.h identity gate (NAO-FLASHABLE). */
#include <assert.h>
#include <errno.h>
#include <stdio.h>

#include "../drivers/thermal/mt6899-lvts-gate.h"

static const struct mt6899_lvts_gate_data good = {
	.compatible = "mediatek,mt6899-lvts",
	.num_reg_windows = 4,
	.num_channels = 29,
	.hw_validated = false,
	.calibration_described = false,
	.providers_described = false,
	.cooling_allowed = false,
};

int main(void)
{
	struct mt6899_lvts_gate_data d;

	/* Exact identity: still inert, never success. */
	assert(mt6899_lvts_identity_gate(&good) == -ENODEV);
	assert(mt6899_lvts_identity_gate(NULL) == -EINVAL);

	d = good; d.compatible = NULL;
	assert(mt6899_lvts_identity_gate(&d) == -EINVAL);
	d = good; d.compatible = "mediatek,mt6897-lvts";
	assert(mt6899_lvts_identity_gate(&d) == -EINVAL);
	d = good; d.num_reg_windows = 3;
	assert(mt6899_lvts_identity_gate(&d) == -EINVAL);
	d = good; d.num_reg_windows = 5;
	assert(mt6899_lvts_identity_gate(&d) == -EINVAL);
	d = good; d.num_channels = 28;
	assert(mt6899_lvts_identity_gate(&d) == -EINVAL);
	d = good; d.num_channels = 30;
	assert(mt6899_lvts_identity_gate(&d) == -EINVAL);
	d = good; d.hw_validated = true;
	assert(mt6899_lvts_identity_gate(&d) == -EINVAL);
	d = good; d.calibration_described = true;
	assert(mt6899_lvts_identity_gate(&d) == -EINVAL);
	d = good; d.providers_described = true;
	assert(mt6899_lvts_identity_gate(&d) == -EINVAL);
	d = good; d.cooling_allowed = true;
	assert(mt6899_lvts_identity_gate(&d) == -EINVAL);

	puts("host_test_lvts_gate: PASS");
	return 0;
}
