/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 LVTS (rodin) -- trip/cooling arming gate
 * and saturating conversion, fail-closed.
 *
 * NAO-FLASHABLE, HW=0, node and all 29 thermal zones
 * disabled, no cell credited.
 *
 * Why this exists on top of mt6899-lvts-calib.h/-convert.h:
 * those gates stop a temperature from being *reported*, but
 * nothing named the actuation side.  A thermal zone whose
 * trip is armed against an uncalibrated (or absent) sensor
 * is not thermal protection, it is a trip that either never
 * fires or fires on a fabricated number; a cooling device
 * bound to it inherits the lie.  LVTS without proven
 * calibration therefore means, explicitly, NO thermal
 * protection from this sensor -- and this header makes
 * arming refuse with -EOPNOTSUPP instead of letting a
 * future caller treat "zone registered" as "protected".
 *
 * Arming contract (mt6899_lvts_arm_gate):
 *   -EINVAL:     NULL request/state, channel >= 29 (the
 *                described zones are 0..28), negative
 *                hysteresis, a non-positive trip, or
 *                hysteresis >= trip (the clear point,
 *                trip - hysteresis, would be at or below
 *                0 mC: a latched trip that cannot clear
 *                above freezing, not the described
 *                119000/2000 mC zones).
 *   -EOPNOTSUPP: everything else, in particular when
 *                calibration is not proven.  Even a caller
 *                claiming proven calibration + HW validation
 *                is refused: no register map, coefficient
 *                layout or HW read is proven in this tree,
 *                and cooling actuation was never authorised.
 * There is no success return and no trip-evaluation
 * function: evaluating a trip needs a real temperature,
 * which does not exist.  On every path with a non-NULL
 * state, trip_armed and cooling_armed are forced false, so
 * a state preset true by a buggy caller is cleared, never
 * honoured.
 *
 * Saturating conversion (mt6899_lvts_convert_sat_mc) is
 * pure arithmetic for a future reviewed caller, in the
 * same rational-slope shape as mt6899-lvts-convert.h.  It
 * contains no coefficient instance and invents none.
 * Unlike the exact converter, which returns -ERANGE when
 * the result leaves s32, this one saturates to
 * caller-supplied [min_mc, max_mc] bounds and reports the
 * saturation through a mandatory flag, so a clamped value
 * can never masquerade as an exact reading.  Raw outside
 * the proven raw domain is still -ERANGE with outputs
 * untouched: saturating an out-of-domain raw would hide a
 * broken sensor behind a plausible temperature.  Giving
 * either function a success path into a real zone requires
 * HW proof and Deivison's explicit OK.
 */
#ifndef MT6899_LVTS_ARM_H
#define MT6899_LVTS_ARM_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
typedef s32 mt6899_lvts_arm_s32;
typedef s64 mt6899_lvts_arm_s64;
typedef u32 mt6899_lvts_arm_u32;
#else
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
/* Tipos kernel no host (s32/s64/u32: 4/8/4 bytes). */
typedef int s32;
typedef long long s64;
typedef unsigned int u32;
typedef s32 mt6899_lvts_arm_s32;
typedef s64 mt6899_lvts_arm_s64;
typedef u32 mt6899_lvts_arm_u32;
#endif

/* Described thermal-zone channels: 0..28, no more. */
#define MT6899_LVTS_ARM_NUM_CHANNELS 29U

struct mt6899_lvts_arm_request {
	/* Caller claim; unproven in this tree, never enough. */
	bool calibration_proven;
	bool hw_validated;
	bool cooling_requested;
	unsigned int channel;
	mt6899_lvts_arm_s32 trip_mc;
	mt6899_lvts_arm_s32 hysteresis_mc;
};

struct mt6899_lvts_arm_state {
	bool trip_armed;
	bool cooling_armed;
};

