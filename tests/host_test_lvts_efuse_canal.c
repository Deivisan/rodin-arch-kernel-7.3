/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Host proof: MT6899 LVTS efuse/channel gates (rodin, 7.3).
 * NAO-FLASHABLE, HW=0.  No gate has a success path: in-range
 * channel / exact efuse names are still -ENODEV (inert, no
 * calibration or register map proven); anything else -EINVAL.
 */
#include <assert.h>
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>

#include "../drivers/thermal/mt6899-lvts.h"

int main(void)
{
	struct mt6899_lvts_data mutated = mt6899_lvts_data;
	const char *exact[MT6899_LVTS_NUM_EFUSE_CELLS];
	const char *partial[8];
	const char *reordered[MT6899_LVTS_NUM_EFUSE_CELLS];
	const char *dup[MT6899_LVTS_NUM_EFUSE_CELLS];
	const char *with_null[MT6899_LVTS_NUM_EFUSE_CELLS];
	unsigned int ch;
	int i;

	for (i = 0; i < (int)MT6899_LVTS_NUM_EFUSE_CELLS; i++) {
		exact[i] = mt6899_lvts_efuse_cell_names[i];
		reordered[i] = exact[i];
		dup[i] = exact[i];
		with_null[i] = exact[i];
		if (i < 8)
			partial[i] = exact[i];
	}
	reordered[0] = exact[1];
	reordered[1] = exact[0];
	dup[8] = exact[0];
	with_null[4] = NULL;

	/* Data still fail-closed, counts exact. */
	assert(mt6899_lvts_data.num_channels == 29);
	assert(mt6899_lvts_data.num_reg_windows == 4);
	assert(!mt6899_lvts_data.hw_validated);
	assert(!mt6899_lvts_data.calibration_described);
	assert(!mt6899_lvts_data.providers_described);
	assert(!mt6899_lvts_data.cooling_allowed);
	assert(strcmp(mt6899_lvts_efuse_cell_names[0],
		      "lvts_e_data1") == 0);
	assert(strcmp(mt6899_lvts_efuse_cell_names[8],
		      "lvts_e_data9") == 0);

	/* Every described channel is inert, never a reading. */
	for (ch = 0; ch < MT6899_LVTS_NUM_CHANNELS; ch++)
		assert(mt6899_lvts_channel_gate(&mt6899_lvts_data,
						ch) == -ENODEV);
	/* Out of range must not alias a real sensor. */
	assert(mt6899_lvts_channel_gate(&mt6899_lvts_data, 29) ==
	       -EINVAL);
	assert(mt6899_lvts_channel_gate(&mt6899_lvts_data, 30) ==
	       -EINVAL);
	assert(mt6899_lvts_channel_gate(&mt6899_lvts_data,
					UINT_MAX) == -EINVAL);
	assert(mt6899_lvts_channel_gate(NULL, 0) == -EINVAL);
	mutated.num_channels = 28;
	assert(mt6899_lvts_channel_gate(&mutated, 0) == -EINVAL);
	mutated.num_channels = 30;
	assert(mt6899_lvts_channel_gate(&mutated, 0) == -EINVAL);

	/* Exact names still prove no calibration: -ENODEV. */
	assert(mt6899_lvts_efuse_names_gate(exact, 9) == -ENODEV);
	/* Partial, extra, reordered, duplicated, NULL: -EINVAL. */
	assert(mt6899_lvts_efuse_names_gate(partial, 8) == -EINVAL);
	assert(mt6899_lvts_efuse_names_gate(exact, 10) == -EINVAL);
	assert(mt6899_lvts_efuse_names_gate(exact, 0) == -EINVAL);
	assert(mt6899_lvts_efuse_names_gate(NULL, 9) == -EINVAL);
	assert(mt6899_lvts_efuse_names_gate(reordered, 9) == -EINVAL);
	assert(mt6899_lvts_efuse_names_gate(dup, 9) == -EINVAL);
	assert(mt6899_lvts_efuse_names_gate(with_null, 9) == -EINVAL);

	puts("PASS host_test lvts efuse/canal gates (sem sucesso)");
	return 0;
}
