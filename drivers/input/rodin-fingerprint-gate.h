/* SPDX-License-Identifier: GPL-2.0 */
/*
 * rodin (MT6899) fingerprint identity gate -- fail-closed.
 *
 * NAO-FLASHABLE, HW=0.  The two compatibles below are the exact
 * vendor compatibles already carried, disabled, in
 * mt6899-fingerprint.dtsi; no vendor or model is invented here.
 * The xiaomi node carries the exact vendor values reg 0,
 * spi-max-frequency 8 MHz, netlink-event 29 and power-type 1.
 * The mediatek placeholder carries no property at all.
 *
 * This gate has no success path:
 *   -EINVAL: NULL data/compatible, a compatible other than the
 *            two vendor ones, vendor values that drift from
 *            the DTS facts above, or any claim that the part
 *            is HW-validated, that a secure-world channel is
 *            described, or that board wiring is described.
 *   -ENODEV: identity exact, but still inert.  There is no
 *            proven sensor protocol, no secure-world channel
 *            and no HW validation in the 7.3 tree, so probe
 *            must refuse rather than claim the sensor.
 * There is deliberately no return 0.  Adding one requires a
 * reviewed sensor lane plus Deivison's explicit OK naming it.
 */
#ifndef RODIN_FINGERPRINT_GATE_H
#define RODIN_FINGERPRINT_GATE_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/string.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <string.h>
#endif

#define RODIN_FP_COMPAT_XIAOMI "xiaomi,xiaomi-fp"
#define RODIN_FP_COMPAT_PLACEHOLDER "mediatek,goodix-fp"
#define RODIN_FP_SPI_MAX_FREQUENCY_HZ 8000000U
#define RODIN_FP_NETLINK_EVENT 29U
#define RODIN_FP_POWER_TYPE 1U

struct rodin_fingerprint_gate_data {
	const char *compatible;
	unsigned int spi_max_frequency_hz;
	unsigned int netlink_event;
	unsigned int power_type;
	bool hw_validated;
	bool secure_channel_described;
	bool wiring_described;
	/* reg is only judged when described, so zero-initialised
	 * callers (existing host test) keep their old verdict.
	 */
	bool reg_described;
	unsigned int reg;
	/* Both vendor compatibles on one node, or a fallback list
	 * smuggling the other identity: drift, never a choice.
	 * Zero-initialised callers keep their old verdict.
	 */
	bool ambiguous_compatible;
};

static inline int
rodin_fingerprint_identity_gate(const struct rodin_fingerprint_gate_data *data)
{
	if (!data || !data->compatible)
		return -EINVAL;
	if (data->hw_validated || data->secure_channel_described ||
	    data->wiring_described || data->ambiguous_compatible)
		return -EINVAL;
	if (!strcmp(data->compatible, RODIN_FP_COMPAT_XIAOMI)) {
		if (data->spi_max_frequency_hz !=
		    RODIN_FP_SPI_MAX_FREQUENCY_HZ)
			return -EINVAL;
		if (data->netlink_event != RODIN_FP_NETLINK_EVENT)
			return -EINVAL;
		if (data->power_type != RODIN_FP_POWER_TYPE)
			return -EINVAL;
		if (data->reg_described && data->reg != 0)
			return -EINVAL;
	} else if (!strcmp(data->compatible, RODIN_FP_COMPAT_PLACEHOLDER)) {
		/* Vendor placeholder: no property may be invented. */
		if (data->spi_max_frequency_hz || data->netlink_event ||
		    data->power_type || data->reg_described)
			return -EINVAL;
	} else {
		return -EINVAL;
	}

	/* Identity exact, still no sensor: refuse. */
	return -ENODEV;
}

#endif /* RODIN_FINGERPRINT_GATE_H */
