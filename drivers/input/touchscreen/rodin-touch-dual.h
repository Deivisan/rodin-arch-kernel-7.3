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
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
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
	if (!g->providers_ready || !g->storm_guard_armed)
		return -EPROBE_DEFER;
	if (g->storm_latched)
		return -EIO;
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
#endif
