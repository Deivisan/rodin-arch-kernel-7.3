/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Rodin (MT6899) MT6368 codec + AW882xx smart-PA: fail-closed policy.
 *
 * HW=0, NAO-FLASHABLE.  Shared by the two skeleton drivers and the
 * userspace mock test.  Deliberately no success path: incomplete
 * facts yield -ENODEV, complete facts yield -EOPNOTSUPP until a reviewed
 * data path exists in a later, separately authorised change.
 * Returning 0 here would be a bug (negative-mutation tested).
 *
 * Hard rule: no DL0 playback, no FS19xx/AW882xx amp enable until
 * Deivison re-authorises that path by name.  Nothing in this lane
 * maps registers, acquires clocks/regulators, or registers with
 * ASoC; the AW882xx I2C address and the MT6368 codec register map
 * are unconfirmed on rodin and are not invented here.
 */
#ifndef RODIN_MT6368_AW882XX_H
#define RODIN_MT6368_AW882XX_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#endif

enum rodin_audio_part {
	RODIN_AUDIO_PART_MT6368_CODEC = 0,
	RODIN_AUDIO_PART_AW882XX_AMP = 1,
};

struct rodin_audio_part_facts {
	enum rodin_audio_part part;
	bool node_enabled;
	bool has_provider;	/* AFE/codec phandle present in DT */
	bool has_reg;		/* reg present (value never read) */
	bool has_supply;	/* supply phandle present (never acquired) */
};

static inline int
rodin_audio_part_decision(const struct rodin_audio_part_facts *facts)
{
	if (!facts || !facts->node_enabled)
		return -ENODEV;
	if (facts->part != RODIN_AUDIO_PART_MT6368_CODEC &&
	    facts->part != RODIN_AUDIO_PART_AW882XX_AMP)
		return -ENODEV;
	if (!facts->has_provider || !facts->has_reg || !facts->has_supply)
		return -ENODEV;

	/* Facts complete, but no data path is implemented yet. */
	return -EOPNOTSUPP;
}

static inline bool
rodin_audio_part_may_register(const struct rodin_audio_part_facts *facts)
{
	return rodin_audio_part_decision(facts) == 0;
}

#endif /* RODIN_MT6368_AW882XX_H */
