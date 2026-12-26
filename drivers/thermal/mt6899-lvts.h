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
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#endif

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
	.num_channels = 29,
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
	if (!data->hw_validated || !data->calibration_described ||
	    !data->providers_described || data->cooling_allowed)
		return -ENODEV;
	if (!dt->has_nvmem_cells || !dt->has_clocks ||
	    !dt->has_resets || !dt->has_power_domains)
		return -ENODEV;

	/* No proven register map or conversion: still refuse. */
	return -ENODEV;
}

#endif /* MT6899_LVTS_H */
