/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _RODIN_TOUCH_DUAL_H
#define _RODIN_TOUCH_DUAL_H
/*
 * rodin dual-source touch arbitration -- Linux 7.3, HW=0.
 * NAO-FLASHABLE. One SPI1/CS0 child (xiaomi,touch-spi, 15 MHz,
 * IRQ GPIO9, reset GPIO134, avdd GPIO73) is fitted with EITHER
 * Goodix GT9916R OR FocalTech FT3683G. Neither driver may claim
 * the shared compatible, guess the fitted part, or probe on DT
 * presence alone. This pure decision function is the contract
 * both probe paths must pass before any SPI transfer, GPIO,
 * regulator or IRQ registration; it is unit-testable offline.
 *
 * Fail-closed rules (measured GPIO9 storm ~135 IRQ/s, header
 * all-zero on 6.6 HW is why storm_latch exists):
 *  - DT disabled, providers missing, storm guard unarmed or
 *    latched, or protocol unported  -> refuse, no side effect;
 *  - zero ID matches -> refuse (unknown part, never guess);
 *  - both ID matches -> refuse (ambiguous: shared bus/pins,
 *    a wrong-vendor register sequence is worse than no touch);
 *  - exactly one ID match + every gate -> that vendor only.
 * Return values are negative errno-style ints for kernel use;
 * the offline harness maps them without kernel headers.
 */
#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/string.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <string.h>
#ifndef EPROBE_DEFER
#define EPROBE_DEFER 517 /* kernel value, offline harness */
#endif
#endif

enum rodin_touch_vendor {
	RODIN_TOUCH_NONE = 0,
	RODIN_TOUCH_GOODIX_GT9916R,
	RODIN_TOUCH_FOCALTECH_FT3683G,
};

struct rodin_touch_gates {
	bool dt_enabled;	/* explicit status="okay" flip, with OK */
	bool providers_ready;	/* pinctrl/clock/regulator all present */
	bool storm_guard_armed;	/* IRQ storm guard (0124 contract) */
	bool storm_latched;	/* guard latched off: never resurrect */
	bool protocol_ported;	/* vendor ID+report protocol in tree */
	bool goodix_id_match;	/* chip-ID read proved GT9916R */
	bool focaltech_id_match; /* chip-ID read proved FT3683G */
};

static inline int rodin_touch_decide(const struct rodin_touch_gates *g,
				     enum rodin_touch_vendor *out)
{
	if (!g || !out)
		return -EINVAL;
	*out = RODIN_TOUCH_NONE;
	if (!g->dt_enabled || !g->protocol_ported)
		return -ENODEV;
	if (g->storm_latched)
		return -EIO; /* latched: never retryable defer */
	if (!g->providers_ready || !g->storm_guard_armed)
		return -EPROBE_DEFER;
	if (g->goodix_id_match && g->focaltech_id_match)
		return -EIO; /* ambiguous dual match: refuse both */
	if (g->goodix_id_match) {
		*out = RODIN_TOUCH_GOODIX_GT9916R;
		return 0;
	}
	if (g->focaltech_id_match) {
		*out = RODIN_TOUCH_FOCALTECH_FT3683G;
		return 0;
	}
	return -ENODEV; /* unknown part: never guess */
}

/*
 * Compatible-list claim check, run by BOTH probe paths before
 * any board validation.  The fitted part is a chip-ID question,
 * so DT may assert at most the one vendor compatible of the
 * driver being probed, alone: shared+vendor, both vendors, or
 * the other vendor alone are identity drift (-EINVAL), while
 * shared-only / no touch compatible is simply not this driver
 * (-ENODEV).  Exactly the claimed compatible alone returns 0 --
 * and even then rodin_touch_decide() above still refuses until
 * protocol, providers, storm guard and chip-ID all exist.
 */
static inline int rodin_touch_claim_check(enum rodin_touch_vendor claimed,
					  bool shared_compat,
					  bool goodix_compat,
					  bool focaltech_compat)
{
	if (claimed != RODIN_TOUCH_GOODIX_GT9916R &&
	    claimed != RODIN_TOUCH_FOCALTECH_FT3683G)
		return -EINVAL;
	if (goodix_compat && focaltech_compat)
		return -EINVAL; /* both vendors: ambiguous node */
	if (claimed == RODIN_TOUCH_GOODIX_GT9916R) {
		if (focaltech_compat)
			return -EINVAL;
		if (!goodix_compat)
			return -ENODEV; /* shared-only: not ours */
	} else {
		if (goodix_compat)
			return -EINVAL;
		if (!focaltech_compat)
			return -ENODEV;
	}
	if (shared_compat)
		return -EINVAL; /* shared+vendor: pick one identity */
	return 0;
}

/*
 * Exact DT scalar/string shape: a present property with extra
 * cells (or a second string) is drift, never a value to
 * normalise by reading only the first cell.  @len is the raw
 * property length in bytes, @val the already-read first cell.
 */
static inline bool rodin_touch_u32_exact(int len, unsigned int val,
					 unsigned int expected)
{
	return len == 4 && val == expected;
}

/*
 * Exact compatible LIST, not just booleans: claim_check() above
 * cannot see an invented extra compatible ("focaltech,ft3683g",
 * "invented,foo"), a duplicated compatible, or a reordered list
 * -- all three collapse to the same booleans and used to pass.
 * The pinned node carries exactly one compatible, so probe must
 * pass the raw string count and first entry here: anything but
 * count==1 with the claimed vendor string alone is DT drift.
 * @first may be NULL when @count != 1.
 */
static inline int rodin_touch_compatible_exact(enum rodin_touch_vendor claimed,
					       const char *first, int count)
{
	const char *want;

	if (claimed == RODIN_TOUCH_GOODIX_GT9916R)
		want = "goodix,gt9916r";
	else if (claimed == RODIN_TOUCH_FOCALTECH_FT3683G)
		want = "focaltech,ft3683g";
	else
		return -EINVAL;
	if (count != 1 || !first || strcmp(first, want))
		return -EINVAL;
	return 0;
}

/*
 * Exact SPI shape from the pin: CS0 on spi1, mode 0 (the vendor
 * node has no spi-cpol/spi-cpha/spi-cs-high/spi-3wire/
 * spi-lsb-first, so any mode bit is an invented DT form), and
 * spi-max-frequency exactly 15 MHz -- a lower invented rate is
 * drift too, not a safe default to normalise.  Pure/offline.
 */
static inline bool rodin_touch_spi_shape_exact(unsigned int chip_select,
					       unsigned int mode,
					       unsigned int max_speed_hz,
					       unsigned int expected_hz)
{
	return chip_select == 0 && mode == 0 && expected_hz != 0 &&
	       max_speed_hz == expected_hz;
}

static inline bool rodin_touch_string_exact(int len, const char *val,
					    const char *expected)
{
	if (!val || !expected)
		return false;
	return len == (int)strlen(expected) + 1 &&
	       !strcmp(val, expected);
}
#endif
