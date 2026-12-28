// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 LVTS thermal sensor skeleton (rodin) --
 * fail-closed.
 *
 * NAO-FLASHABLE, HW=0, node disabled in DTS.  This driver
 * exists so "mediatek,mt6899-lvts" is claimed by an explicit
 * refusal instead of silently falling through to a vendor
 * module or to the upstream lvts_thermal driver, which has no
 * MT6899 match.
 *
 * Deliberately absent, and not to be added without the gates
 * in mt6899-lvts.h: mapping the reg windows, any register read
 * or write, clock/reset/power-domain acquisition, nvmem
 * calibration reads, IRQ requests, thermal zone or sensor
 * registration, and every form of cooling device.  Probe only
 * inspects which provider/calibration properties the device
 * tree carries (existence, never acquisition) so the refusal
 * log names what is missing, then returns -ENODEV.  No
 * temperature is ever reported: an uncalibrated number feeding
 * the described critical trip would be worse than no sensor.
 *
 * If nvmem-cell-names ever appears in DT it is only checked
 * against the exact lvts_e_data1..9 name gate (string
 * inspection, no cell acquisition or read) so a partial or
 * reordered calibration is named in the log; even an exact
 * match still refuses probe.  Likewise the channel gate in
 * the header has no success path: channels 0..28 are inert
 * and 29+ is -EINVAL, never an aliased sensor.
 */

#include <linux/errno.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include "mt6899-lvts.h"
#include "mt6899-lvts-calib.h"
#include "mt6899-lvts-convert.h"
#include "mt6899-lvts-arm.h"

static int mt6899_lvts_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	const struct mt6899_lvts_data *data;
	const char *efuse_names[MT6899_LVTS_NUM_EFUSE_CELLS] = { NULL };
	int efuse_count, efuse_gate;
	int calib_gate;
	int provider_gate;
	int arm_gate;
	struct mt6899_lvts_arm_state arm_state = { true, true };
	mt6899_lvts_s32 scratch = 0;
	int i;
	struct mt6899_lvts_dt_presence dt = {
		.has_nvmem_cells =
			of_property_present(dev->of_node, "nvmem-cells"),
		.has_clocks =
			of_property_present(dev->of_node, "clocks"),
		.has_resets =
			of_property_present(dev->of_node, "resets"),
		.has_power_domains =
			of_property_present(dev->of_node, "power-domains"),
	};

	data = of_device_get_match_data(dev);

	/*
	 * Name inspection only: count/read the DT strings, never
	 * acquire or read an nvmem cell.  More names than the 9
	 * vendor cells is a mismatch by count alone.
	 */
	efuse_count = of_property_count_strings(dev->of_node,
						"nvmem-cell-names");
	if (efuse_count > 0 &&
	    efuse_count <= (int)MT6899_LVTS_NUM_EFUSE_CELLS) {
		for (i = 0; i < efuse_count; i++) {
			if (of_property_read_string_index(dev->of_node,
							  "nvmem-cell-names", i,
							  &efuse_names[i]))
				efuse_names[i] = NULL;
		}
	}
	/*
	 * Presence gate, not just names: absent calibration is
	 * -ENODATA, partial/malformed (incl. empty name list) is
	 * -EINVAL, exact names still -ENODEV.  No success path.
	 */
	efuse_gate = mt6899_lvts_efuse_presence_gate(dt.has_nvmem_cells,
						     efuse_count,
						     efuse_names);

	/*
	 * Calibration proof gate, wired into probe (it was an
	 * orphan header no caller consulted).  No cell is read
	 * and no coefficient exists in the tree, so the proof
	 * is absent by construction: NULL lengths/words/proof
	 * must refuse, never fall back to a default.  Any
	 * refusal here refuses probe outright; even a future
	 * structurally proven set still hits -ENODEV in the
	 * gate and in the probe guard below.
	 */
	calib_gate = mt6899_lvts_calib_enable_gate(NULL, NULL, NULL);

	/*
	 * Channel provider gate, wired into probe (the convert
	 * header was an orphan no caller consulted).  No
	 * coefficient table, calibration proof or raw reading
	 * exists, so this must refuse; even a future exact
	 * 29-entry table with proven calibration still hits
	 * -ENODEV inside the provider and delivers nothing.
	 */
	{
		const struct mt6899_lvts_gate_data gate = {
			.compatible = data ? data->compatible : NULL,
			.num_reg_windows =
				data ? data->num_reg_windows : 0,
			.num_channels = data ? data->num_channels : 0,
			.hw_validated =
				data ? data->hw_validated : false,
			.calibration_described =
				data ? data->calibration_described :
				       false,
			.providers_described =
				data ? data->providers_described :
				       false,
			.cooling_allowed =
				data ? data->cooling_allowed : false,
		};

		provider_gate =
			mt6899_lvts_provider_channel_raw_to_mc(data ? &gate : NULL, 0,
							       NULL, NULL, NULL, NULL,
							       0, 0, &scratch);
	}

	/*
	 * Arming gate: without proven calibration there is no
	 * thermal protection from this sensor, so no trip and
	 * no cooling may be armed.  The gate must refuse with
	 * -EOPNOTSUPP and force the state disarmed; a claimed
	 * calibration would still refuse (no HW proof).
	 */
	{
		const struct mt6899_lvts_arm_request arm_req = {
			.calibration_proven = calib_gate == 0,
			.hw_validated = data ? data->hw_validated : false,
			.cooling_requested = false,
			.channel = 0,
			.trip_mc = 119000,
			.hysteresis_mc = 2000,
		};

		arm_gate = mt6899_lvts_arm_gate(&arm_req, &arm_state);
	}

	dev_err(dev,
		"MT6899 LVTS not HW-validated on rodin (nvmem-cells=%d clocks=%d resets=%d power-domains=%d efuse-names=%d efuse-gate=%d calib-gate=%d provider-gate=%d arm-gate=%d trip-armed=%d cooling-armed=%d); refusing to probe (fail-closed, no thermal sensor)\n",
		dt.has_nvmem_cells, dt.has_clocks, dt.has_resets,
		dt.has_power_domains, efuse_count, efuse_gate,
		calib_gate, provider_gate, arm_gate,
		arm_state.trip_armed, arm_state.cooling_armed);

	/*
	 * Every gate computed above must refuse probe, efuse
	 * included: a partial/mismatched calibration description
	 * (-ENODATA/-EINVAL) was log-only while calib/provider
	 * returned -ENODEV, so the day either gained a success
	 * path a bad efuse description would sail through.
	 */
	if (efuse_gate)
		return -ENODEV;
	if (calib_gate)
		return -ENODEV;
	if (provider_gate)
		return -ENODEV;
	if (arm_gate || arm_state.trip_armed ||
	    arm_state.cooling_armed)
		return -ENODEV;
	return mt6899_lvts_probe_guard(data, &dt);
}

static const struct of_device_id mt6899_lvts_of_match[] = {
	{ .compatible = "mediatek,mt6899-lvts",
	  .data = &mt6899_lvts_data },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6899_lvts_of_match);

static struct platform_driver mt6899_lvts_driver = {
	.probe = mt6899_lvts_probe,
	.driver = {
		.name = "mt6899-lvts",
		.of_match_table = mt6899_lvts_of_match,
	},
};
module_platform_driver(mt6899_lvts_driver);

MODULE_DESCRIPTION("MediaTek MT6899 LVTS thermal skeleton (fail-closed)");
MODULE_AUTHOR("Deivinho (Muse) <deivinho@muse.ai>");
MODULE_LICENSE("GPL");
