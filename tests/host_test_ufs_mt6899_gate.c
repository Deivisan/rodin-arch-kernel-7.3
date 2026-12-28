/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Host test: ufs-mt6899-gate.h fail-closed gate (HW=0).
 * NAO-FLASHABLE, zero escrita UFS: probe and reads refuse with
 * -ENODEV, every mutating/unknown op refuses with -EPERM, and
 * both compile-time locks stay 0 (flipping either #errors).
 *
 * Probe-context validation (issue #39): a context missing any
 * DT/provider requirement is -EINVAL with the exact missing
 * bit set, and even a hypothetically complete context (all
 * providers validated, node available) still refuses with
 * -ENODEV -- validation can never open the gate while HW=0.
 * A mutant that returns success for a complete context, or
 * that stops checking any single requirement, fails here.
 */
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

#include "../drivers/ufs/host/ufs-mt6899-gate.h"

/* Hypothetical complete context: must STILL refuse (-ENODEV). */
static const struct ufs_mt6899_probe_ctx complete = {
	.node_available = true,
	.reg_cells = 4,
	.irq_cells = 27, /* 9 IRQs x 3 cells (GIC_SPI, level high) */
	.has_phys = true,
	.phy_name_ok = true,
	.has_clocks = true,
	.has_resets = true,
	.phy_validated = true,
	.clock_validated = true,
	.reset_validated = true,
	.supply_validated = true,
};

int main(void)
{
	struct ufs_mt6899_probe_ctx ctx;

	assert(UFS_MT6899_WRITE_ENABLED == 0);
	assert(UFS_MT6899_DEVICE_ENABLED == 0);
	assert(ufs_mt6899_probe_gate() == -ENODEV);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_READ) == -ENODEV);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_WRITE) == -EPERM);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_FORMAT) == -EPERM);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_ERASE) == -EPERM);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_DISCARD) == -EPERM);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_FLUSH) == -EPERM);
	/* No link/power/provisioning change either (issue #39). */
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_POWER_MODE) == -EPERM);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_LINK_START) == -EPERM);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_PROVISION) == -EPERM);
	assert(ufs_mt6899_gate_check(UFS_MT6899_OP_UNKNOWN) == -EPERM);
	/* Out-of-enum values must fail closed too, never succeed. */
	assert(ufs_mt6899_gate_check((enum ufs_mt6899_op)99) == -EPERM);
	assert(ufs_mt6899_gate_check((enum ufs_mt6899_op)-1) == -EPERM);

	/* NULL / empty context: everything missing, probe refuses. */
	assert(ufs_mt6899_validate_probe_ctx(NULL) ==
	       UFS_MT6899_MISSING_ALL);
	assert(ufs_mt6899_probe_gate_ctx(NULL) == -EINVAL);
	memset(&ctx, 0, sizeof(ctx));
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_ALL);
	assert(ufs_mt6899_probe_gate_ctx(&ctx) == -EINVAL);

	/* Complete context validates clean but gate stays shut. */
	assert(ufs_mt6899_validate_probe_ctx(&complete) == 0);
	assert(ufs_mt6899_probe_gate_ctx(&complete) == -ENODEV);

	/* Each single missing requirement is caught on its own. */
	ctx = complete; ctx.node_available = false;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_NODE_AVAILABLE);
	assert(ufs_mt6899_probe_gate_ctx(&ctx) == -EINVAL);
	ctx = complete; ctx.reg_cells = 2;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_REG);
	ctx = complete; ctx.reg_cells = -22;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_REG);
	ctx = complete; ctx.irq_cells = 3; /* only 1 of 9 IRQs */
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_IRQS);
	ctx = complete; ctx.irq_cells = 28;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_IRQS);
	ctx = complete; ctx.has_phys = false;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_PHYS);
	ctx = complete; ctx.phy_name_ok = false;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_PHY_NAME);
	ctx = complete; ctx.has_clocks = false;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_CLOCKS);
	ctx = complete; ctx.has_resets = false;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_RESETS);
	ctx = complete; ctx.phy_validated = false;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_PHY_PROVIDER);
	ctx = complete; ctx.clock_validated = false;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_CLOCK_PROVIDER);
	ctx = complete; ctx.reset_validated = false;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_RESET_PROVIDER);
	ctx = complete; ctx.supply_validated = false;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_SUPPLY_PROVIDER);

	/*
	 * The context the real DTS produces today: node disabled,
	 * reg/9 IRQs/phys described, but no clocks/resets/supplies
	 * and no provider validated -- refused, with those bits.
	 */
	memset(&ctx, 0, sizeof(ctx));
	ctx.reg_cells = 4;
	ctx.irq_cells = 27;
	ctx.has_phys = true;
	ctx.phy_name_ok = true;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       (UFS_MT6899_MISSING_NODE_AVAILABLE |
		UFS_MT6899_MISSING_CLOCKS |
		UFS_MT6899_MISSING_RESETS |
		UFS_MT6899_MISSING_PHY_PROVIDER |
		UFS_MT6899_MISSING_CLOCK_PROVIDER |
		UFS_MT6899_MISSING_RESET_PROVIDER |
		UFS_MT6899_MISSING_SUPPLY_PROVIDER));
	assert(ufs_mt6899_probe_gate_ctx(&ctx) == -EINVAL);

	puts("host_test_ufs_mt6899_gate: PASS");
	return 0;
}
