/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Host test: lane09 touch dual-source + fingerprint gate +
 * camera policy pure logic (NAO-FLASHABLE, HW=0).  No kernel
 * headers, no hardware: the same headers the skeletons include.
 */
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

#include "../drivers/input/touchscreen/rodin-touch-dual.h"
#include "../drivers/input/touchscreen/goodix-gt9916r.h"
#include "../drivers/input/touchscreen/focaltech-ft3683g.h"
#include "../drivers/input/rodin-fingerprint-gate.h"
#include "../drivers/media/platform/mediatek/mt6899-rodin-camera/rodin_camera_policy.h"

static void test_claim_check(void)
{
	/* Exactly the claimed vendor alone: the only 0. */
	assert(rodin_touch_claim_check(RODIN_TOUCH_GOODIX_GT9916R,
				       false, true, false) == 0);
	assert(rodin_touch_claim_check(RODIN_TOUCH_FOCALTECH_FT3683G,
				       false, false, true) == 0);
	/* Shared-only / nothing: not this driver. */
	assert(rodin_touch_claim_check(RODIN_TOUCH_GOODIX_GT9916R,
				       true, false, false) == -ENODEV);
	assert(rodin_touch_claim_check(RODIN_TOUCH_FOCALTECH_FT3683G,
				       false, false, false) == -ENODEV);
	/* Shared+vendor, both vendors, other vendor: drift. */
	assert(rodin_touch_claim_check(RODIN_TOUCH_GOODIX_GT9916R,
				       true, true, false) == -EINVAL);
	assert(rodin_touch_claim_check(RODIN_TOUCH_GOODIX_GT9916R,
				       false, true, true) == -EINVAL);
	assert(rodin_touch_claim_check(RODIN_TOUCH_GOODIX_GT9916R,
				       false, false, true) == -EINVAL);
	assert(rodin_touch_claim_check(RODIN_TOUCH_NONE,
				       false, true, false) == -EINVAL);
	/* Exact DT shape helpers. */
	assert(rodin_touch_u32_exact(4, 10, 10));
	assert(!rodin_touch_u32_exact(8, 10, 10));
	assert(!rodin_touch_u32_exact(0, 10, 10));
	assert(!rodin_touch_u32_exact(4, 9, 10));
	assert(rodin_touch_string_exact(6, "iovdd", "iovdd"));
	assert(!rodin_touch_string_exact(12, "iovdd", "iovdd"));
	assert(!rodin_touch_string_exact(6, "iovde", "iovdd"));
	assert(!rodin_touch_string_exact(6, NULL, "iovdd"));
}

static void test_decide_latch_dominates(void)
{
	struct rodin_touch_gates g = {
		.dt_enabled = true,
		.providers_ready = false,
		.storm_guard_armed = false,
		.storm_latched = true,
		.protocol_ported = true,
		.goodix_id_match = true,
	};
	enum rodin_touch_vendor v = RODIN_TOUCH_GOODIX_GT9916R;

	/* Latched storm is never a retryable defer. */
	assert(rodin_touch_decide(&g, &v) == -EIO);
	assert(v == RODIN_TOUCH_NONE);
	/* Honest skeleton gates (nothing ported/proven): refuse. */
	memset(&g, 0, sizeof(g));
	g.dt_enabled = true;
	assert(rodin_touch_decide(&g, &v) == -ENODEV);
	assert(v == RODIN_TOUCH_NONE);
}

static void test_goodix_storm_null(void)
{
	struct gt9916r_storm_guard g;
	unsigned int backoff = 123;

	gt9916r_storm_guard_init(NULL);
	assert(gt9916r_storm_guard_feed(NULL, true, 0, &backoff) ==
	       GT9916R_STORM_LATCH_OFF);
	gt9916r_storm_guard_init(&g);
	assert(gt9916r_storm_guard_feed(&g, false, 0, NULL) ==
	       GT9916R_STORM_LATCH_OFF);
}

