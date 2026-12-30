/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _GOODIX_GT9916R_H
#define _GOODIX_GT9916R_H

/*
 * Goodix GT9916R (rodin) IRQ-storm guard -- pure logic, no I/O.
 *
 * Reference behaviour measured on the proven 6.6.166 hardware
 * (design reference only; nothing here enables the part in 7.3):
 * GPIO9 INT stuck low, ~135 IRQ/s, SPI report header all zero,
 * firmware/config already equal to stock and the storm unchanged.
 *
 * Rate alone cannot separate that storm from a healthy panel:
 * 135 IRQ/s is inside the normal touch report-rate envelope.
 * The discriminating signal is the report content: a stuck-low
 * INT with an all-zero header carries no touch data.  This guard
 * therefore counts *consecutive invalid* (all-zero header) IRQs,
 * never raw IRQ rate, and a single valid report resets it.
 *
 * Escalation is fail-closed and bounded, mirroring the
 * goodix-berlin guard (patches 0124/0125) and the FT3683G
 * second source on the same INT line:
 *   GT9916R_STORM_INVALID_LIMIT consecutive invalid IRQs, or
 *   GT9916R_STORM_WINDOW_MAX invalid IRQs inside one
 *   GT9916R_STORM_WINDOW_MS window (a valid header resets the
 *   consecutive count but never the window, so a 7-invalid +
 *   1-valid mix cannot dodge the trip)
 *     -> mask the IRQ and back off, doubling each episode
 *        (100 ms .. GT9916R_STORM_BACKOFF_MAX_MS cap);
 *   GT9916R_STORM_MAX_EPISODES episodes with no quiet period
 *     -> latch off permanently; only a reprobe (explicit reset
 *        after the root cause is fixed) may clear the latch.
 *   Episodes decay only after GT9916R_STORM_QUIET_MS with no
 *   trip: one valid header between trips is the oscillation
 *   signature, not proof of recovery, and must not rearm the
 *   guard at minimum backoff forever.
 * There is no path that re-enables the IRQ unboundedly, and no
 * timer in this header: the caller owns masking/unmasking and
 * must honour the returned action exactly.
 *
 * This header is deliberately free of kernel-only types so the
 * exact same logic is compiled and exercised by the userspace
 * harness in the lane tests (VM proof, HW=0).
 */

#ifdef __KERNEL__
#include <linux/types.h>
#else
#include <stdbool.h>
#endif

#define GT9916R_SPI_MAX_HZ		15000000U
#define GT9916R_PANEL_MAX_X		121999U
#define GT9916R_PANEL_MAX_Y		271199U
#define GT9916R_SUPER_RES_FACTOR	100U
#define GT9916R_PANEL_MAX_W		255U
#define GT9916R_PANEL_MAX_P		4096U
#define GT9916R_IRQ_FLAGS		2U

#define GT9916R_STORM_INVALID_LIMIT	8U
#define GT9916R_STORM_WINDOW_MAX	64U
#define GT9916R_STORM_WINDOW_MS		1000U
#define GT9916R_STORM_QUIET_MS		10000U
#define GT9916R_STORM_BACKOFF_MIN_MS	100U
#define GT9916R_STORM_BACKOFF_MAX_MS	5000U
#define GT9916R_STORM_MAX_EPISODES	5U

enum gt9916r_storm_action {
	/* Valid report, or invalid count below the limit: keep IRQ. */
	GT9916R_STORM_KEEP = 0,
	/* Mask IRQ now; unmask only after backoff_ms, then re-arm. */
	GT9916R_STORM_MASK_BACKOFF,
	/* Mask IRQ and never unmask: latched off, reprobe required. */
	GT9916R_STORM_LATCH_OFF,
};

struct gt9916r_storm_guard {
	unsigned int consecutive_invalid;
	unsigned int window_invalid;
	unsigned int window_start_ms;
	unsigned int last_trip_ms;
	unsigned int episodes;
	unsigned int backoff_ms;
	bool window_open;
	bool latched_off;
};

static inline void gt9916r_storm_guard_init(struct gt9916r_storm_guard *g)
{
	if (!g)
		return;
	g->consecutive_invalid = 0;
	g->window_invalid = 0;
	g->window_start_ms = 0;
	g->last_trip_ms = 0;
	g->episodes = 0;
	g->backoff_ms = GT9916R_STORM_BACKOFF_MIN_MS;
	g->window_open = false;
	g->latched_off = false;
}

/* Decay episodes only after a quiet period with no trip
 * (strictly past it, like time_after() in patch 0125); a
 * backwards clock never decays.
 */
static inline void gt9916r_storm_guard_decay(struct gt9916r_storm_guard *g,
					     unsigned int now_ms)
{
	if (g->episodes && now_ms > g->last_trip_ms &&
	    now_ms - g->last_trip_ms > GT9916R_STORM_QUIET_MS) {
		g->episodes = 0;
		g->backoff_ms = GT9916R_STORM_BACKOFF_MIN_MS;
	}
}

