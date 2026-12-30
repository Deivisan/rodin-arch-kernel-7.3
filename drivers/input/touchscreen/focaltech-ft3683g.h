/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _FOCALTECH_FT3683G_H
#define _FOCALTECH_FT3683G_H

#ifdef __KERNEL__
#include <linux/types.h>
#else
#include <stdbool.h>
#endif

/*
 * FocalTech FT3683G (vendor "focal3683g") on rodin / MT6899.
 *
 * Board facts are vendor-verbatim from the rodin DTS lane
 * (mt6899-touch-focaltech.dtsi, read on the local build machine from
 * xiaomi_rodin_mt6899_touch.dtsi): the FT3683G is the SECOND
 * source on the same spi1 child as the Goodix GT9916R -- same
 * CS0, same 15 MHz, IRQ GPIO9, reset GPIO134, avdd GPIO73,
 * iovdd mt6368_vtp 1.8 V.  Vendor 6.6 builds it as
 * focaltech_touch_rodin.ko (TOUCHSCREEN_FOCALTECH_TOUCH) and
 * CONFIG_TOUCHSCREEN_MTK_TOUCH="ft3683g GT9916R".
 *
 * What is NOT known in this tree, and therefore not invented
 * here: the FT3683G register map, chip-ID register/value,
 * report frame format and firmware-upgrade protocol.  The
 * vendor driver source is not in the 7.3 tree; guessing a
 * register address could poke the Goodix part fitted on the
 * other units.  Port those from the vendor source first.
 */

#define FT3683G_SPI_MAX_HZ		15000000
#define FT3683G_MAX_TOUCH_POINTS	10
#define FT3683G_SUPER_RESOLUTION	100
/* focaltech,display-coords = <0 0 121999 271199> (super-res) */
#define FT3683G_COORD_MAX_X		121999
#define FT3683G_COORD_MAX_Y		271199
/* focaltech,fod-lx/ly/x-size/y-size, inert until panel+FOD proven */
#define FT3683G_FOD_LX			505
#define FT3683G_FOD_LY			2339
#define FT3683G_FOD_SIZE		210

/*
 * IRQ storm guard contract for the future handler.  The INT
 * line (GPIO9) is shared by both second sources and storms on
 * proven 6.6 hardware (~135 IRQ/s, INT stuck low, SPI header
 * all zero).  Any FT3683G handler must therefore count invalid
 * frames (bus error, empty/all-zero header, bad checksum,
 * unknown status) and trip exactly like the Goodix guard:
 * disable the IRQ after 16 consecutive invalid frames or 64
 * invalid frames within 1 s, rearm with backoff, and latch off
 * after 5 episodes with no quiet period in between.  A valid
 * frame resets only the consecutive counter; the 1 s window
 * keeps counting invalid frames until it expires, so a mixed
 * valid/invalid storm cannot dodge the rate trip, and episodes
 * decay only after FT3683G_STORM_QUIET_MS with no trip (patch
 * 0125 discipline): one valid frame between trips is the
 * oscillation signature, not proof of recovery.
 * Thresholds are this contract's
 * own (the Goodix guard trips at 8 consecutive); the shared
 * discipline is bounded backoff + permanent latch.  The pure
 * guard below makes the contract executable offline; it is NOT
 * wired to a live IRQ.  PASS on hardware
 * stays: IRQ delta <= 5 in 60 s at rest plus a real touch.
 */
#define FT3683G_STORM_CONSECUTIVE_MAX	16
#define FT3683G_STORM_WINDOW_MAX	64
#define FT3683G_STORM_WINDOW_MS		1000
#define FT3683G_STORM_EPISODES_MAX	5
#define FT3683G_STORM_QUIET_MS		10000

#define FT3683G_STORM_BACKOFF_MIN_MS	100U
#define FT3683G_STORM_BACKOFF_MAX_MS	5000U

enum ft3683g_storm_action {
	FT3683G_STORM_KEEP = 0,
	FT3683G_STORM_MASK_BACKOFF,
	FT3683G_STORM_LATCH_OFF,
};

struct ft3683g_storm_guard {
	unsigned int consecutive_invalid;
	unsigned int window_invalid;
	unsigned int window_start_ms;
	unsigned int last_trip_ms;
	unsigned int episodes;
	unsigned int backoff_ms;
	bool window_open;
	bool latched_off;
};

static inline void ft3683g_storm_guard_init(struct ft3683g_storm_guard *g)
{
	if (!g)
		return;
	g->consecutive_invalid = 0;
	g->window_invalid = 0;
	g->window_start_ms = 0;
	g->last_trip_ms = 0;
	g->episodes = 0;
	g->backoff_ms = FT3683G_STORM_BACKOFF_MIN_MS;
	g->window_open = false;
	g->latched_off = false;
}

/* Decay episodes only after a quiet period with no trip
 * (strictly past it, like time_after() in patch 0125); a
 * backwards clock never decays.
 */
