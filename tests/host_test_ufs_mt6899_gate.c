/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Host test: ufs-mt6899-gate.h fail-closed gate (HW=0).
 * NAO-FLASHABLE, zero escrita UFS: probe and reads refuse with
 * -ENODEV, every mutating/unknown op refuses with -EPERM, and
 * both compile-time locks stay 0 (flipping either #errors).
 */
#include <assert.h>
#include <errno.h>
#include <stdio.h>

#include "../drivers/ufs/host/ufs-mt6899-gate.h"

int main(void)
{
	assert(UFS_MT6899_WRITE_ENABLED == 0);
	assert(UFS_MT6899_DEVICE_ENABLED == 0);
	assert(ufs_mt6899_probe_gate() == -ENODEV);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_READ) == -ENODEV);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_WRITE) == -EPERM);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_FORMAT) == -EPERM);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_ERASE) == -EPERM);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_DISCARD) == -EPERM);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_FLUSH) == -EPERM);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_UNKNOWN) == -EPERM);
	/* Out-of-enum values must fail closed too, never succeed. */
	assert(ufs_mt6899_gate_check((enum ufs_mt6899_op)99) == -EPERM);
	assert(ufs_mt6899_gate_check((enum ufs_mt6899_op)-1) == -EPERM);
	puts("host_test_ufs_mt6899_gate: PASS");
	return 0;
}
