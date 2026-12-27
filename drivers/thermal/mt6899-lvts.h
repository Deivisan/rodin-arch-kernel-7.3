/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 LVTS thermal sensor (rodin) -- driver data,
 * fail-closed skeleton.
 *
 * NAO-FLASHABLE, HW=0.  Facts below are only what the 7.3 tree
 * itself describes (arch/arm64/boot/dts/mediatek/mt6899.dtsi,
 * main cce2bc1): one node "mediatek,mt6899-lvts" at
 * thermal-sensor@10315000, status = "disabled",
 * #thermal-sensor-cells = <1>, four reg windows
 * (0x10315000/0x10316000/0x19004000/0x13ff0000, 0x1000 each),
 * SPIs 892/893/290/656, and 29 thermal-zones referencing
 * channels 0..28 with a single vendor trip (119000 mC,
 * hysteresis 2000 mC, polling 0).  There are zero cooling-maps.
 *
 * What the tree does NOT describe, and this header therefore
 * does not claim: clocks, resets, power-domains, and the nvmem
 * calibration cells (vendor lvts_e_data1..9 in the efuse node,
 * noted in the DTS comment but not referenced).  No register
 * offset, sensor formula, calibration decoding or channel map
 * beyond the zone numbering is known from a proven source, so
 * none is invented here.  The upstream lvts_thermal driver
 * (CONFIG_MTK_LVTS_THERMAL) has no mediatek,mt6899-lvts match;
 * this skeleton is a distinct symbol and claims only this
 * compatible, so the node can never silently bind elsewhere.
 *
 * The probe guard refuses unconditionally.  Turning this into
 * a real driver is a new, reviewed change that must, at
 * minimum: describe and prove the calibration cells and the
 * clock/reset/power providers from vendor source, prove the
 * register map and temperature conversion, HW-validate reads
 * on rodin, and get Deivison's explicit OK.  Flipping a
 * boolean here, or adding the missing DTS properties alone,
 * is deliberately NOT sufficient.
 */
#ifndef MT6899_LVTS_H
#define MT6899_LVTS_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/string.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <string.h>
#endif

#include "mt6899-lvts-gate.h"

/* Channels described by the 29 thermal-zones: 0..28, no more. */
#define MT6899_LVTS_NUM_CHANNELS 29U
/* Vendor calibration cells named in the DTS comment only. */
#define MT6899_LVTS_NUM_EFUSE_CELLS 9U

struct mt6899_lvts_data {
	/* Compatible of the single LVTS node in mt6899.dtsi. */
	const char *compatible;
	/* Reg windows described in DTS (addresses stay in DTS). */
	unsigned int num_reg_windows;
	/* Thermal-zone channels described: 0..28, i.e. 29. */
	unsigned int num_channels;
	/* No LVTS register access has been HW-validated on rodin. */
	bool hw_validated;
	/* Calibration (nvmem lvts_e_data1..9) is not described. */
	bool calibration_described;
	/* Clock/reset/power providers are not described. */
	bool providers_described;
	/* Cooling actuation is never authorised by this skeleton. */
	bool cooling_allowed;
};

static const struct mt6899_lvts_data mt6899_lvts_data = {
	.compatible = "mediatek,mt6899-lvts",
	.num_reg_windows = 4,
	.num_channels = MT6899_LVTS_NUM_CHANNELS,
	.hw_validated = false,
	.calibration_described = false,
	.providers_described = false,
	.cooling_allowed = false,
};

/*
 * Presence flags observed by probe() from the device tree only
 * (property existence; no provider is acquired and no hardware
 * is touched).  They document the gates; they cannot open them.
 */
struct mt6899_lvts_dt_presence {
	bool has_nvmem_cells;
	bool has_clocks;
	bool has_resets;
	bool has_power_domains;
};

/*
 * Fail-closed probe guard: always -ENODEV.
 *
 * Without calibration and providers a temperature reading would
 * be a fabricated number feeding a critical trip, so refusal
 * is the only honest outcome.  The final unconditional refusal
 * documents that even complete-looking DTS properties do not
 * turn this file into a thermal driver: there is no code path
 * from here to any register access, zone registration or
 * cooling device.
 */
