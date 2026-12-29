/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Host test: rodin audio clock arithmetic, fail-closed gates.
 * All numbers are synthetic arithmetic vectors, NOT rodin HW
 * rates: the 7.3 tree describes no audio clock provider/rate.
 */
#include <assert.h>
#include <errno.h>
#include <stdio.h>

#include "rodin-audio-clock-arith.h"

static int checks;
#define CHECK(cond) do { checks++; assert(cond); } while (0)

int main(void)
{
	rodin_audio_u64 hz;
	rodin_audio_s64 ppm;
	struct rodin_audio_clock_plan plan = { 0 };
	struct rodin_audio_clock_plan bad = { 0 };

	/* PLL multiply/divide, rounding to nearest, ties up. */
	CHECK(rodin_audio_pll_hz(1000000, 4, 2, &hz) == 0 && hz == 2000000);
	CHECK(rodin_audio_pll_hz(100, 1, 3, &hz) == 0 && hz == 33);
	CHECK(rodin_audio_pll_hz(101, 1, 2, &hz) == 0 && hz == 51); /* tie up */
	CHECK(rodin_audio_pll_hz(99, 1, 2, &hz) == 0 && hz == 50);  /* tie up */
	CHECK(rodin_audio_pll_hz(98, 1, 2, &hz) == 0 && hz == 49);
	CHECK(rodin_audio_pll_hz(0, 1, 1, &hz) == -EINVAL);
	CHECK(rodin_audio_pll_hz(100, 0, 1, &hz) == -EINVAL);
	CHECK(rodin_audio_pll_hz(100, 1, 0, &hz) == -EINVAL);
	CHECK(rodin_audio_pll_hz(100, 1, 1, NULL) == -EINVAL);
	CHECK(rodin_audio_pll_hz(1, 1, 1000, &hz) == -ERANGE); /* -> 0 Hz */
	CHECK(rodin_audio_pll_hz(RODIN_AUDIO_U64_MAX, 2, 1, &hz) == -ERANGE);

	/* BCLK identity + overflow/zero guards. */
	CHECK(rodin_audio_bclk_hz(10000, 2, 16, &hz) == 0 && hz == 320000);
	CHECK(rodin_audio_bclk_hz(10000, 8, 32, &hz) == 0 && hz == 2560000);
	CHECK(rodin_audio_bclk_hz(0, 2, 16, &hz) == -EINVAL);
	CHECK(rodin_audio_bclk_hz(10000, 0, 16, &hz) == -EINVAL);
	CHECK(rodin_audio_bclk_hz(10000, 2, 0, &hz) == -EINVAL);
	CHECK(rodin_audio_bclk_hz(RODIN_AUDIO_U64_MAX / 2, 4, 2, &hz) == -ERANGE);

	/* Signed ppm, truncation toward zero. */
	CHECK(rodin_audio_error_ppm(1000000, 1000000, &ppm) == 0 && ppm == 0);
	CHECK(rodin_audio_error_ppm(1001000, 1000000, &ppm) == 0 && ppm == 1000);
	CHECK(rodin_audio_error_ppm(999000, 1000000, &ppm) == 0 && ppm == -1000);
	CHECK(rodin_audio_error_ppm(1000001, 3000000, &ppm) == 0 && ppm == -666666);
	CHECK(rodin_audio_error_ppm(100, 0, &ppm) == -EINVAL);
	CHECK(rodin_audio_error_ppm(RODIN_AUDIO_U64_MAX, 1, &ppm) == -ERANGE);

	/* Divider search: exact, rounded-but-not-exact, best effort. */
	CHECK(rodin_audio_find_divider(96000000, 1000000, 1024, &plan) == 0);
	CHECK(plan.divider == 96 && plan.actual_hz == 1000000);
	CHECK(plan.exact && plan.error_ppm == 0);
	CHECK(rodin_audio_find_divider(100, 33, 16, &plan) == 0);
	CHECK(plan.divider == 3 && plan.actual_hz == 33 && !plan.exact);
	CHECK(rodin_audio_find_divider(1000000, 300000, 16, &plan) == 0);
	CHECK(plan.divider == 3 && plan.actual_hz == 333333);
	CHECK(plan.error_ppm == 111110 && !plan.exact);
	CHECK(rodin_audio_find_divider(1000000, 999999, 1, &plan) == 0);
	CHECK(plan.divider == 1 && plan.error_ppm == 1);
	CHECK(rodin_audio_find_divider(0, 100, 16, &plan) == -EINVAL);
	CHECK(rodin_audio_find_divider(100, 0, 16, &plan) == -EINVAL);
	CHECK(rodin_audio_find_divider(100, 10, 0, &plan) == -EINVAL);
	CHECK(rodin_audio_find_divider(100, 10,
				       RODIN_AUDIO_MAX_DIVIDER + 1,
				       &plan) == -EINVAL);
	CHECK(rodin_audio_find_divider(100, 10, 16, NULL) == -EINVAL);
	CHECK(rodin_audio_find_divider(1, 1000000, 16, &plan) == 0);
	CHECK(plan.divider == 1 && plan.actual_hz == 1 && !plan.exact);

	/* Fail-closed: valid arithmetic never authorises playback. */
	CHECK(rodin_audio_find_divider(96000000, 1000000, 1024, &plan) == 0);
	CHECK(rodin_audio_clock_playback_gate(&plan) == -EPERM);
	CHECK(rodin_audio_clock_playback_gate(NULL) == -EPERM);
	CHECK(rodin_audio_clock_playback_gate(&bad) == -EPERM);
	CHECK(rodin_audio_clock_enable_gate(&plan) == -EOPNOTSUPP);
	CHECK(rodin_audio_clock_enable_gate(&bad) == -EINVAL);
	CHECK(rodin_audio_clock_enable_gate(NULL) == -EINVAL);

	printf("host_test_rodin_audio_clock_arith OK: %d checks "
	       "playback=-EPERM enable=-EOPNOTSUPP\n", checks);
	return 0;
}
