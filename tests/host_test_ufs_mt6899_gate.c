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
	.reg_addr = 0x112b0000U,
	.reg_size = 0x2a00U,
	.irq_spis = { 707, 716, 717, 718, 719, 720, 721, 722, 723 },
	.clock_names = 13,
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
	/* Exact values, not just shape: wrong window/size/SPI/clocks. */
	ctx = complete; ctx.reg_addr = 0x112a0000U; /* PHY window */
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_REG);
	ctx = complete; ctx.reg_size = 0x1000U;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_REG);
	ctx = complete; ctx.reg_addr = 0; /* undecodable sentinel */
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_REG);
	ctx = complete; ctx.irq_spis[0] = 708; /* foreign SPI */
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_IRQS);
	ctx = complete; ctx.irq_spis[8] = 716; /* dup, 723 starved */
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_IRQS);
	ctx = complete; ctx.irq_spis[4] = 0; /* bad triplet sentinel */
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_IRQS);
	/* Same set, shuffled order: still exact, gate still shut. */
	ctx = complete;
	ctx.irq_spis[0] = 723; ctx.irq_spis[8] = 707;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) == 0);
	assert(ufs_mt6899_probe_gate_ctx(&ctx) == -ENODEV);
	ctx = complete; ctx.clock_names = 12;
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_CLOCKS);
	ctx = complete; ctx.clock_names = -22; /* property absent */
	assert(ufs_mt6899_validate_probe_ctx(&ctx) ==
	       UFS_MT6899_MISSING_CLOCKS);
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
	ctx.reg_addr = 0x112b0000U;
	ctx.reg_size = 0x2a00U;
	ctx.irq_cells = 27;
	ctx.irq_spis[0] = 707;
	for (int i = 0; i < 8; i++)
		ctx.irq_spis[1 + i] = 716 + i;
	ctx.clock_names = -22; /* no clock-names in DTS today */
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
