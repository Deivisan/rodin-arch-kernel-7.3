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

/*
 * Fail-closed policy for the MT6899 (rodin) camera skeleton.
 *
 * No ISP register map, clock, regulator, reset, IRQ, IOMMU or sensor
 * description has been validated for this driver yet.  Until those are
 * documented from a trusted source, probe must refuse the device
 * unconditionally -- even if a device-tree node is mistakenly marked
 * "okay" -- so that no MMIO or power sequencing can ever happen.
 */
/* Providers a future pipeline must describe before any V4L2/media
 * registration; probe names every missing one and refuses.
 */
enum rodin_camera_missing {
	RODIN_CAMERA_MISSING_SENSOR = 1U << 0,
	RODIN_CAMERA_MISSING_PHY = 1U << 1,
	RODIN_CAMERA_MISSING_CLOCKS = 1U << 2,
	RODIN_CAMERA_MISSING_SUPPLIES = 1U << 3,
};

static inline int rodin_camera_probe_result(bool node_enabled)
{
	(void)node_enabled;
	return -ENODEV;
}

#endif /* RODIN_CAMERA_POLICY_H */
