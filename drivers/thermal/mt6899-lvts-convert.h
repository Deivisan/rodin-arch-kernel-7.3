/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 LVTS (rodin) -- raw->milli-Celsius
 * conversion machinery, fail-closed provider.
 *
 * NAO-FLASHABLE, HW=0, LVTS node and all 29 thermal zones
 * disabled in DTS, no cell credited.
 *
 * Coefficient source audit (in-tree, a161d44): the only
 * vendor arithmetic documented is the term
 * 280000 * count_r / 14437 (count_r 16 bits) in
 * docs/real/lvts39-evidencia-vendor.md, explicitly NOT a
 * temperature conversion and NOT an applied coefficient;
 * mt6899-lvts-calib.h records that no coefficient value,
 * field layout, sign, unit, valid range or temperature
 * formula is proven.  The upstream lvts_thermal driver has
 * no MT6899 match.  Therefore this header contains NO
 * coefficient instance and invents none: it only provides
 * the exact, overflow-checked arithmetic a future reviewed
 * change would feed with proven coefficients, in the
 * rational-slope shape that term already documents
 * (numerator/denominator, signed), plus an offset.
 *
 * The provider entry point never reports a temperature:
 * even with a structurally proven calibration set and a
 * well-formed coefficient set it returns -ENODEV and
 * leaves *out_mc untouched, because layout/conversion/HW
 * validation do not exist yet.  Giving it a success path
 * is a new reviewed change requiring HW proof and
 * Deivison's explicit OK.  The pure converter is exercised
 * only by host tests with synthetic coefficients.
 */
#ifndef MT6899_LVTS_CONVERT_H
#define MT6899_LVTS_CONVERT_H

#include "mt6899-lvts-calib.h"
#include "mt6899-lvts-gate.h"

#ifdef __KERNEL__
typedef s32 mt6899_lvts_s32;
typedef s64 mt6899_lvts_s64;
#else
typedef int32_t mt6899_lvts_s32;
typedef int64_t mt6899_lvts_s64;
#endif

/*
 * Caller-supplied proven coefficients.  No instance of
 * this struct exists in the tree; a future change must
 * cite its source (vendor/upstream/oracle) per field.
 *
 *   mC = offset_mc + slope_num * raw / slope_den
 *
 * Division truncates toward zero (C semantics); rounding
 * policy is part of the unproven conversion and must be
 * pinned by that future change, not assumed here.
 * raw_min/raw_max are the proven raw domain: a vacuous
 * full-u32 domain proves nothing and is rejected, mirroring
 * the calibration range policy.
 */
struct mt6899_lvts_convert_coef {
	mt6899_lvts_s32 slope_num;
	mt6899_lvts_calib_u32 slope_den;
	mt6899_lvts_s32 offset_mc;
	mt6899_lvts_calib_u32 raw_min;
	mt6899_lvts_calib_u32 raw_max;
};

/*
 * Pure conversion, no HW, no defaults.
 *
 * 0:        *out_mc holds the exact result.
 * -EINVAL:  NULL input, zero denominator, zero slope
 *           (constant temperature is not a sensor), or an
 *           inverted/vacuous raw domain.
 * -ERANGE:  raw outside [raw_min, raw_max], or the exact
 *           result does not fit s32 milli-Celsius.  Never
 *           clamped, wrapped or replaced by a default;
 *           *out_mc is left untouched on every error.
 *
 * Overflow: |slope_num| <= 2^31 and raw <= 2^32-1, so the
 * product fits s64 (<= 2^63 - 2^31 in magnitude); the
 * quotient and offset sum are range-checked in s64 before
 * narrowing.  This is the u32-overflow class documented
 * for the vendor term from count_r=15340, closed here.
 */
static inline int
mt6899_lvts_convert_raw_to_mc(
		const struct mt6899_lvts_convert_coef *coef,
		mt6899_lvts_calib_u32 raw, mt6899_lvts_s32 *out_mc)
{
	mt6899_lvts_s64 result;

	if (!coef || !out_mc)
		return -EINVAL;
	if (coef->slope_den == 0U || coef->slope_num == 0)
		return -EINVAL;
	if (coef->raw_min > coef->raw_max)
		return -EINVAL;
	if (coef->raw_min == 0U &&
	    coef->raw_max == 0xffffffffU)
		return -EINVAL;
	if (raw < coef->raw_min || raw > coef->raw_max)
		return -ERANGE;

	result = (mt6899_lvts_s64)coef->offset_mc +
		((mt6899_lvts_s64)coef->slope_num *
		 (mt6899_lvts_s64)raw) /
		(mt6899_lvts_s64)coef->slope_den;
	if (result > 2147483647LL || result < -2147483647LL - 1LL)
		return -ERANGE;
	*out_mc = (mt6899_lvts_s32)result;
	return 0;
}

