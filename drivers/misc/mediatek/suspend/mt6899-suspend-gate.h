/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MT6899 (rodin) system-suspend fail-closed gate -- pure logic.
 *
 * HW=0 NAO-FLASHABLE. Single decision point for the suspend
 * skeleton, mirroring drivers/ufs/host/ufs-mt6899-gate.h: no SPM/
 * SCP sequencing, no wakeup source and no PSCI CPU_SUSPEND path
 * exists or is proven, so every entry point refuses and .valid
 * rejects every state. Nothing here registers ops, arms wakeup
 * or touches hardware; the .c only delegates to these helpers.
 *
 * State domain: values mirror enum suspend_state in
 * include/linux/suspend.h (PM_SUSPEND_ON..PM_SUSPEND_MEM); the
 * .c pins the mirror with static_assert under __KERNEL__. A
 * known state is -EOPNOTSUPP (real state, unimplemented here);
 * a value outside the domain is -EINVAL (corrupt description,
 * not a retryable absence), the same distinction the UFS probe
 * gate makes between incomplete context and locked device.
 * There is no state for which any helper succeeds while HW=0.
 */
#ifndef _MT6899_SUSPEND_GATE_H
#define _MT6899_SUSPEND_GATE_H

#ifdef __KERNEL__
#include <linux/errno.h>
#else
#include <errno.h>
#endif

/* Compile-time lock: flipping this must break the build. */
#define MT6899_SUSPEND_ENABLED 0
#if MT6899_SUSPEND_ENABLED
#error "MT6899 suspend is locked: fail-closed skeleton, HW=0"
#endif

enum mt6899_suspend_state {
	MT6899_SUSPEND_ON = 0,
	MT6899_SUSPEND_FREEZE,
	MT6899_SUSPEND_STANDBY,
	MT6899_SUSPEND_MEM,
};

static inline int mt6899_suspend_state_known(int state)
{
	return state >= MT6899_SUSPEND_ON &&
		state <= MT6899_SUSPEND_MEM;
}

/* .valid: reject every state, known or not (bool return). */
static inline int mt6899_suspend_gate_valid(int state)
{
	(void)state;
	return 0;
}

/* .begin/.enter: known state unimplemented, garbage invalid. */
static inline int mt6899_suspend_gate_begin(int state)
{
	return mt6899_suspend_state_known(state) ?
		-EOPNOTSUPP : -EINVAL;
}

static inline int mt6899_suspend_gate_enter(int state)
{
	return mt6899_suspend_state_known(state) ?
		-EOPNOTSUPP : -EINVAL;
}

/* .prepare: no state to validate, still refuses. */
static inline int mt6899_suspend_gate_prepare(void)
{
	return -EOPNOTSUPP;
}

/* Probe gate: unconditional. Callers must propagate this. */
static inline int mt6899_suspend_gate_probe(void)
{
	return -EOPNOTSUPP;
}

#endif /* _MT6899_SUSPEND_GATE_H */
