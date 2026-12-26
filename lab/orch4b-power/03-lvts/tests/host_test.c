/* SPDX-License-Identifier: GPL-2.0 */
/* Host proof for mt6899-lvts.h guard: always -ENODEV. */
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "../drivers/thermal/mt6899-lvts.h"

int main(void)
{
	struct mt6899_lvts_data flipped = mt6899_lvts_data;
	struct mt6899_lvts_dt_presence none = { false, false, false, false };
	struct mt6899_lvts_dt_presence full = { true, true, true, true };

	assert(strcmp(mt6899_lvts_data.compatible,
		      "mediatek,mt6899-lvts") == 0);
	assert(mt6899_lvts_data.num_reg_windows == 4);
	assert(mt6899_lvts_data.num_channels == 29);
	assert(mt6899_lvts_data.hw_validated == false);
	assert(mt6899_lvts_data.calibration_described == false);
	assert(mt6899_lvts_data.providers_described == false);
	assert(mt6899_lvts_data.cooling_allowed == false);

	/* Real data, NULLs, full DT presence: all refuse. */
	assert(mt6899_lvts_probe_guard(&mt6899_lvts_data, &none) == -ENODEV);
	assert(mt6899_lvts_probe_guard(&mt6899_lvts_data, &full) == -ENODEV);
	assert(mt6899_lvts_probe_guard(NULL, &full) == -ENODEV);
	assert(mt6899_lvts_probe_guard(&mt6899_lvts_data, NULL) == -ENODEV);

	/* Even with every gate flipped, still refuse. */
	flipped.hw_validated = true;
	flipped.calibration_described = true;
	flipped.providers_described = true;
	assert(mt6899_lvts_probe_guard(&flipped, &full) == -ENODEV);
	flipped.cooling_allowed = true;
	assert(mt6899_lvts_probe_guard(&flipped, &full) == -ENODEV);

	puts("PASS host_test mt6899-lvts guard -ENODEV");
	return 0;
}