static inline int
mt6899_lvts_arm_gate(const struct mt6899_lvts_arm_request *req,
		     struct mt6899_lvts_arm_state *state)
{
	if (state) {
		state->trip_armed = false;
		state->cooling_armed = false;
	}
	if (!req || !state)
		return -EINVAL;
	if (req->channel >= MT6899_LVTS_ARM_NUM_CHANNELS)
		return -EINVAL;
	if (req->hysteresis_mc < 0)
		return -EINVAL;
	/*
	 * Compare, never subtract: no overflow at s32 extremes.
	 * hysteresis == trip - 1 is the last well-formed pair
	 * (clear point 1 mC); it still ends at -EOPNOTSUPP.
	 */
	if (req->trip_mc <= 0 ||
	    req->hysteresis_mc >= req->trip_mc)
		return -EINVAL;
	if (!req->calibration_proven)
		return -EOPNOTSUPP;
	/*
	 * Calibration claimed proven is still not protection:
	 * layout/conversion/HW validation do not exist and
	 * cooling was never authorised.  Refuse to arm.
	 */
	return -EOPNOTSUPP;
}

/*
 * Caller-supplied proven coefficients, same shape as
 * mt6899-lvts-convert.h.  No instance exists in the tree.
 *   mC = offset_mc + slope_num * raw / slope_den
 * Division truncates toward zero (C semantics).
 */
struct mt6899_lvts_arm_coef {
	mt6899_lvts_arm_s32 slope_num;
	mt6899_lvts_arm_u32 slope_den;
	mt6899_lvts_arm_s32 offset_mc;
	mt6899_lvts_arm_u32 raw_min;
	mt6899_lvts_arm_u32 raw_max;
};

/*
 * Saturating pure conversion, no HW, no defaults.
 *
 * 0:        *out_mc holds the exact result clamped to
 *           [min_mc, max_mc]; *saturated is true iff the
 *           exact result lay outside those bounds.
 * -EINVAL:  NULL input (the saturation flag is mandatory:
 *           a caller that cannot see clamping must not get
 *           a clamped number), zero denominator, zero slope
 *           (constant temperature is not a sensor),
 *           inverted/vacuous raw domain, effectively
 *           constant coefficients (total swing under 1 mC
 *           across the raw domain), or min_mc >= max_mc.
 * -ERANGE:  raw outside [raw_min, raw_max]; outputs left
 *           untouched, never saturated into plausibility.
 *
 * Overflow: |slope_num| <= 2^31 and raw <= 2^32-1, so the
 * product and the offset sum fit s64; clamping happens in
 * s64 before narrowing to the s32 bounds.
 */
static inline int
mt6899_lvts_convert_sat_mc(const struct mt6899_lvts_arm_coef *coef,
			   mt6899_lvts_arm_u32 raw,
			   mt6899_lvts_arm_s32 min_mc,
			   mt6899_lvts_arm_s32 max_mc,
			   mt6899_lvts_arm_s32 *out_mc,
			   bool *saturated)
{
	mt6899_lvts_arm_s64 result;
	mt6899_lvts_arm_s64 num;

	if (!coef || !out_mc || !saturated)
		return -EINVAL;
	if (coef->slope_den == 0U || coef->slope_num == 0)
		return -EINVAL;
	if (coef->raw_min > coef->raw_max)
		return -EINVAL;
	if (coef->raw_min == 0U && coef->raw_max == 0xffffffffU)
		return -EINVAL;
	if (min_mc >= max_mc)
		return -EINVAL;
	num = coef->slope_num;
	if (num < 0)
		num = -num;
	if (num * (mt6899_lvts_arm_s64)(coef->raw_max -
					coef->raw_min) <
	    (mt6899_lvts_arm_s64)coef->slope_den)
		return -EINVAL;
	if (raw < coef->raw_min || raw > coef->raw_max)
		return -ERANGE;

	result = (mt6899_lvts_arm_s64)coef->offset_mc +
		((mt6899_lvts_arm_s64)coef->slope_num *
		 (mt6899_lvts_arm_s64)raw) /
		(mt6899_lvts_arm_s64)coef->slope_den;
	*saturated = false;
	if (result > (mt6899_lvts_arm_s64)max_mc) {
		result = max_mc;
		*saturated = true;
	} else if (result < (mt6899_lvts_arm_s64)min_mc) {
		result = min_mc;
		*saturated = true;
	}
	*out_mc = (mt6899_lvts_arm_s32)result;
	return 0;
}

#endif /* MT6899_LVTS_ARM_H */
