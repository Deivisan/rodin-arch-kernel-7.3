/* SPDX-License-Identifier: GPL-2.0 */
#ifndef RODIN_CAMERA_SEQ_GATE_H
#define RODIN_CAMERA_SEQ_GATE_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#endif

/*
 * Complementary fail-closed gate for the MT6899 (rodin) camera
 * skeleton: power/clock/reset sequencing, sensor identity and
 * ISP/CAMSV start.  NAO-FLASHABLE, HW=0.
 *
 * No sensor model, supply rail, clock, reset line, ISP or CAMSV
 * register description has been validated for rodin, so this gate
 * refuses by construction instead of sequencing anything:
 *
 *  - a well-formed power/clock/reset/ISP/CAMSV/stream plan is
 *    still refused with -EPERM (only the empty plan, which powers
 *    nothing, validates);
 *  - a malformed plan (unknown, duplicated or out-of-order step)
 *    is refused with -EINVAL, so a future documented sequence
 *    cannot be smuggled in reordered;
 *  - sensor identity is always UNKNOWN and no model name is ever
 *    returned: a chip-id value alone must not be turned into an
 *    assumed sensor model;
 *  - ISP and CAMSV start always return -EPERM, even if a caller
 *    claims the block is described and the node enabled.
 *
 * This header is pure logic: it acquires no regulator, clock,
 * reset or GPIO, maps no MMIO and registers nothing.  Lifting any
 * refusal requires documented hardware facts, a binding extended
 * accordingly and explicit OK; do not edit a return value to make
 * a caller pass.
 */

enum rodin_cam_seq_step {
	RODIN_CAM_STEP_NONE = 0,
	RODIN_CAM_STEP_POWER,
	RODIN_CAM_STEP_CLOCK,
	RODIN_CAM_STEP_RESET_RELEASE,
	RODIN_CAM_STEP_SENSOR_ID,
	RODIN_CAM_STEP_ISP_START,
	RODIN_CAM_STEP_CAMSV_START,
	RODIN_CAM_STEP_STREAM,
	RODIN_CAM_STEP_MAX,
};

enum rodin_cam_sensor_identity {
	RODIN_CAM_SENSOR_UNKNOWN = 0,
};

/* No sequencing is authorised while the pipeline is undescribed. */
static inline bool rodin_cam_seq_authorized(void)
{
	return false;
}

/*
 * Validate a proposed sequencing plan.  Steps must be known,
 * unique and in canonical enum order; anything else is -EINVAL.
 * A well-formed non-empty plan is -EPERM: ordering a sequence
 * correctly does not authorise running it.  Only the empty plan
 * (n == 0, powers nothing) returns 0.
 */
static inline int rodin_cam_seq_validate(const enum rodin_cam_seq_step *steps,
					 unsigned int n)
{
	unsigned int i;
	enum rodin_cam_seq_step prev = RODIN_CAM_STEP_NONE;

	if (n && !steps)
		return -EINVAL;
	for (i = 0; i < n; i++) {
		if (steps[i] <= RODIN_CAM_STEP_NONE ||
		    steps[i] >= RODIN_CAM_STEP_MAX)
			return -EINVAL;
		if (steps[i] <= prev)
			return -EINVAL;
		prev = steps[i];
	}
	if (n)
		return -EPERM;
	return 0;
}

/* Individual sequencing actions are refused by construction. */
static inline int rodin_cam_power_on(void)
{
	return -EPERM;
}

static inline int rodin_cam_clock_enable(void)
{
	return -EPERM;
}

static inline int rodin_cam_reset_release(void)
{
	return -EPERM;
}

/*
 * Sensor identity: never assume a model from a chip-id reading.
 * The value is accepted so callers have a typed landing spot, and
 * deliberately ignored until a sensor is documented.
 */
static inline enum rodin_cam_sensor_identity
rodin_cam_sensor_identify(unsigned int chip_id, bool id_present)
{
	(void)chip_id;
	(void)id_present;
	return RODIN_CAM_SENSOR_UNKNOWN;
}

static inline const char *rodin_cam_sensor_model_name(void)
{
	return NULL;
}

/* ISP/CAMSV start: -EPERM regardless of claimed description. */
static inline int rodin_cam_isp_start(bool described, bool node_enabled)
{
	(void)described;
	(void)node_enabled;
	return -EPERM;
}

static inline int rodin_cam_camsv_start(bool described, bool node_enabled)
{
	(void)described;
	(void)node_enabled;
	return -EPERM;
}

#endif /* RODIN_CAMERA_SEQ_GATE_H */
