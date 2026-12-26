/* SPDX-License-Identifier: GPL-2.0 */
/* Host proof for charger-mt6375.h guard: always -ENODEV.
 *
 * Explicit checks, not assert(): assert() compiles away under
 * -DNDEBUG and would make this proof pass vacuously.
 */
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "../drivers/power/supply/charger-mt6375.h"

static int failures;

#define CHECK(cond)							\
	do {								\
		if (!(cond)) {						\
			fprintf(stderr, "FAIL %s:%d: %s\n",		\
				__FILE__, __LINE__, #cond);		\
			failures++;					\
		}							\
	} while (0)

int main(void)
{
	struct mt6375_charger_data flipped = mt6375_chg_data;

	CHECK(strcmp(mt6375_chg_data.compatible,
		     "mediatek,mt6375-chg") == 0);
	CHECK(mt6375_chg_data.parent_i2c_addr == 0x34);
	CHECK(mt6375_chg_data.hw_validated == false);
	CHECK(mt6375_chg_data.actuation_allowed == false);

	/* Real data and NULL data refuse. */
	CHECK(mt6375_charger_probe_guard(&mt6375_chg_data) == -ENODEV);
	CHECK(mt6375_charger_probe_guard(NULL) == -ENODEV);

	/* Each gate flipped alone still refuses... */
	flipped = mt6375_chg_data;
	flipped.hw_validated = true;
	CHECK(mt6375_charger_probe_guard(&flipped) == -ENODEV);
	flipped = mt6375_chg_data;
	flipped.actuation_allowed = true;
	CHECK(mt6375_charger_probe_guard(&flipped) == -ENODEV);

	/* ...and both flipped together hit the unconditional refusal. */
	flipped.hw_validated = true;
	CHECK(mt6375_charger_probe_guard(&flipped) == -ENODEV);

	if (failures)
		return 1;
	puts("PASS host_test charger-mt6375 guard -ENODEV");
	return 0;
}
