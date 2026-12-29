/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Rodin (MT6899) audio clock arithmetic: pure, fail-closed.
 *
 * HW=0, NAO-FLASHABLE.  The 7.3 tree describes no audio clock
 * provider, PLL rate, divider register or sample rate for the
 * MT6899 AFE / MT6368 codec (mt6899-afe.h: providers_described
 * is false), so this header invents none: every rate is a
 * caller-supplied parameter and only the arithmetic identities
 * (PLL multiply/divide, divider search, BCLK = rate*channels*
 * bits, error in ppm) are implemented, with overflow checks.
 * A numerically valid plan authorises nothing: playback is
 * -EPERM by construction (no DL0/FS19xx, hard rule in
 * rodin-mt6368-aw882xx.h) and clock enable is -EOPNOTSUPP,
 * because no provider exists to enable.  No hardware, clock,
 * regulator, DMA or ASoC registration is touched here.
 */
#ifndef RODIN_AUDIO_CLOCK_ARITH_H
#define RODIN_AUDIO_CLOCK_ARITH_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>
#endif

typedef unsigned long long rodin_audio_u64;
typedef long long rodin_audio_s64;

#define RODIN_AUDIO_U64_MAX (~(rodin_audio_u64)0)
/* Bound the divider search so a bogus caller cannot spin. */
#define RODIN_AUDIO_MAX_DIVIDER (1U << 20)

struct rodin_audio_clock_plan {
	rodin_audio_u64 parent_hz;	/* caller-supplied, not HW fact */
	rodin_audio_u64 target_hz;	/* caller-supplied, not HW fact */
	rodin_audio_u64 actual_hz;	/* parent_hz / divider, rounded */
	unsigned int divider;
	rodin_audio_s64 error_ppm;	/* signed: actual vs target */
	bool exact;			/* parent == target * divider */
};

/* out = a * b, -ERANGE on overflow, -EINVAL on NULL. */
static inline int
rodin_audio_mul_u64(rodin_audio_u64 a, rodin_audio_u64 b,
		    rodin_audio_u64 *out)
{
	if (!out)
		return -EINVAL;
	if (a && b > RODIN_AUDIO_U64_MAX / a)
		return -ERANGE;
	*out = a * b;
	return 0;
}

/*
 * PLL output: parent_hz * mul / div, rounded to nearest
 * (ties up).  Zero parent/mul/div is -EINVAL; a result that
 * rounds to 0 Hz or overflows is -ERANGE, never a silent 0.
 */
static inline int
rodin_audio_pll_hz(rodin_audio_u64 parent_hz, unsigned int mul,
		   unsigned int div, rodin_audio_u64 *out_hz)
{
	rodin_audio_u64 product, quot, rem;
	int ret;

	if (!out_hz || !parent_hz || !mul || !div)
		return -EINVAL;
	ret = rodin_audio_mul_u64(parent_hz, mul, &product);
	if (ret)
		return ret;
	quot = product / div;
	rem = product % div;
	if (2 * rem >= div)
		quot++;
	if (!quot)
		return -ERANGE;
	*out_hz = quot;
	return 0;
}

/* BCLK identity: sample_rate * channels * bits_per_slot. */
static inline int
rodin_audio_bclk_hz(rodin_audio_u64 sample_rate_hz,
		    unsigned int channels, unsigned int bits,
		    rodin_audio_u64 *out_hz)
{
	rodin_audio_u64 tmp;
	int ret;

	if (!out_hz || !sample_rate_hz || !channels || !bits)
		return -EINVAL;
	ret = rodin_audio_mul_u64(sample_rate_hz, channels, &tmp);
	if (ret)
		return ret;
	return rodin_audio_mul_u64(tmp, bits, out_hz);
}

/*
 * Signed error of actual vs target in ppm, truncated toward
 * zero.  -EINVAL on zero target/NULL, -ERANGE if the scaled
 * difference would overflow (caller rates are absurd then).
 */
static inline int
rodin_audio_error_ppm(rodin_audio_u64 actual_hz,
		      rodin_audio_u64 target_hz,
		      rodin_audio_s64 *out_ppm)
{
	rodin_audio_u64 diff, scaled;
	int ret;

	if (!out_ppm || !target_hz)
		return -EINVAL;
	diff = actual_hz >= target_hz ? actual_hz - target_hz
				      : target_hz - actual_hz;
	ret = rodin_audio_mul_u64(diff, 1000000ULL, &scaled);
	if (ret)
		return ret;
	if (scaled / target_hz > (rodin_audio_u64)9223372036854775807ULL)
		return -ERANGE;
	*out_ppm = (rodin_audio_s64)(scaled / target_hz);
	if (actual_hz < target_hz)
		*out_ppm = -*out_ppm;
	return 0;
}

/*
 * Find divider in [1, max_divider] minimising |actual-target|
 * (actual rounded to nearest, ties keep the smaller divider).
 * Pure search over caller numbers; finds no hardware divider.
 */
static inline int
rodin_audio_find_divider(rodin_audio_u64 parent_hz,
			 rodin_audio_u64 target_hz,
			 unsigned int max_divider,
			 struct rodin_audio_clock_plan *plan)
{
	unsigned int div;
	rodin_audio_u64 best_err = RODIN_AUDIO_U64_MAX;
	bool found = false;

	if (!plan || !parent_hz || !target_hz || !max_divider ||
	    max_divider > RODIN_AUDIO_MAX_DIVIDER)
		return -EINVAL;

	for (div = 1; div <= max_divider; div++) {
		rodin_audio_u64 actual, err;

		if (rodin_audio_pll_hz(parent_hz, 1, div, &actual))
			continue; /* rounds to 0: worse than any hit */
		err = actual >= target_hz ? actual - target_hz
					  : target_hz - actual;
		if (!found || err < best_err) {
			best_err = err;
			found = true;
			plan->parent_hz = parent_hz;
			plan->target_hz = target_hz;
			plan->actual_hz = actual;
			plan->divider = div;
			plan->exact = !err &&
				parent_hz % div == 0 &&
				parent_hz / div == target_hz;
			if (!err)
				break; /* smallest exact divider */
		}
	}
	if (!found)
		return -ERANGE;
	return rodin_audio_error_ppm(plan->actual_hz, target_hz,
				     &plan->error_ppm);
}

/*
 * Fail-closed gates: a valid plan is arithmetic, not permission.
 * Playback/capture/amp stay -EPERM whatever the numbers say;
 * clock enable has no provider to run, hence -EOPNOTSUPP for a
 * well-formed plan and -EINVAL for a malformed one.
 */
static inline int
rodin_audio_clock_playback_gate(const struct rodin_audio_clock_plan *plan)
{
	(void)plan;
	return -EPERM;
}

static inline int
rodin_audio_clock_enable_gate(const struct rodin_audio_clock_plan *plan)
{
	if (!plan || !plan->parent_hz || !plan->target_hz ||
	    !plan->actual_hz || !plan->divider)
		return -EINVAL;
	return -EOPNOTSUPP;
}

#endif /* RODIN_AUDIO_CLOCK_ARITH_H */
