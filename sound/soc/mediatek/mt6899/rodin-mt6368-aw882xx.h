/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Rodin (MT6899) audio: fail-closed policy + enumeration gate.
 *
 * HW=0, NAO-FLASHABLE.  Shared by the MT6368 codec, AW882xx amp
 * and MT6899/MT6363 machine skeleton drivers and the host test.
 * Deliberately no success path: incomplete facts yield -ENODEV,
 * complete facts yield -EOPNOTSUPP until a reviewed data path
 * exists in a later, separately authorised change.  Returning
 * success here would be a bug (negative-mutation tested).
 *
 * Hard rule: no DL0 playback, no FS19xx/AW882xx amp enable until
 * Deivison re-authorises that path by name.  Enumeration below
 * is pure counting of the compatibles already described in this
 * tree; it touches no hardware, acquires no clock, regulator,
 * DMA or IRQ, and registers nothing with ASoC.  Every playback,
 * capture and amp-enable operation is -EPERM by construction,
 * and every DAPM/power, clock, regulator and link operation is
 * -EOPNOTSUPP/-ENODEV, whatever the device tree claims.  The
 * AW882xx I2C address and the MT6368 codec register map are
 * unconfirmed on rodin and are not invented here.
 */
#ifndef RODIN_MT6368_AW882XX_H
#define RODIN_MT6368_AW882XX_H

#ifdef __KERNEL__
#include <linux/array_size.h>
#include <linux/errno.h>
#include <linux/of.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <stddef.h>
#endif

enum rodin_audio_part {
	RODIN_AUDIO_PART_MT6368_CODEC = 0,
	RODIN_AUDIO_PART_AW882XX_AMP = 1,
	RODIN_AUDIO_PART_MT6899_AFE = 2,
	RODIN_AUDIO_PART_MT6899_MT6363_MACHINE = 3,
};

enum rodin_audio_op {
	RODIN_AUDIO_OP_PROBE = 0,
	RODIN_AUDIO_OP_PLAYBACK,
	RODIN_AUDIO_OP_CAPTURE,
	RODIN_AUDIO_OP_DAPM_POWER,
	RODIN_AUDIO_OP_AMP_ENABLE,
	RODIN_AUDIO_OP_LINK_REGISTER,
	RODIN_AUDIO_OP_CLOCK_ENABLE,
	RODIN_AUDIO_OP_REGULATOR_ENABLE,
};

struct rodin_audio_part_facts {
	enum rodin_audio_part part;
	bool node_enabled;
	bool has_provider;	/* AFE/codec phandle present in DT */
	bool has_reg;		/* reg present (value never read) */
	bool has_supply;	/* supply phandle present (never acquired) */
	bool has_dai_link;	/* dai-link present: arming attempt */
	bool has_audio_routing;	/* audio-routing present: idem */
};

#ifdef __KERNEL__
/*
 * In ASoC device trees a dai-link is a child node, not a
 * property, so device_property_present(dev, "dai-link") alone
 * misses the standard simple-card shape and the arming fact
 * would read false on a tree that carries a link.  Presence
 * only: the child is never populated, parsed or registered.
 */
static inline bool
rodin_audio_has_link_child(const struct device_node *np)
{
	struct device_node *child;

	if (!np)
		return false;
	child = of_get_child_by_name(np, "dai-link");
	if (!child)
		child = of_get_child_by_name(np, "dai-links");
	if (child)
		of_node_put(child);
	return !!child;
}
#endif

/*
 * Enumeration table: exactly the audio compatibles this tree
 * already carries (AFE, codec, amp, machine x2).  Adding an
 * entry means inventing a compatible, which this lane must not
 * do; check-rodin-audio-machine-gate.py pins the set.  Neither
 * playback nor power is ever allowed for any entry.
 */
struct rodin_audio_enum_entry {
	enum rodin_audio_part part;
	const char *compatible;
	bool may_playback;
	bool may_power;
};

static const struct rodin_audio_enum_entry rodin_audio_enum_table[] = {
	{ RODIN_AUDIO_PART_MT6899_AFE, "mediatek,mt6899-sound",
	  false, false },
	{ RODIN_AUDIO_PART_MT6368_CODEC, "mediatek,mt6368-codec-rodin",
	  false, false },
	{ RODIN_AUDIO_PART_AW882XX_AMP, "awinic,aw882xx-rodin",
	  false, false },
	{ RODIN_AUDIO_PART_MT6899_MT6363_MACHINE,
	  "mediatek,mt6899-mt6363-audio-rodin", false, false },
	{ RODIN_AUDIO_PART_MT6899_MT6363_MACHINE,
	  "mediatek,mt6363-codec-rodin", false, false },
};

