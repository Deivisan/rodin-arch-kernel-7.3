// SPDX-License-Identifier: GPL-2.0
/* Host test: rodin camera seq gate refuses by construction. HW=0. */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>

#include "../drivers/media/platform/mediatek/mt6899-rodin-camera/rodin_camera_seq_gate.h"

int main(void)
{
	static const enum rodin_cam_seq_step full[] = {
		RODIN_CAM_STEP_POWER, RODIN_CAM_STEP_CLOCK,
		RODIN_CAM_STEP_RESET_RELEASE, RODIN_CAM_STEP_SENSOR_ID,
		RODIN_CAM_STEP_ISP_START, RODIN_CAM_STEP_CAMSV_START,
		RODIN_CAM_STEP_STREAM,
	};
	static const enum rodin_cam_seq_step reordered[] = {
		RODIN_CAM_STEP_CLOCK, RODIN_CAM_STEP_POWER,
	};
	static const enum rodin_cam_seq_step duplicated[] = {
		RODIN_CAM_STEP_POWER, RODIN_CAM_STEP_POWER,
	};
	static const enum rodin_cam_seq_step unknown[] = {
		(enum rodin_cam_seq_step)99,
	};
	static const enum rodin_cam_seq_step none_step[] = {
		RODIN_CAM_STEP_NONE,
	};

	assert(!rodin_cam_seq_authorized());
	/* Only the empty plan validates; it powers nothing. */
	assert(rodin_cam_seq_validate(NULL, 0) == 0);
	assert(rodin_cam_seq_validate(full, 0) == 0);
	/* Well-formed but unauthorised: -EPERM, any prefix too. */
	assert(rodin_cam_seq_validate(full, 7) == -EPERM);
	assert(rodin_cam_seq_validate(full, 1) == -EPERM);
	assert(rodin_cam_seq_validate(full + 4, 1) == -EPERM);
	assert(rodin_cam_seq_validate(full + 5, 1) == -EPERM);
	/* Malformed: -EINVAL, never silently accepted. */
	assert(rodin_cam_seq_validate(NULL, 1) == -EINVAL);
	assert(rodin_cam_seq_validate(reordered, 2) == -EINVAL);
	assert(rodin_cam_seq_validate(duplicated, 2) == -EINVAL);
	assert(rodin_cam_seq_validate(unknown, 1) == -EINVAL);
	assert(rodin_cam_seq_validate(none_step, 1) == -EINVAL);
	/* Individual actions refused. */
	assert(rodin_cam_power_on() == -EPERM);
	assert(rodin_cam_clock_enable() == -EPERM);
	assert(rodin_cam_reset_release() == -EPERM);
	/* Identity never assumed, whatever the chip-id claims. */
	assert(rodin_cam_sensor_identify(0, false) ==
	       RODIN_CAM_SENSOR_UNKNOWN);
	assert(rodin_cam_sensor_identify(0x766, true) ==
	       RODIN_CAM_SENSOR_UNKNOWN);
	assert(rodin_cam_sensor_identify(0xffffffffU, true) ==
	       RODIN_CAM_SENSOR_UNKNOWN);
	assert(rodin_cam_sensor_model_name() == NULL);
	/* ISP/CAMSV: -EPERM even claimed described + enabled. */
	assert(rodin_cam_isp_start(false, false) == -EPERM);
	assert(rodin_cam_isp_start(true, true) == -EPERM);
	assert(rodin_cam_camsv_start(false, false) == -EPERM);
	assert(rodin_cam_camsv_start(true, true) == -EPERM);
	puts("host_test_rodin_camera_seq_gate PASS");
	return 0;
}
