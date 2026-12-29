/* SPDX-License-Identifier: GPL-2.0 */
/* Host test: LVTS arming gate + saturating conversion. HW=0.
 * Synthetic coefficients only; none is proven for MT6899. */
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>

#include "mt6899-lvts-arm.h"

static int failures;

#define CHECK(cond) do { \
	if (!(cond)) { \
		printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #cond); \
		failures++; \
	} \
} while (0)

int main(void)
{
	/* mC = -1000 + 3*raw/2, raw domain 10..1000. */
	const struct mt6899_lvts_arm_coef coef = {
		.slope_num = 3, .slope_den = 2, .offset_mc = -1000,
		.raw_min = 10, .raw_max = 1000,
	};
	struct mt6899_lvts_arm_coef bad;
	int32_t out;
	bool sat;
	int ret;

	/* Exact inside bounds: raw=100 -> -850, not saturated. */
	out = 777; sat = true;
	ret = mt6899_lvts_convert_sat_mc(&coef, 100, -5000, 5000,
					 &out, &sat);
	CHECK(ret == 0 && out == -850 && !sat);
	/* Exactly at bound is exact, not saturation. */
	ret = mt6899_lvts_convert_sat_mc(&coef, 100, -850, 5000,
					 &out, &sat);
	CHECK(ret == 0 && out == -850 && !sat);
	/* Saturate high: raw=1000 -> 500 exactly? -1000+1500=500;
	 * bound 400 clamps and flags. */
	out = 777; sat = false;
	ret = mt6899_lvts_convert_sat_mc(&coef, 1000, -5000, 400,
					 &out, &sat);
	CHECK(ret == 0 && out == 400 && sat);
	/* Saturate low: raw=10 -> -985; bound -900 clamps/flags. */
	out = 777; sat = false;
	ret = mt6899_lvts_convert_sat_mc(&coef, 10, -900, 5000,
					 &out, &sat);
	CHECK(ret == 0 && out == -900 && sat);
	/* Negative slope saturates the other way. */
	bad = coef; bad.slope_num = -3; bad.offset_mc = 1000;
	out = 777; sat = false;
	ret = mt6899_lvts_convert_sat_mc(&bad, 1000, -400, 5000,
					 &out, &sat);
	CHECK(ret == 0 && out == -400 && sat);
	/* Raw out of domain: -ERANGE, outputs untouched. */
	out = 777; sat = true;
	ret = mt6899_lvts_convert_sat_mc(&coef, 9, -5000, 5000,
					 &out, &sat);
	CHECK(ret == -ERANGE && out == 777 && sat);
	ret = mt6899_lvts_convert_sat_mc(&coef, 1001, -5000, 5000,
					 &out, &sat);
	CHECK(ret == -ERANGE && out == 777 && sat);
	/* Malformed coefficients/bounds: -EINVAL, untouched. */
	bad = coef; bad.slope_den = 0;
	CHECK(mt6899_lvts_convert_sat_mc(&bad, 100, -5, 5,
					 &out, &sat) == -EINVAL);
	bad = coef; bad.slope_num = 0;
	CHECK(mt6899_lvts_convert_sat_mc(&bad, 100, -5, 5,
					 &out, &sat) == -EINVAL);
	bad = coef; bad.raw_min = 0; bad.raw_max = 0xffffffffU;
	CHECK(mt6899_lvts_convert_sat_mc(&bad, 100, -5000, 5000,
					 &out, &sat) == -EINVAL);
	bad = coef; bad.slope_num = 1; bad.slope_den = 0xffffffffU;
	CHECK(mt6899_lvts_convert_sat_mc(&bad, 100, -5000, 5000,
					 &out, &sat) == -EINVAL);
	CHECK(mt6899_lvts_convert_sat_mc(&coef, 100, 5000, 5000,
					 &out, &sat) == -EINVAL);
	CHECK(mt6899_lvts_convert_sat_mc(&coef, 100, 6000, 5000,
					 &out, &sat) == -EINVAL);
	CHECK(mt6899_lvts_convert_sat_mc(NULL, 100, -5, 5,
					 &out, &sat) == -EINVAL);
	CHECK(mt6899_lvts_convert_sat_mc(&coef, 100, -5, 5,
					 NULL, &sat) == -EINVAL);
	CHECK(mt6899_lvts_convert_sat_mc(&coef, 100, -5, 5,
					 &out, NULL) == -EINVAL);
	CHECK(out == 777);

	/* Arming: no calibration => -EOPNOTSUPP, nothing armed,
	 * preset-true state cleared. */
	{
		struct mt6899_lvts_arm_request req = {
			.calibration_proven = false,
			.hw_validated = false,
			.cooling_requested = true,
			.channel = 0, .trip_mc = 119000,
			.hysteresis_mc = 2000,
		};
		struct mt6899_lvts_arm_state st = { true, true };

		ret = mt6899_lvts_arm_gate(&req, &st);
		CHECK(ret == -EOPNOTSUPP);
		CHECK(!st.trip_armed && !st.cooling_armed);
		/* Claimed proven calibration/HW still refuses. */
		req.calibration_proven = true;
		req.hw_validated = true;
		st.trip_armed = true; st.cooling_armed = true;
		ret = mt6899_lvts_arm_gate(&req, &st);
		CHECK(ret == -EOPNOTSUPP);
		CHECK(!st.trip_armed && !st.cooling_armed);
		/* Channel 29 aliases nothing; negative hysteresis. */
		req.channel = 29;
		CHECK(mt6899_lvts_arm_gate(&req, &st) == -EINVAL);
		CHECK(!st.trip_armed && !st.cooling_armed);
		req.channel = 28; req.hysteresis_mc = -1;
		CHECK(mt6899_lvts_arm_gate(&req, &st) == -EINVAL);
		/* Non-positive trip / hysteresis >= trip: clear
		 * point at/below 0 mC, malformed, state cleared. */
		req.hysteresis_mc = 2000; req.trip_mc = 0;
		st.trip_armed = true; st.cooling_armed = true;
		CHECK(mt6899_lvts_arm_gate(&req, &st) == -EINVAL);
		CHECK(!st.trip_armed && !st.cooling_armed);
		req.trip_mc = -119000;
		CHECK(mt6899_lvts_arm_gate(&req, &st) == -EINVAL);
		req.trip_mc = 119000; req.hysteresis_mc = 119000;
		CHECK(mt6899_lvts_arm_gate(&req, &st) == -EINVAL);
		req.hysteresis_mc = 119001;
		CHECK(mt6899_lvts_arm_gate(&req, &st) == -EINVAL);
		/* Boundary hysteresis == trip - 1 is well-formed:
		 * still refused, as -EOPNOTSUPP not -EINVAL. */
		req.hysteresis_mc = 118999;
		CHECK(mt6899_lvts_arm_gate(&req, &st) == -EOPNOTSUPP);
		CHECK(mt6899_lvts_arm_gate(NULL, &st) == -EINVAL);
		CHECK(mt6899_lvts_arm_gate(&req, NULL) == -EINVAL);
	}

	if (failures) {
		printf("LVTS-ARM HOST FAIL %d\n", failures);
		return 1;
	}
	printf("LVTS-ARM HOST PASS\n");
	return 0;
}