static inline int
mt6899_lvts_probe_guard(const struct mt6899_lvts_data *data,
			const struct mt6899_lvts_dt_presence *dt)
{
	if (!data || !dt)
		return -ENODEV;
	{
		const struct mt6899_lvts_gate_data gate = {
			.compatible = data->compatible,
			.num_reg_windows = data->num_reg_windows,
			.num_channels = data->num_channels,
			.hw_validated = data->hw_validated,
			.calibration_described = data->calibration_described,
			.providers_described = data->providers_described,
			.cooling_allowed = data->cooling_allowed,
		};

		if (mt6899_lvts_identity_gate(&gate) == -EINVAL)
			return -ENODEV;
	}
	if (!data->hw_validated || !data->calibration_described ||
	    !data->providers_described || data->cooling_allowed)
		return -ENODEV;
	if (!dt->has_nvmem_cells || !dt->has_clocks ||
	    !dt->has_resets || !dt->has_power_domains)
		return -ENODEV;

	/* No proven register map or conversion: still refuse. */
	return -ENODEV;
}

/*
 * Expected vendor calibration cell names, in order.  This is a
 * name table only: no efuse provider is described in the tree,
 * no cell is ever acquired or read here, and matching names do
 * not prove calibration contents, offsets or decoding.
 */
static const char *const
mt6899_lvts_efuse_cell_names[MT6899_LVTS_NUM_EFUSE_CELLS] = {
	"lvts_e_data1", "lvts_e_data2", "lvts_e_data3",
	"lvts_e_data4", "lvts_e_data5", "lvts_e_data6",
	"lvts_e_data7", "lvts_e_data8", "lvts_e_data9",
};

/*
 * Channel gate for any future sensor read path.
 *
 * -EINVAL: no data, a channel count other than the 29 zones
 * described, or a channel outside 0..28 (a zone referencing
 * channel 29+ must never alias a real sensor).
 * -ENODEV: channel is in range but inert -- there is no proven
 * register map, calibration or HW validation, so no
 * temperature exists to report.  There is no success return.
 */
static inline int
mt6899_lvts_channel_gate(const struct mt6899_lvts_data *data,
			 unsigned int channel)
{
	if (!data || data->num_channels != MT6899_LVTS_NUM_CHANNELS)
		return -EINVAL;
	if (channel >= MT6899_LVTS_NUM_CHANNELS)
		return -EINVAL;

	return -ENODEV;
}

/*
 * Efuse-name gate over nvmem-cell-names as written in DT.
 *
 * -EINVAL: count other than 9, a NULL entry, or any name out of
 * the exact lvts_e_data1..9 order (partial, duplicated or
 * reordered calibration must never be treated as complete).
 * -ENODEV: names match exactly, but that proves nothing about
 * the efuse provider, cell contents or conversion, and this
 * skeleton reads no cell -- still refuse.  No success return.
 */
static inline int
mt6899_lvts_efuse_names_gate(const char *const *names,
			     unsigned int count)
{
	unsigned int i;

	if (!names || count != MT6899_LVTS_NUM_EFUSE_CELLS)
		return -EINVAL;
	for (i = 0; i < MT6899_LVTS_NUM_EFUSE_CELLS; i++) {
		if (!names[i] ||
		    strcmp(names[i], mt6899_lvts_efuse_cell_names[i]))
			return -EINVAL;
	}

	return -ENODEV;
}

/*
 * Efuse presence gate: cross-checks the two calibration
 * properties against each other, which the name gate alone
 * cannot.  @count is the raw of_property_count_strings()
 * result for "nvmem-cell-names" (-EINVAL when absent).
 *
 * -ENODATA: neither property present -- calibration simply
 *           not described (the current DTS).  Distinct from
 *           an exact match, so the probe log never reads a
 *           missing calibration as a proven one.
 * -EINVAL:  partial/malformed description: cells without
 *           names, names without cells, an empty name list
 *           (count 0), more names than the 9 vendor cells,
 *           an unreadable name list, or names failing the
 *           exact lvts_e_data1..9 gate.
 * -ENODEV:  cells present and names exact -- still inert:
 *           no cell is acquired or read, contents/offsets/
 *           decoding are unproven, probe still refuses.
 * There is no success return.
 */
static inline int
mt6899_lvts_efuse_presence_gate(bool has_nvmem_cells, int count,
				const char *const *names)
{
	if (count == -EINVAL && !has_nvmem_cells)
		return -ENODATA;
	if (!has_nvmem_cells || count <= 0)
		return -EINVAL;
	return mt6899_lvts_efuse_names_gate(names,
					    (unsigned int)count);
}

#endif /* MT6899_LVTS_H */
