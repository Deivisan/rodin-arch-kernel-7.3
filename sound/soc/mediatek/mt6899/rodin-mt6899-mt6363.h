/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Rodin (MT6899 + MT6363) audio: fail-closed probe policy.
 *
 * This header is the single decision point shared by the kernel
 * driver and the userspace mock test.  It deliberately has no
 * success path: missing facts yield -ENODEV and complete facts
 * yield -EOPNOTSUPP until a reviewed data path exists in a later,
 * separately authorised change.  Returning 0 here would be a bug
 * and is covered by a negative-mutation test.
 */
#ifndef RODIN_MT6899_MT6363_H
#define RODIN_MT6899_MT6363_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#endif

struct rodin_audio_probe_facts {
	bool node_enabled;
	bool has_provider;
	bool has_reg;
	bool has_clocks;
};

static inline int
rodin_audio_probe_decision(const struct rodin_audio_probe_facts *facts)
{
	if (!facts || !facts->node_enabled)
		return -ENODEV;
	if (!facts->has_provider || !facts->has_reg || !facts->has_clocks)
		return -ENODEV;

	/* Provider present, but no data path is implemented yet. */
	return -EOPNOTSUPP;
}

static inline bool
rodin_audio_may_register(const struct rodin_audio_probe_facts *facts)
{
	return rodin_audio_probe_decision(facts) == 0;
}

#endif /* RODIN_MT6899_MT6363_H */
