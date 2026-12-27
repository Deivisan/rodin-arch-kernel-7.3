/* SPDX-License-Identifier: GPL-2.0 */
/*
 * UFS MT6899 (rodin) fail-closed gate -- skeleton only.
 *
 * HW=0 NAO-FLASHABLE. This header is the single decision point:
 * the device is never enabled, probe always fails, and every
 * mutating operation is rejected before any hardware path exists.
 * There is intentionally no MMIO, no SCSI host and no command path.
 */
#ifndef _UFS_MT6899_GATE_H
#define _UFS_MT6899_GATE_H

#ifdef __KERNEL__
#include <linux/errno.h>
#else
#include <errno.h>
#endif

/* Compile-time lock: flipping this must break the build, not enable I/O. */
#define UFS_MT6899_WRITE_ENABLED 0
#if UFS_MT6899_WRITE_ENABLED
#error "UFS MT6899 write path is locked: fail-closed skeleton, HW=0"
#endif
#define UFS_MT6899_DEVICE_ENABLED 0
#if UFS_MT6899_DEVICE_ENABLED
#error "UFS MT6899 device is locked disabled: fail-closed skeleton, HW=0"
#endif

enum ufs_mt6899_op {
	UFS_MT6899_OP_READ = 0,
	UFS_MT6899_OP_WRITE,
	UFS_MT6899_OP_FORMAT,
	UFS_MT6899_OP_ERASE,
	UFS_MT6899_OP_DISCARD,
	UFS_MT6899_OP_FLUSH,
	UFS_MT6899_OP_UNKNOWN,
};

/* Probe gate: unconditional. Callers must propagate this error. */
static inline int ufs_mt6899_probe_gate(void)
{
	return -ENODEV;
}

/*
 * Operation gate: fail-closed for everything.
 * Mutating ops (and anything unknown) get -EPERM so a future caller
 * cannot mistake rejection for a transient/absent-device retry;
 * even reads get -ENODEV because the device is never brought up.
 */
static inline int ufs_mt6899_gate_check(enum ufs_mt6899_op op)
{
	switch (op) {
	case UFS_MT6899_OP_READ:
		return -ENODEV;
	case UFS_MT6899_OP_WRITE:
	case UFS_MT6899_OP_FORMAT:
	case UFS_MT6899_OP_ERASE:
	case UFS_MT6899_OP_DISCARD:
	case UFS_MT6899_OP_FLUSH:
	case UFS_MT6899_OP_UNKNOWN:
	default:
		return -EPERM;
	}
}

#endif /* _UFS_MT6899_GATE_H */
