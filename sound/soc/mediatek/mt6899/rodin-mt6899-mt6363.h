/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Rodin (MT6899 + MT6363) audio machine: fail-closed probe policy.
 *
 * This header is the machine decision point shared by the kernel
 * driver and the host test.  It deliberately has no success
 * path: missing facts yield -ENODEV, a dai-link or audio-routing
 * property yields -EPERM (arming attempt), and complete facts
 * yield -EOPNOTSUPP until a reviewed data path exists in a
 * later, separately authorised change.  Playback/DAPM/power go
 * through the shared gate in rodin-mt6368-aw882xx.h, which the
 * compile-only codec/amp objects already build in CI.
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

#include "rodin-mt6368-aw882xx.h"

struct rodin_audio_probe_facts {
	bool node_enabled;
	bool has_provider;
	bool has_reg;
	bool has_clocks;
	bool has_dai_link;
	bool has_audio_routing;
};

static inline int
rodin_audio_probe_decision(const struct rodin_audio_probe_facts *facts)
{
	if (!facts)
		return -ENODEV;
	/* Arming dominates disabled, as in the shared gate. */
	if (facts->has_dai_link || facts->has_audio_routing)
		return -EPERM;
	if (!facts->node_enabled)
		return -ENODEV;
	if (!facts->has_provider || !facts->has_reg || !facts->has_clocks)
		return -ENODEV;

	/* Provider present, but no data path is implemented yet. */
	return -EOPNOTSUPP;
}

/*
 * Machine view of the shared gate: same -EPERM playback/amp and
 * -EOPNOTSUPP DAPM/power/link outcomes, mapped from machine
 * facts.  No operation succeeds, whatever the tree claims.
 */
static inline int
rodin_audio_machine_gate(enum rodin_audio_op op,
			 const struct rodin_audio_probe_facts *facts)
{
	struct rodin_audio_part_facts part = {
		.part = RODIN_AUDIO_PART_MT6899_MT6363_MACHINE,
		.node_enabled = facts && facts->node_enabled,
		.has_provider = facts && facts->has_provider,
		.has_reg = facts && facts->has_reg,
		.has_supply = facts && facts->has_clocks,
		.has_dai_link = facts && facts->has_dai_link,
		.has_audio_routing = facts && facts->has_audio_routing,
	};

	return rodin_audio_gate(op, &part);
}

static inline bool
rodin_audio_may_register(const struct rodin_audio_probe_facts *facts)
{
	return rodin_audio_probe_decision(facts) == 0;
}

#endif /* RODIN_MT6899_MT6363_H */