static void test_goodix_storm(void)
{
	struct gt9916r_storm_guard g;
	unsigned int backoff = 0;
	unsigned int i, tms;
	int ep;

	/* Mixed storm: 7 invalid + 1 valid inside 1 s.  Consecutive
	 * never reaches 8, but the window trips on the 64th invalid.
	 */
	gt9916r_storm_guard_init(&g);
	tms = 0;
	for (i = 0; i < GT9916R_STORM_WINDOW_MAX - 1; i++) {
		assert(gt9916r_storm_guard_feed(&g, false, tms++,
						       &backoff) ==
		       GT9916R_STORM_KEEP);
		if (i % 7 == 6)
			assert(gt9916r_storm_guard_feed(&g, true, tms++,
							       &backoff) ==
			       GT9916R_STORM_KEEP);
	}
	assert(gt9916r_storm_guard_feed(&g, false, tms++, &backoff) ==
	       GT9916R_STORM_MASK_BACKOFF);
	assert(backoff == GT9916R_STORM_BACKOFF_MIN_MS);

	/* Oscillation: trip + one valid header, repeated inside the
	 * quiet period, must latch at the 5th episode with growing
	 * backoff -- a valid header is not recovery proof.
	 */
	gt9916r_storm_guard_init(&g);
	for (ep = 0; ep < (int)GT9916R_STORM_MAX_EPISODES; ep++) {
		enum gt9916r_storm_action act = GT9916R_STORM_KEEP;

		for (i = 0; i < GT9916R_STORM_INVALID_LIMIT; i++)
			act = gt9916r_storm_guard_feed(&g, false,
						       ep * 1000 + i,
						       &backoff);
		if (ep + 1 < (int)GT9916R_STORM_MAX_EPISODES) {
			assert(act == GT9916R_STORM_MASK_BACKOFF);
			assert(backoff ==
			       (GT9916R_STORM_BACKOFF_MIN_MS << ep));
			assert(gt9916r_storm_guard_feed(&g, true,
						       ep * 1000 + 100,
						       &backoff) ==
			       GT9916R_STORM_KEEP);
		} else {
			assert(act == GT9916R_STORM_LATCH_OFF);
		}
	}
	assert(gt9916r_storm_guard_feed(&g, true, 999999, &backoff) ==
	       GT9916R_STORM_LATCH_OFF);

	/* Quiet decay: >QUIET_MS with no trip resets episodes and
	 * backoff; exactly QUIET_MS does not (strictly past).
	 */
	gt9916r_storm_guard_init(&g);
	for (i = 0; i < GT9916R_STORM_INVALID_LIMIT; i++)
		gt9916r_storm_guard_feed(&g, false, i, &backoff);
	assert(g.episodes == 1);
	assert(gt9916r_storm_guard_feed(&g, true,
				       7 + GT9916R_STORM_QUIET_MS,
				       &backoff) == GT9916R_STORM_KEEP);
	assert(g.episodes == 1);
	assert(gt9916r_storm_guard_feed(&g, true,
				       8 + GT9916R_STORM_QUIET_MS,
				       &backoff) == GT9916R_STORM_KEEP);
	assert(g.episodes == 0);
	assert(g.backoff_ms == GT9916R_STORM_BACKOFF_MIN_MS);
}

