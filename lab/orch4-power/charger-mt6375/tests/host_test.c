/* SPDX-License-Identifier: GPL-2.0 */
/* Host proof for charger-mt6375.h guard: always -ENODEV. */
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "../drivers/power/supply/charger-mt6375.h"

int main(void)
{
	struct mt6375_charger_data flipped = mt6375_chg_data;

	assert(strcmp(mt6375_chg_data.compatible,
		      "mediatek,mt6375-chg") == 0);
	assert(mt6375_chg_data.parent_i2c_addr == 0x34);
	assert(mt6375_chg_data.hw_validated == false);
	assert(mt6375_chg_data.actuation_allowed == false);

	/* Real data, NULL data, and even gate-flipped data refuse. */
	assert(mt6375_charger_probe_guard(&mt6375_chg_data) == -ENODEV);
	assert(mt6375_charger_probe_guard(NULL) == -ENODEV);
	flipped.hw_validated = true;
	assert(mt6375_charger_probe_guard(&flipped) == -ENODEV);
	flipped.actuation_allowed = true;
	assert(mt6375_charger_probe_guard(&flipped) == -ENODEV);

	puts("PASS host_test charger-mt6375 guard -ENODEV");
	return 0;
}
