/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MT6899 (rodin) watchdog gate -- fail-closed, host-testable.
 *
 * NAO-FLASHABLE, HW=0.  Single decision point for the skeleton in
 * mtk-wdt-mt6899-rodin.c: the watchdog is never armed, petted,
 * stopped or reset from here, no timeout/pretimeout/nowayout value
 * exists, and probe has no success path.  Policy (issue #42,
 * docs/swarm/w9-73-watchdog9.md): nowayout is UNDECIDED, the
 * bootloader handoff (armed or not, with what timeout) is unknown,
 * clocks/IRQ are undescribed in the binding, and no pet path is
 * proven -- so the only safe policy is never-arm.  Deciding
 * nowayout after arming would be irreversible if it turned out
 * to be on; that decision, with a primary source, comes first.
 *
 * Drift vs refusal, mirroring the NFC/fingerprint gates: the
 * exact disabled vendor identity is -ENODEV (honest skeleton
 * refusal); anything else -- status flipped, clocks/IRQ/timeout
 * suddenly described, a claim of HW validation or known handoff
 * -- is -EINVAL, so a future DT edit cannot silently look like
 * the honest node.  There is deliberately no return 0.
 *
 * Adding a success path needs, together: primary-source clocks/
 * IRQ/timeout, known bootloader handoff, a recorded nowayout
 * decision, a proven pet path, an authorised HW window and
 * Deivison's explicit OK naming the hardware step.
 */
#ifndef MTK_WDT_MT6899_RODIN_GATE_H
#define MTK_WDT_MT6899_RODIN_GATE_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/string.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <string.h>
/* Tipo kernel no host (u64: 8 bytes). */
typedef unsigned long long u64;
#endif

/* Compile-time locks: flipping one must break the build. */
#define MT6899_WDT_ARM_ENABLED 0
#if MT6899_WDT_ARM_ENABLED
#error "MT6899 WDT arm path is locked: fail-closed skeleton, HW=0"
#endif
#define MT6899_WDT_RESET_ENABLED 0
#if MT6899_WDT_RESET_ENABLED
#error "MT6899 WDT reset path is locked: fail-closed skeleton, HW=0"
#endif
/* nowayout undecided (null in the swarm model), never a default. */
#define MT6899_WDT_NOWAYOUT_DECIDED 0
#if MT6899_WDT_NOWAYOUT_DECIDED
#error "MT6899 WDT nowayout is undecided: decide before any arm"
#endif

/* Identity from the binding + mt6899.dtsi watchdog@1c00b000. */
#define MT6899_WDT_COMPAT "mediatek,mt6899-wdt"
#define MT6899_WDT_REG_BASE 0x1c00b000ULL
#define MT6899_WDT_REG_SIZE 0x100ULL

enum mt6899_wdt_op {
	MT6899_WDT_OP_ARM = 0,
	MT6899_WDT_OP_PET,
	MT6899_WDT_OP_STOP,
	MT6899_WDT_OP_SET_TIMEOUT,
	MT6899_WDT_OP_SET_PRETIMEOUT,
	MT6899_WDT_OP_SET_NOWAYOUT,
	MT6899_WDT_OP_RESET,
	MT6899_WDT_OP_REGISTER,
	MT6899_WDT_OP_UNKNOWN,
};

/*
 * Every operation is refused with -EPERM, including stop/disarm:
 * with the handoff unknown we cannot claim the WDT is ours to
 * stop, and a "successful" stop would be a lie about hardware
 * state.  Unknown/out-of-enum ops fail closed the same way.
 */
static inline int mt6899_wdt_gate_check(enum mt6899_wdt_op op)
{
	switch (op) {
	case MT6899_WDT_OP_ARM:
	case MT6899_WDT_OP_PET:
	case MT6899_WDT_OP_STOP:
	case MT6899_WDT_OP_SET_TIMEOUT:
	case MT6899_WDT_OP_SET_PRETIMEOUT:
	case MT6899_WDT_OP_SET_NOWAYOUT:
	case MT6899_WDT_OP_RESET:
	case MT6899_WDT_OP_REGISTER:
	case MT6899_WDT_OP_UNKNOWN:
	default:
		return -EPERM;
	}
}

struct mt6899_wdt_gate_data {
	const char *compatible;
	const char *status;	/* DT status string, NULL if absent */
	u64 reg_base;
	u64 reg_size;
	bool wiring_described;	/* clocks/irq/timeout/nowayout/... */
	bool hw_validated;
	bool handoff_known;
};

/* Probe gate: drift is -EINVAL, exact disabled identity -ENODEV. */
static inline int
mt6899_wdt_probe_gate(const struct mt6899_wdt_gate_data *data)
{
	if (!data || !data->compatible || !data->status)
		return -EINVAL;
	if (data->hw_validated || data->handoff_known ||
	    data->wiring_described)
		return -EINVAL;
	if (strcmp(data->compatible, MT6899_WDT_COMPAT))
		return -EINVAL;
	if (strcmp(data->status, "disabled"))
		return -EINVAL;
	if (data->reg_base != MT6899_WDT_REG_BASE ||
	    data->reg_size != MT6899_WDT_REG_SIZE)
		return -EINVAL;

	/* Identity exact, policy never-arm: refuse the bind. */
	return -ENODEV;
}

#endif /* MTK_WDT_MT6899_RODIN_GATE_H */