static void test_focal_storm(void)
{
	struct ft3683g_storm_guard g;
	unsigned int backoff = 0;
	unsigned int i;
	int ep;

	ft3683g_storm_guard_init(NULL);
	assert(ft3683g_storm_guard_feed(NULL, true, 0, &backoff) ==
	       FT3683G_STORM_LATCH_OFF);
	ft3683g_storm_guard_init(&g);
	assert(ft3683g_storm_guard_feed(&g, false, 0, NULL) ==
	       FT3683G_STORM_LATCH_OFF);

	/* 15 consecutive invalid: keep; 16th: mask + 100 ms. */
	ft3683g_storm_guard_init(&g);
	for (i = 0; i < FT3683G_STORM_CONSECUTIVE_MAX - 1; i++)
		assert(ft3683g_storm_guard_feed(&g, false, i, &backoff) ==
		       FT3683G_STORM_KEEP);
	assert(ft3683g_storm_guard_feed(&g, false, 100, &backoff) ==
	       FT3683G_STORM_MASK_BACKOFF);
	assert(backoff == FT3683G_STORM_BACKOFF_MIN_MS);

	/* Window trip: 15 invalid + 1 valid, repeated inside 1 s.
	 * Consecutive never reaches 16 and valid frames reset the
	 * episode counter, but the window keeps counting invalid
	 * frames: the 64th invalid in the window masks the IRQ.
	 */
	ft3683g_storm_guard_init(&g);
	{
		unsigned int invalid = 0;
		unsigned int tms = 0;
		enum ft3683g_storm_action act = FT3683G_STORM_KEEP;

		while (invalid < FT3683G_STORM_WINDOW_MAX) {
			unsigned int burst;

			for (burst = 0; burst < 15 &&
			     invalid < FT3683G_STORM_WINDOW_MAX; burst++) {
				act = ft3683g_storm_guard_feed(&g, false,
							       tms++,
							       &backoff);
				invalid++;
				if (invalid < FT3683G_STORM_WINDOW_MAX)
					assert(act == FT3683G_STORM_KEEP);
			}
			if (invalid < FT3683G_STORM_WINDOW_MAX)
				assert(ft3683g_storm_guard_feed(&g, true,
								tms++,
								&backoff) ==
				       FT3683G_STORM_KEEP);
		}
		assert(act == FT3683G_STORM_MASK_BACKOFF);
		assert(backoff == FT3683G_STORM_BACKOFF_MIN_MS);
	}
	/* Window expiry: invalid spread over >1 s never trips. */
	ft3683g_storm_guard_init(&g);
	for (i = 0; i < 200; i++) {
		assert(ft3683g_storm_guard_feed(&g, false, i * 100,
						&backoff) ==
		       FT3683G_STORM_KEEP);
		assert(ft3683g_storm_guard_feed(&g, true, i * 100,
						&backoff) ==
		       FT3683G_STORM_KEEP);
	}
	/* Episodes latch at the 5th consecutive-trip. */
	ft3683g_storm_guard_init(&g);
	for (ep = 0; ep < (int)FT3683G_STORM_EPISODES_MAX; ep++) {
		enum ft3683g_storm_action act = FT3683G_STORM_KEEP;

		for (i = 0; i < FT3683G_STORM_CONSECUTIVE_MAX; i++)
			act = ft3683g_storm_guard_feed(&g, false,
						       ep * 10000 + i,
						       &backoff);
		if (ep + 1 < (int)FT3683G_STORM_EPISODES_MAX) {
			assert(act == FT3683G_STORM_MASK_BACKOFF);
			assert(backoff ==
			       (FT3683G_STORM_BACKOFF_MIN_MS << ep));
		} else {
			assert(act == FT3683G_STORM_LATCH_OFF);
		}
	}
	/* Latched: even a valid frame does not resurrect. */
	assert(ft3683g_storm_guard_feed(&g, true, 999999, &backoff) ==
	       FT3683G_STORM_LATCH_OFF);
	/* Backwards clock restarts window, never extends it. */
	ft3683g_storm_guard_init(&g);
	for (i = 0; i < 15; i++)
		assert(ft3683g_storm_guard_feed(&g, false, 5000 + i,
						&backoff) ==
		       FT3683G_STORM_KEEP);
	assert(ft3683g_storm_guard_feed(&g, true, 0, &backoff) ==
	       FT3683G_STORM_KEEP);
	assert(g.consecutive_invalid == 0);
	/* Oscillation: trip + one valid frame inside the quiet
	 * period latches at the 5th episode (valid != recovery).
	 */
	ft3683g_storm_guard_init(&g);
	for (ep = 0; ep < (int)FT3683G_STORM_EPISODES_MAX; ep++) {
		enum ft3683g_storm_action act = FT3683G_STORM_KEEP;

		for (i = 0; i < FT3683G_STORM_CONSECUTIVE_MAX; i++)
			act = ft3683g_storm_guard_feed(&g, false,
						       ep * 1000 + i,
						       &backoff);
		if (ep + 1 < (int)FT3683G_STORM_EPISODES_MAX) {
			assert(act == FT3683G_STORM_MASK_BACKOFF);
			assert(backoff ==
			       (FT3683G_STORM_BACKOFF_MIN_MS << ep));
			assert(ft3683g_storm_guard_feed(&g, true,
						       ep * 1000 + 100,
						       &backoff) ==
			       FT3683G_STORM_KEEP);
		} else {
			assert(act == FT3683G_STORM_LATCH_OFF);
		}
	}
	/* Quiet decay strictly past QUIET_MS, not at it. */
	ft3683g_storm_guard_init(&g);
	for (i = 0; i < FT3683G_STORM_CONSECUTIVE_MAX; i++)
		ft3683g_storm_guard_feed(&g, false, i, &backoff);
	assert(g.episodes == 1);
	assert(ft3683g_storm_guard_feed(&g, true,
				       15 + FT3683G_STORM_QUIET_MS,
				       &backoff) == FT3683G_STORM_KEEP);
	assert(g.episodes == 1);
	assert(ft3683g_storm_guard_feed(&g, true,
				       16 + FT3683G_STORM_QUIET_MS,
				       &backoff) == FT3683G_STORM_KEEP);
	assert(g.episodes == 0);
}

