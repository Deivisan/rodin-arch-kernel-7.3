/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 LVTS (rodin) -- identity gate, fail-closed.
 *
 * NAO-FLASHABLE, HW=0.  The existing probe guard in
 * mt6899-lvts.h refuses unconditionally, but it never checks
 * that the match data it was handed actually describes this
 * device: a wrong compatible, a reg-window count other than
 * the four windows in mt6899.dtsi, or a channel count other
 * than the 29 described thermal-zones would sail through to
 * the final -ENODEV indistinguishable from the real node.
 * That matters the day someone replaces the final refusal
 * with a real probe: identity must be proven before any
 * other gate is even consulted.
 *
 * This gate therefore validates identity first and has no
 * success path either:
 *   -EINVAL: NULL data/compatible, compatible other than
 *            "mediatek,mt6899-lvts", num_reg_windows != 4,
 *            or num_channels != 29.
 *   -ENODEV: identity exact, but still inert -- no proven
 *            register map, calibration or HW validation.
 * There is deliberately no return 0.  Adding one requires
 * the reviewed gates in mt6899-lvts.h plus Deivison's OK.
 */
#ifndef MT6899_LVTS_GATE_H
#define MT6899_LVTS_GATE_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/string.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <string.h>
#endif

#define MT6899_LVTS_GATE_COMPATIBLE "mediatek,mt6899-lvts"
#define MT6899_LVTS_GATE_NUM_REG_WINDOWS 4U
#define MT6899_LVTS_GATE_NUM_CHANNELS 29U

struct mt6899_lvts_gate_data {
	const char *compatible;
	unsigned int num_reg_windows;
	unsigned int num_channels;
	bool hw_validated;
	bool calibration_described;
	bool providers_described;
	bool cooling_allowed;
};

static inline int
mt6899_lvts_identity_gate(const struct mt6899_lvts_gate_data *data)
{
	if (!data || !data->compatible)
		return -EINVAL;
	if (strcmp(data->compatible, MT6899_LVTS_GATE_COMPATIBLE))
		return -EINVAL;
	if (data->num_reg_windows != MT6899_LVTS_GATE_NUM_REG_WINDOWS)
		return -EINVAL;
	if (data->num_channels != MT6899_LVTS_GATE_NUM_CHANNELS)
		return -EINVAL;
	if (data->hw_validated || data->calibration_described ||
	    data->providers_described || data->cooling_allowed)
		return -EINVAL;

	/* Identity exact, still no sensor: refuse. */
	return -ENODEV;
}

#endif /* MT6899_LVTS_GATE_H */
