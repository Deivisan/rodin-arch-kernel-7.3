/* SPDX-License-Identifier: GPL-2.0-only */
/* Host/aarch64 compile+shape test for mt6899-pm-domains.h (stubs). */
#include <stdio.h>
#include <string.h>
#include "mt6899-pm-domains.h"

static int fails;
#define CHECK(c) do { if (!(c)) { printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #c); fails++; } } while (0)

int main(void)
{
	static const int hfrp_holes[] = { 0, 1, 5, 6, 7, 8, 9, 18 };
	size_t i;
	int named = 0, hwv_named = 0;

	CHECK(MT6899_SCPSYS_ENABLE_ALLOWED == 0);
	CHECK(MT6899_BP_PORTED_STEPS == 62 && MT6899_BP_VENDOR_STEPS == 62);
	CHECK(MT6899_BP_LOWERED_STEPS == 0);
	CHECK(mt6899_scpsys_data.num_domains == 7);
	CHECK(mt6899_hfrpsys_data.num_domains == 25);
	CHECK(mt6899_hfrpsys_hwv_data.num_hwv_domains == 19);
	for (i = 0; i < ARRAY_SIZE(scpsys_domain_data_mt6899); i++) {
		const struct scpsys_domain_data *d = &scpsys_domain_data_mt6899[i];
		CHECK(d->name && d->sta_mask == BIT(30) && d->sta2nd_mask == BIT(31));
		CHECK(d->pwr_sta_offs == d->ctl_offs && d->pwr_sta2nd_offs == d->ctl_offs);
		CHECK((d->ctl_offs & 3) == 0);
	}
	for (i = 0; i < ARRAY_SIZE(hfrpsys_domain_data_mt6899); i++) {
		const struct scpsys_domain_data *d = &hfrpsys_domain_data_mt6899[i];
		if (d->name) {
			named++;
			CHECK(d->sta_mask == BIT(30) && d->pwr_sta_offs == d->ctl_offs);
		} else {
			CHECK(d->sta_mask == 0 && d->ctl_offs == 0);
		}
	}
	CHECK(named == 17);
	for (i = 0; i < ARRAY_SIZE(hfrp_holes); i++)
		CHECK(hfrpsys_domain_data_mt6899[hfrp_holes[i]].name == NULL);
	/* mm-infra (0): hole in both tables, never invented */
	CHECK(hfrpsys_hwv_domain_data_mt6899[0].name == NULL);
	for (i = 0; i < ARRAY_SIZE(hfrpsys_hwv_domain_data_mt6899); i++) {
		const struct scpsys_hwv_domain_data *d =
			&hfrpsys_hwv_domain_data_mt6899[i];
		if (!d->name)
			continue;
		hwv_named++;
		CHECK(d->set == 0x198 && d->clr == 0x19c && d->done == 0x141c);
		CHECK(d->en == 0x1410 && d->set_sta == 0x146c && d->clr_sta == 0x1470);
		CHECK(d->setclr_bit != 2); /* shift 2 unassigned, not mm-infra */
	}
	CHECK(hwv_named == 7);
	CHECK(strcmp(scpsys_domain_data_mt6899[MT6899_POWER_DOMAIN_MD].name, "md") == 0);
	CHECK(scpsys_domain_data_mt6899[MT6899_POWER_DOMAIN_MD].ctl_offs == 0xE00);
	CHECK(hfrpsys_domain_data_mt6899[MT6899_POWER_DOMAIN_CSI_RX].ctl_offs == 0xEB4);
	CHECK(hfrpsys_hwv_domain_data_mt6899[MT6899_POWER_DOMAIN_DIS1_SHUTDOWN].setclr_bit == 7);

	printf(fails ? "host_test FAIL %d\n" : "host_test PASS spm=7 hfrp=17+8holes hwv=7/19 enable=0\n", fails);
	return fails != 0;
}
