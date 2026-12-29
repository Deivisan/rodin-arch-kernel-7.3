/* SPDX-License-Identifier: GPL-2.0 */
/*
 * UFS MT6899 (rodin) fail-closed gate -- skeleton only.
 *
 * HW=0 NAO-FLASHABLE. This header is the single decision point:
 * the device is never enabled, probe always fails, and every
 * mutating operation is rejected before any hardware path exists.
 * There is intentionally no MMIO, no SCSI host and no command path.
 *
 * Probe-context validation (issue #39) is diagnostic only: it
 * reports exactly which DT/provider requirements are missing
 * (node available, reg, 9 IRQs, phys/phy-names, clocks, resets
 * and validated PHY/clock/reset/supply providers), so a future
 * enablement review can see the blockers in one mask. It can
 * never open the gate: an incomplete context is -EINVAL and a
 * hypothetically complete one is still -ENODEV while the locks
 * below stay 0. Validation reads no register and acquires no
 * clock, PHY, reset or supply.
 */
#ifndef _UFS_MT6899_GATE_H
#define _UFS_MT6899_GATE_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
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
	UFS_MT6899_OP_POWER_MODE,
	UFS_MT6899_OP_LINK_START,
	UFS_MT6899_OP_PROVISION,
	UFS_MT6899_OP_UNKNOWN,
};

/*
 * What probe observed in DT, without touching hardware.
 * reg_cells/irq_cells are raw u32 cell counts (negative on a
 * missing property, as the OF helpers report it): the binding
 * requires reg = 4 cells (2 addr + 2 size, 0x112b0000/0x2a00)
 * and interrupts = 27 cells (9 GIC SPIs x 3 cells). The
 * *_validated flags mean a ported, measured provider driver
 * exists for that resource; today every provider is unported,
 * so the skeleton always leaves them false.
 */
struct ufs_mt6899_probe_ctx {
	bool node_available;
	int reg_cells;
	int irq_cells;
	bool has_phys;
	bool phy_name_ok;
	bool has_clocks;
	bool has_resets;
	bool phy_validated;
	bool clock_validated;
	bool reset_validated;
	bool supply_validated;
};

enum ufs_mt6899_missing {
	UFS_MT6899_MISSING_NODE_AVAILABLE = 1U << 0,
	UFS_MT6899_MISSING_REG = 1U << 1,
	UFS_MT6899_MISSING_IRQS = 1U << 2,
	UFS_MT6899_MISSING_PHYS = 1U << 3,
	UFS_MT6899_MISSING_PHY_NAME = 1U << 4,
	UFS_MT6899_MISSING_CLOCKS = 1U << 5,
	UFS_MT6899_MISSING_RESETS = 1U << 6,
	UFS_MT6899_MISSING_PHY_PROVIDER = 1U << 7,
	UFS_MT6899_MISSING_CLOCK_PROVIDER = 1U << 8,
	UFS_MT6899_MISSING_RESET_PROVIDER = 1U << 9,
	UFS_MT6899_MISSING_SUPPLY_PROVIDER = 1U << 10,
	UFS_MT6899_MISSING_ALL = (1U << 11) - 1,
};

/* Probe gate: unconditional. Callers must propagate this error. */
static inline int ufs_mt6899_probe_gate(void)
{
	return -ENODEV;
}

/* Bitmask of unmet requirements; 0 means complete, not enabled. */
static inline unsigned int
ufs_mt6899_validate_probe_ctx(const struct ufs_mt6899_probe_ctx *ctx)
{
	unsigned int missing = 0;

	if (!ctx) {
		missing = UFS_MT6899_MISSING_ALL;
	} else {
		if (!ctx->node_available)
			missing |= UFS_MT6899_MISSING_NODE_AVAILABLE;
		if (ctx->reg_cells != 4)
			missing |= UFS_MT6899_MISSING_REG;
		if (ctx->irq_cells != 27)
			missing |= UFS_MT6899_MISSING_IRQS;
		if (!ctx->has_phys)
			missing |= UFS_MT6899_MISSING_PHYS;
		if (!ctx->phy_name_ok)
			missing |= UFS_MT6899_MISSING_PHY_NAME;
		if (!ctx->has_clocks)
			missing |= UFS_MT6899_MISSING_CLOCKS;
		if (!ctx->has_resets)
			missing |= UFS_MT6899_MISSING_RESETS;
		if (!ctx->phy_validated)
			missing |= UFS_MT6899_MISSING_PHY_PROVIDER;
		if (!ctx->clock_validated)
			missing |= UFS_MT6899_MISSING_CLOCK_PROVIDER;
		if (!ctx->reset_validated)
			missing |= UFS_MT6899_MISSING_RESET_PROVIDER;
		if (!ctx->supply_validated)
			missing |= UFS_MT6899_MISSING_SUPPLY_PROVIDER;
	}
	return missing;
}

/*
 * Operation gate: fail-closed for everything.
 * Mutating ops (and anything unknown) get -EPERM so a future caller
 * cannot mistake rejection for a transient/absent-device retry;
 * even reads get -ENODEV because the device is never brought up.
 * Link start, power-mode change and provisioning are mutating
 * for this purpose: no link or power state may change either.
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
	case UFS_MT6899_OP_POWER_MODE:
	case UFS_MT6899_OP_LINK_START:
	case UFS_MT6899_OP_PROVISION:
	case UFS_MT6899_OP_UNKNOWN:
	default:
		return -EPERM;
	}
}

/*
 * Context-aware probe gate: incomplete DT/providers is -EINVAL
 * (a description bug, not a retryable absence); a complete
 * context still gets -ENODEV because the device lock is shut.
 * There is no context for which this succeeds while HW=0.
 */
static inline int
ufs_mt6899_probe_gate_ctx(const struct ufs_mt6899_probe_ctx *ctx)
{
	return ufs_mt6899_validate_probe_ctx(ctx) ? -EINVAL : -ENODEV;
}

#endif /* _UFS_MT6899_GATE_H */