static inline void ft3683g_storm_guard_decay(struct ft3683g_storm_guard *g,
					     unsigned int now_ms)
{
	if (g->episodes && now_ms > g->last_trip_ms &&
	    now_ms - g->last_trip_ms > FT3683G_STORM_QUIET_MS) {
		g->episodes = 0;
		g->backoff_ms = FT3683G_STORM_BACKOFF_MIN_MS;
	}
}

/*
 * Feed one frame outcome at @now_ms (monotonic, caller-owned
 * clock; a backwards step restarts the window rather than
 * extending it).  Same caller contract as the Goodix guard:
 * honour the returned action exactly, latch is permanent
 * until reprobe, NULL state/backoff latches.
 */
static inline enum ft3683g_storm_action
ft3683g_storm_guard_feed(struct ft3683g_storm_guard *g, bool frame_valid,
			 unsigned int now_ms, unsigned int *backoff_ms)
{
	if (!g || !backoff_ms)
		return FT3683G_STORM_LATCH_OFF;
	*backoff_ms = 0;
	if (g->latched_off)
		return FT3683G_STORM_LATCH_OFF;
	if (frame_valid) {
		g->consecutive_invalid = 0;
		ft3683g_storm_guard_decay(g, now_ms);
		return FT3683G_STORM_KEEP;
	}
	ft3683g_storm_guard_decay(g, now_ms);
	if (!g->window_open || now_ms < g->window_start_ms ||
	    now_ms - g->window_start_ms >= FT3683G_STORM_WINDOW_MS) {
		g->window_open = true;
		g->window_start_ms = now_ms;
		g->window_invalid = 0;
	}
	g->window_invalid++;
	if (++g->consecutive_invalid < FT3683G_STORM_CONSECUTIVE_MAX &&
	    g->window_invalid < FT3683G_STORM_WINDOW_MAX)
		return FT3683G_STORM_KEEP;
	g->consecutive_invalid = 0;
	g->window_invalid = 0;
	g->window_open = false;
	g->last_trip_ms = now_ms;
	if (++g->episodes >= FT3683G_STORM_EPISODES_MAX) {
		g->latched_off = true;
		return FT3683G_STORM_LATCH_OFF;
	}
	*backoff_ms = g->backoff_ms;
	if (g->backoff_ms < FT3683G_STORM_BACKOFF_MAX_MS) {
		g->backoff_ms *= 2U;
		if (g->backoff_ms > FT3683G_STORM_BACKOFF_MAX_MS)
			g->backoff_ms = FT3683G_STORM_BACKOFF_MAX_MS;
	}
	return FT3683G_STORM_MASK_BACKOFF;
}

/*
 * Contact report contract (mirror of the GT9916R contract,
 * still HW=0): DT describes FT3683G_MAX_TOUCH_POINTS slots and
 * super-resolution display-coords (logical maxima 1219 x 2711
 * at FT3683G_SUPER_RESOLUTION per logical pixel).  A future
 * report parser must reject -- never clamp -- a contact whose
 * slot id is out of range or, while active, whose position is
 * outside the described coords: clamping an out-of-range or
 * all-zero (storm-signature) report would fabricate an ABS_MT
 * event.  No width/pressure ceiling is described for this
 * second source, so none is invented here.  Inactive
 * (slot-release) contacts carry no position; only the slot id
 * is still validated.  Pure logic, no protocol bytes assumed.
 */
struct ft3683g_contact {
	unsigned int id;	/* slot, < FT3683G_MAX_TOUCH_POINTS */
	unsigned int x;		/* super-resolution, <= FT3683G_COORD_MAX_X */
	unsigned int y;		/* super-resolution, <= FT3683G_COORD_MAX_Y */
	bool active;
};

static inline bool ft3683g_contact_valid(const struct ft3683g_contact *c)
{
	if (!c || c->id >= FT3683G_MAX_TOUCH_POINTS)
		return false;
	if (!c->active)
		return true;
	return c->x <= FT3683G_COORD_MAX_X &&
	       c->y <= FT3683G_COORD_MAX_Y;
}

/*
 * Convert a validated active contact to logical pixels.
 * Returns false (outputs untouched) for NULL outputs, an
 * inactive contact or any contract violation above.
 */
static inline bool ft3683g_contact_logical(const struct ft3683g_contact *c,
					   unsigned int *logical_x,
					   unsigned int *logical_y)
{
	if (!logical_x || !logical_y || !c || !c->active ||
	    !ft3683g_contact_valid(c))
		return false;
	*logical_x = c->x / FT3683G_SUPER_RESOLUTION;
	*logical_y = c->y / FT3683G_SUPER_RESOLUTION;
	return true;
}

struct ft3683g_board_data {
	unsigned int max_touch_points;
	unsigned int super_resolution;
	unsigned int coord_max_x;
	unsigned int coord_max_y;
	bool support_fod;
};

#endif /* _FOCALTECH_FT3683G_H */