static void test_fingerprint_ambiguous(void)
{
	struct rodin_fingerprint_gate_data d = {
		.compatible = RODIN_FP_COMPAT_XIAOMI,
		.spi_max_frequency_hz = RODIN_FP_SPI_MAX_FREQUENCY_HZ,
		.netlink_event = RODIN_FP_NETLINK_EVENT,
		.power_type = RODIN_FP_POWER_TYPE,
		.reg_described = true,
		.reg = 0,
	};

	assert(rodin_fingerprint_identity_gate(&d) == -ENODEV);
	d.ambiguous_compatible = true;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	d.ambiguous_compatible = false;
	d.reg = 1;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
}

static void test_camera_gate(void)
{
	struct rodin_camera_gate_data d;

	memset(&d, 0, sizeof(d));
	assert(rodin_camera_gate(NULL) == -EINVAL);
	assert(rodin_camera_missing_mask(NULL) ==
	       (RODIN_CAMERA_MISSING_SENSOR | RODIN_CAMERA_MISSING_PHY |
		RODIN_CAMERA_MISSING_CLOCKS |
		RODIN_CAMERA_MISSING_SUPPLIES | RODIN_CAMERA_MISSING_ISP));
	assert(rodin_camera_gate(&d) == -ENODEV);
	assert(rodin_camera_probe_result(true) == -ENODEV);
	assert(rodin_camera_probe_result(false) == -ENODEV);

	/* Fully described graph still refuses: ISP undescribed. */
	d.node_enabled = true;
	d.sensor_remote_present = true;
	d.sensor_remote_enabled = true;
	d.phy_described = true;
	d.clocks_described = true;
	d.supplies_described = true;
	assert(rodin_camera_missing_mask(&d) == RODIN_CAMERA_MISSING_ISP);
	assert(rodin_camera_gate(&d) == -ENODEV);
	/* Disabled sensor behind enabled node: sensor missing. */
	d.sensor_remote_enabled = false;
	assert(rodin_camera_missing_mask(&d) &
	       RODIN_CAMERA_MISSING_SENSOR);
	d.sensor_remote_enabled = true;
	/* Claims this tree cannot back: drift. */
	d.hw_validated = true;
	assert(rodin_camera_gate(&d) == -EINVAL);
	d.hw_validated = false;
	d.capture_claimed = true;
	assert(rodin_camera_gate(&d) == -EINVAL);
}

int main(void)
{
	test_claim_check();
	test_decide_latch_dominates();
	test_goodix_storm_null();
	test_goodix_storm();
	test_focal_storm();
	test_fingerprint_ambiguous();
	test_camera_gate();
	puts("host_test_rodin_touch_camera_fprint: PASS");
	return 0;
}