#ifndef ARRAY_SIZE
#define ARRAY_SIZE(arr) (sizeof(arr) / sizeof((arr)[0]))
#endif

#define RODIN_AUDIO_ENUM_COUNT ARRAY_SIZE(rodin_audio_enum_table)

static inline const struct rodin_audio_enum_entry *
rodin_audio_enum_entry(unsigned int index)
{
	if (index >= RODIN_AUDIO_ENUM_COUNT)
		return NULL;
	return &rodin_audio_enum_table[index];
}

/*
 * Pure enumeration: returns the entry count, or -EPERM when the
 * caller reports dai-links (a link is a playback path, and any
 * dai-link count above zero is an arming attempt).  No hardware
 * is read and nothing is registered, whatever facts say.
 */
static inline int
rodin_audio_enumerate(const struct rodin_audio_part_facts *facts,
		      unsigned int dai_link_count)
{
	if (dai_link_count != 0)
		return -EPERM;
	if (facts && (facts->has_dai_link || facts->has_audio_routing))
		return -EPERM;
	return (int)RODIN_AUDIO_ENUM_COUNT;
}

static inline int
rodin_audio_part_decision(const struct rodin_audio_part_facts *facts)
{
	if (!facts)
		return -ENODEV;
	/*
	 * Arming dominates: a dai-link/routing on a disabled node
	 * or an unknown part is still a playback-path attempt
	 * (-EPERM), not a plain missing device (-ENODEV) that a
	 * later enable flip could silently inherit.
	 */
	if (facts->has_dai_link || facts->has_audio_routing)
		return -EPERM;
	if (!facts->node_enabled)
		return -ENODEV;
	if (facts->part != RODIN_AUDIO_PART_MT6368_CODEC &&
	    facts->part != RODIN_AUDIO_PART_AW882XX_AMP &&
	    facts->part != RODIN_AUDIO_PART_MT6899_AFE &&
	    facts->part != RODIN_AUDIO_PART_MT6899_MT6363_MACHINE)
		return -ENODEV;
	if (!facts->has_provider || !facts->has_reg || !facts->has_supply)
		return -ENODEV;

	/* Facts complete, but no data path is implemented yet. */
	return -EOPNOTSUPP;
}

/*
 * The gate every probe calls.  Playback, capture and amp enable
 * are forbidden outright (-EPERM, hard rule above) even with
 * complete-looking facts and even with no facts at all; DAPM
 * power, clock, regulator and link registration have no
 * implementation to run (-EOPNOTSUPP with complete facts,
 * -ENODEV without).  There is no operation that succeeds.
 */
static inline int
rodin_audio_gate(enum rodin_audio_op op,
		 const struct rodin_audio_part_facts *facts)
{
	switch (op) {
	case RODIN_AUDIO_OP_PLAYBACK:
	case RODIN_AUDIO_OP_CAPTURE:
	case RODIN_AUDIO_OP_AMP_ENABLE:
		return -EPERM;
	case RODIN_AUDIO_OP_DAPM_POWER:
	case RODIN_AUDIO_OP_LINK_REGISTER:
	case RODIN_AUDIO_OP_CLOCK_ENABLE:
	case RODIN_AUDIO_OP_REGULATOR_ENABLE:
		if (rodin_audio_part_decision(facts) == -EPERM)
			return -EPERM;
		if (rodin_audio_part_decision(facts) == -ENODEV)
			return -ENODEV;
		return -EOPNOTSUPP;
	case RODIN_AUDIO_OP_PROBE:
		return rodin_audio_part_decision(facts);
	default:
		if (facts && (facts->has_dai_link ||
			      facts->has_audio_routing))
			return -EPERM;
		return -ENODEV;
	}
}

static inline bool
rodin_audio_part_may_register(const struct rodin_audio_part_facts *facts)
{
	return rodin_audio_part_decision(facts) == 0;
}

static inline bool
rodin_audio_may_playback(const struct rodin_audio_part_facts *facts)
{
	(void)facts;
	return false;
}

#endif /* RODIN_MT6368_AW882XX_H */