/*
 * Feed one IRQ outcome at @now_ms (monotonic, caller-owned
 * clock; a backwards step restarts the window rather than
 * extending it).  @header_valid is false exactly when the
 * report header read back all zero (the 6.6.166 storm signature)
 * or the transfer failed; any real report passes true.
 *
 * Returns the action the caller must take.  On MASK_BACKOFF
 * *@backoff_ms receives this episode's mask duration
 * (100, 200, 400, 800 ms, ... capped at
 * GT9916R_STORM_BACKOFF_MAX_MS); the stored value is then
 * doubled, capped, for the next episode.  Once latched, every
 * further call returns LATCH_OFF, valid header or not: a part
 * that stormed through every backoff does not get trusted again
 * by a single lucky read.
 */
static inline enum gt9916r_storm_action
gt9916r_storm_guard_feed(struct gt9916r_storm_guard *g, bool header_valid,
			 unsigned int now_ms, unsigned int *backoff_ms)
{
	/* No guard state / nowhere to report backoff: latch.
	 * A caller that cannot honour masking must not keep IRQ.
	 */
	if (!g || !backoff_ms)
		return GT9916R_STORM_LATCH_OFF;
	*backoff_ms = 0;
	if (g->latched_off)
		return GT9916R_STORM_LATCH_OFF;

	if (header_valid) {
		g->consecutive_invalid = 0;
		/* Window and episodes deliberately survive a valid
		 * header (mixed/oscillating storm); only the quiet
		 * period decays episodes.
		 */
		gt9916r_storm_guard_decay(g, now_ms);
		return GT9916R_STORM_KEEP;
	}

	gt9916r_storm_guard_decay(g, now_ms);
	if (!g->window_open || now_ms < g->window_start_ms ||
	    now_ms - g->window_start_ms >= GT9916R_STORM_WINDOW_MS) {
		g->window_open = true;
		g->window_start_ms = now_ms;
		g->window_invalid = 0;
	}
	g->window_invalid++;
	if (++g->consecutive_invalid < GT9916R_STORM_INVALID_LIMIT &&
	    g->window_invalid < GT9916R_STORM_WINDOW_MAX)
		return GT9916R_STORM_KEEP;

	g->consecutive_invalid = 0;
	g->window_invalid = 0;
	g->window_open = false;
	g->last_trip_ms = now_ms;
	if (++g->episodes >= GT9916R_STORM_MAX_EPISODES) {
		g->latched_off = true;
		return GT9916R_STORM_LATCH_OFF;
	}

	*backoff_ms = g->backoff_ms;
	if (g->backoff_ms < GT9916R_STORM_BACKOFF_MAX_MS) {
		g->backoff_ms *= 2U;
		if (g->backoff_ms > GT9916R_STORM_BACKOFF_MAX_MS)
			g->backoff_ms = GT9916R_STORM_BACKOFF_MAX_MS;
	}
	return GT9916R_STORM_MASK_BACKOFF;
}

/*
 * Contact report contract (issue #12, still HW=0): the board DT
 * describes super-resolution coordinates (panel-max-x/y at
 * GT9916R_SUPER_RES_FACTOR per logical pixel, i.e. logical
 * maxima 1219 x 2711) plus width/pressure ceilings.  A future
 * report parser must reject -- never clamp -- an active contact
 * outside that contract: clamping an out-of-range or all-zero
 * (storm-signature) report would fabricate an ABS_MT event at a
 * plausible position.  Inactive (slot-release) contacts carry
 * no position, so their fields are ignored.  Pure logic, no
 * protocol bytes are assumed here; the vendor report layout is
 * still unported and probe still refuses.
 */
struct gt9916r_contact {
	unsigned int x;	/* super-resolution, <= GT9916R_PANEL_MAX_X */
	unsigned int y;	/* super-resolution, <= GT9916R_PANEL_MAX_Y */
	unsigned int w;	/* <= GT9916R_PANEL_MAX_W, nonzero if active */
	unsigned int p;	/* <= GT9916R_PANEL_MAX_P, nonzero if active */
	bool active;
};

static inline bool gt9916r_contact_valid(const struct gt9916r_contact *c)
{
	if (!c)
		return false;
	if (!c->active)
		return true;
	return c->x <= GT9916R_PANEL_MAX_X &&
	       c->y <= GT9916R_PANEL_MAX_Y &&
	       c->w && c->w <= GT9916R_PANEL_MAX_W &&
	       c->p && c->p <= GT9916R_PANEL_MAX_P;
}

/*
 * Convert a validated active contact to logical pixels.
 * Returns false (outputs untouched) for NULL outputs, an
 * inactive contact or any contract violation above.
 */
static inline bool gt9916r_contact_logical(const struct gt9916r_contact *c,
					   unsigned int *logical_x,
					   unsigned int *logical_y)
{
	if (!logical_x || !logical_y || !c || !c->active ||
	    !gt9916r_contact_valid(c))
		return false;
	*logical_x = c->x / GT9916R_SUPER_RES_FACTOR;
	*logical_y = c->y / GT9916R_SUPER_RES_FACTOR;
	return true;
}

#endif /* _GOODIX_GT9916R_H */
