/* SPDX-License-Identifier: GPL-2.0 */
#ifndef RODIN_CAMERA_POLICY_H
#define RODIN_CAMERA_POLICY_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#endif

#include "rodin_camera_seq_gate.h"

/*
 * Fail-closed policy for the MT6899 (rodin) camera skeleton.
 *
 * No ISP register map, clock, regulator, reset, IRQ, IOMMU or sensor
 * description has been validated for this driver yet.  Until those are
 * documented from a trusted source, probe must refuse the device
 * unconditionally -- even if a device-tree node is mistakenly marked
 * "okay" -- so that no MMIO or power sequencing can ever happen.
 * Capture is never promised: there is no success return here.
 */
/* Providers a future pipeline must describe before any V4L2/media
 * registration; probe names every missing one and refuses.
 */
enum rodin_camera_missing {
	RODIN_CAMERA_MISSING_SENSOR = 1U << 0,
	RODIN_CAMERA_MISSING_PHY = 1U << 1,
	RODIN_CAMERA_MISSING_CLOCKS = 1U << 2,
	RODIN_CAMERA_MISSING_SUPPLIES = 1U << 3,
	RODIN_CAMERA_MISSING_ISP = 1U << 4,
};

/*
 * What probe observed in DT, nothing acquired.  A sensor counts
 * only with a remote endpoint whose node is itself enabled: a
 * disabled sensor behind an enabled ISP node is not a pipeline.
 * Provider booleans mean "first phandle resolves to an enabled
 * provider node", never merely "property name present" or a
 * cell-shaped length (a null/dangling phandle proves nothing).
 */
struct rodin_camera_gate_data {
	bool node_enabled;
	bool sensor_remote_present;
	bool sensor_remote_enabled;
	bool phy_described;
	bool clocks_described;
	bool supplies_described;
	bool isp_described;	/* reg/IRQ/reset/IOMMU in binding */
	bool hw_validated;	/* claim: must stay false today */
	bool capture_claimed;	/* claim: must stay false today */
};

static inline unsigned int
rodin_camera_missing_mask(const struct rodin_camera_gate_data *data)
{
	unsigned int missing = 0;

	if (!data)
		return RODIN_CAMERA_MISSING_SENSOR |
		       RODIN_CAMERA_MISSING_PHY |
		       RODIN_CAMERA_MISSING_CLOCKS |
		       RODIN_CAMERA_MISSING_SUPPLIES |
		       RODIN_CAMERA_MISSING_ISP;
	if (!data->sensor_remote_present || !data->sensor_remote_enabled)
		missing |= RODIN_CAMERA_MISSING_SENSOR;
	if (!data->phy_described)
		missing |= RODIN_CAMERA_MISSING_PHY;
	if (!data->clocks_described)
		missing |= RODIN_CAMERA_MISSING_CLOCKS;
	if (!data->supplies_described)
		missing |= RODIN_CAMERA_MISSING_SUPPLIES;
	if (!data->isp_described)
		missing |= RODIN_CAMERA_MISSING_ISP;
	return missing;
}

/*
 * -EINVAL: no data, or a validation/capture claim this tree
 *          cannot back.  -ENODEV: everything else, including a
 *          fully described graph -- the ISP itself is still
 *          undescribed, so describing providers never arms it.
 */
static inline int
rodin_camera_gate(const struct rodin_camera_gate_data *data)
{
	if (!data || data->hw_validated || data->capture_claimed)
		return -EINVAL;
	return -ENODEV;
}

static inline int rodin_camera_probe_result(bool node_enabled)
{
	struct rodin_camera_gate_data data = {
		.node_enabled = node_enabled,
	};

	return rodin_camera_gate(&data);
}

#endif /* RODIN_CAMERA_POLICY_H */