/*
 * Thermal provider entry point: disabled by construction.
 *
 * Propagates calibration-proof and coefficient/raw errors
 * so a future caller logs the exact refusal, but a fully
 * well-formed request still returns -ENODEV and leaves
 * *out_mc untouched: no thermal zone may consume a number
 * until conversion is HW-validated.  The scratch result is
 * deliberately discarded, never delivered.
 */
static inline int
mt6899_lvts_provider_raw_to_mc(
		const mt6899_lvts_calib_u32 *lengths,
		const mt6899_lvts_calib_u32 *words,
		const struct mt6899_lvts_calib_proof *proof,
		const struct mt6899_lvts_convert_coef *coef,
		mt6899_lvts_calib_u32 raw, mt6899_lvts_s32 *out_mc)
{
	mt6899_lvts_s32 scratch = 0;
	int ret;

	if (!out_mc)
		return -EINVAL;
	ret = mt6899_lvts_calib_validate_proof(lengths, words,
					       proof);
	if (ret)
		return ret;
	ret = mt6899_lvts_convert_raw_to_mc(coef, raw, &scratch);
	if (ret)
		return ret;
	return -ENODEV;
}

/*
 * Channel provider: identity + per-channel coefficients.
 *
 * The single-coefficient provider above cannot tell which
 * of the 29 described thermal-zone channels (0..28) a raw
 * reading belongs to, so a future caller could alias
 * channel 29+ onto a real sensor or reuse one channel's
 * coefficients for every zone.  This entry point closes
 * that before any calibration/conversion check:
 *   -EINVAL: NULL out, identity gate failure (wrong
 *            compatible/reg-window/channel count, or a
 *            claim that HW/calibration/providers/cooling
 *            are already proven), channel >= 29, or any
 *            of the 29 coefficient sets malformed
 *            (zero slope/denominator, inverted or vacuous
 *            raw domain, or a slope sign differing from
 *            channel 0's) -- a table with one good entry
 *            and 28 garbage entries proves nothing.  All
 *            29 channels are the same LVTS hardware, so
 *            the raw->temperature monotonic direction is
 *            one design property, not per-channel data:
 *            a lone flipped sign is a transcription error
 *            that would drive that zone away from the
 *            119000 mC critical trip as the die heats (or
 *            into it cold).  Which sign is correct stays
 *            unproven -- an all-negative table is equally
 *            consistent and still ends at -ENODEV below;
 *            only internal inconsistency is rejected.
 *   -ENODATA: no coefficient table, or a table whose size
 *            is not exactly 29 (one shared set aliased to
 *            all channels is missing proof, not a default).
 *   otherwise calibration-proof and raw errors propagate
 *   from mt6899_lvts_provider_raw_to_mc(), and a fully
 *   well-formed request still returns -ENODEV with *out_mc
 *   untouched.  There is no success path.
 */
static inline int
mt6899_lvts_provider_channel_raw_to_mc(
		const struct mt6899_lvts_gate_data *gate,
		unsigned int channel,
		const mt6899_lvts_calib_u32 *lengths,
		const mt6899_lvts_calib_u32 *words,
		const struct mt6899_lvts_calib_proof *proof,
		const struct mt6899_lvts_convert_coef *coefs,
		unsigned int num_coefs,
		mt6899_lvts_calib_u32 raw, mt6899_lvts_s32 *out_mc)
{
	unsigned int i;
	int ret;

	if (!out_mc)
		return -EINVAL;
	ret = mt6899_lvts_identity_gate(gate);
	if (ret == -EINVAL)
		return -EINVAL;
	if (ret != -ENODEV)
		return -ENODEV;
	if (channel >= MT6899_LVTS_GATE_NUM_CHANNELS)
		return -EINVAL;
	if (!coefs || num_coefs != MT6899_LVTS_GATE_NUM_CHANNELS)
		return -ENODATA;
	for (i = 0; i < MT6899_LVTS_GATE_NUM_CHANNELS; i++) {
		if (coefs[i].slope_den == 0U ||
		    coefs[i].slope_num == 0)
			return -EINVAL;
		if (coefs[i].raw_min > coefs[i].raw_max)
			return -EINVAL;
		if (coefs[i].raw_min == 0U &&
		    coefs[i].raw_max == 0xffffffffU)
			return -EINVAL;
		if ((coefs[i].slope_num < 0) !=
		    (coefs[0].slope_num < 0))
			return -EINVAL;
	}
	return mt6899_lvts_provider_raw_to_mc(lengths, words,
					      proof,
					      &coefs[channel],
					      raw, out_mc);
}

#endif /* MT6899_LVTS_CONVERT_H */
