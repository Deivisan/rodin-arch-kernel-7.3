/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6375 charger (rodin / MT6899) -- driver-data, fail-closed.
 *
 * NAO-FLASHABLE, HW=0.  This header is the single source of the
 * (non-)capabilities claimed for the charger child node
 * "mediatek,mt6375-chg" described, disabled, in
 * arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi
 * (parent MFD "mediatek,mt6375" at I2C 0x34 on i2c5, itself
 * disabled; charger and gauge children disabled; board DTS
 * re-asserts all three disabled).
 *
 * Nothing here is a register map.  No register address, charge
 * current, CV voltage, termination current, OTG/PD limit or
 * thermal threshold is claimed, because none has been proven
 * against vendor source + hardware in the 7.3 tree.  Inventing
 * any of those numbers for a charger is how batteries get hurt.
 *
 * The probe guard below therefore refuses unconditionally.
 * Turning this skeleton into a real driver is a new, reviewed
 * change that must, at minimum: land the MT6375 MFD parent,
 * prove the register map from vendor source, HW-validate I2C
 * reads on rodin, and get Deivison's explicit OK.  Flipping a
 * boolean in this file is deliberately NOT sufficient.
 */
#ifndef CHARGER_MT6375_H
#define CHARGER_MT6375_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#endif

struct mt6375_charger_data {
	/* Compatible of the charger child node (not the MFD parent). */
	const char *compatible;
	/*
	 * I2C address of the parent MFD, recorded only so the DTS
	 * reservation (pmic@34 on i2c5) and this data cannot drift
	 * apart unnoticed.  The charger child has no reg of its own
	 * and this driver never addresses the bus.
	 */
	unsigned int parent_i2c_addr;
	/* No MT6375 register access has been HW-validated on rodin. */
	bool hw_validated;
	/* Charging actuation is never authorised by this skeleton. */
	bool actuation_allowed;
};

static const struct mt6375_charger_data mt6375_chg_data = {
	.compatible = "mediatek,mt6375-chg",
	.parent_i2c_addr = 0x34,
	.hw_validated = false,
	.actuation_allowed = false,
};

/*
 * Fail-closed probe guard: always -ENODEV.
 *
 * The data checks document the gates; the final unconditional
 * refusal documents that even a future data edit does not turn
 * this file into a charger driver.  There is no code path from
 * here to any bus transaction or charging decision.
 */
static inline int
mt6375_charger_probe_guard(const struct mt6375_charger_data *data)
{
	if (!data || !data->hw_validated || !data->actuation_allowed)
		return -ENODEV;

	/* No proven register map: still refuse. */
	return -ENODEV;
}

#endif /* CHARGER_MT6375_H */
