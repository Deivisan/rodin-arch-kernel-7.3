/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MT6899 (rodin) NFC identity/resource gate -- fail-closed,
 * host-testable.  Issue #40.
 *
 * NAO-FLASHABLE, HW=0.  The NFCC at i2c3 0x28 (vendor compatible
 * in mt6899-nfc.dtsi) is unidentified: vendor enumeration as
 * 3-0028 does not name the chip, the transport beyond that I2C
 * enumeration is unconfirmed, and no VEN/IRQ/clock/supply wiring
 * is described in 7.3.  The eSE on spi3 is a secure element,
 * never a bind or bring-up target, and nothing here may promise
 * payment, card emulation or RF activity.
 *
 * This gate therefore has NO success path.  The exact disabled
 * identity (vendor compatible, addr 0x28, I2C transport claim,
 * no described resources, no HW/payment/RF claim, and the exact
 * DT shape below) is -ENODEV;
 * every drift is -EINVAL with a reason bit in the drift mask, so
 * a future wiring/status/transport edit cannot masquerade as the
 * honest unidentified-chip refusal.  Adding a success path needs,
 * together: chip identification from a declared source, described
 * and provider-backed VEN/IRQ/clock/supply resources, a measured
 * power-off path, a real NCI transport, the eSE boundary kept
 * outside this driver, and Deivison's explicit OK naming the
 * hardware step.
 *
 * The compatible literal deliberately does NOT live in this
 * header: check-rodin-nfc-ese.py raw-scans every drivers/ file
 * and allows that literal only in the .c, the sole latent
 * binder, and the eSE literal in no drivers/ file at all.  The
 * includer defines RODIN_NFC_COMPAT before including this header
 * (the .c for the driver, the host test for itself), so bind
 * table and gate share the one literal in the .c and cannot
 * diverge.  No define, no compile: fail-closed.
 */
#ifndef NFC_MT6899_RODIN_GATE_H
#define NFC_MT6899_RODIN_GATE_H

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/string.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <string.h>
#endif

#ifndef RODIN_NFC_COMPAT
#error "define RODIN_NFC_COMPAT before including this gate"
#endif
#define RODIN_NFC_I2C_ADDR 0x28U

/* Transport is a claim, not a fact: only the vendor I2C
 * enumeration is declared; SPI/UART claims are drift until a
 * declared source confirms them.
 */
enum rodin_nfc_transport {
	RODIN_NFC_TRANSPORT_UNKNOWN = 0,
	RODIN_NFC_TRANSPORT_I2C,
	RODIN_NFC_TRANSPORT_SPI,
	RODIN_NFC_TRANSPORT_UART,
};

/* Drift reasons; mask == 0 is the exact disabled identity and
 * still refuses with -ENODEV, never success.
 */
enum rodin_nfc_drift {
	RODIN_NFC_DRIFT_NONE		= 0U,
	RODIN_NFC_DRIFT_NULL		= 1U << 0,
	RODIN_NFC_DRIFT_COMPAT		= 1U << 1,
	RODIN_NFC_DRIFT_ADDR		= 1U << 2,
	RODIN_NFC_DRIFT_TRANSPORT	= 1U << 3,
	RODIN_NFC_DRIFT_STATUS_OKAY	= 1U << 4,
	RODIN_NFC_DRIFT_HW_CLAIM	= 1U << 5,
	RODIN_NFC_DRIFT_ESE		= 1U << 6,
	RODIN_NFC_DRIFT_WIRING		= 1U << 7,
	RODIN_NFC_DRIFT_IRQ		= 1U << 8,
	RODIN_NFC_DRIFT_GPIO		= 1U << 9,
	RODIN_NFC_DRIFT_CLOCK		= 1U << 10,
	RODIN_NFC_DRIFT_SUPPLY		= 1U << 11,
	RODIN_NFC_DRIFT_PINCTRL		= 1U << 12,
	RODIN_NFC_DRIFT_FIRMWARE	= 1U << 13,
	RODIN_NFC_DRIFT_PAYMENT		= 1U << 14,
	RODIN_NFC_DRIFT_RF		= 1U << 15,
	RODIN_NFC_DRIFT_DT_SHAPE	= 1U << 16,
};

struct rodin_nfc_gate_data {
	const char *compatible;
	unsigned int i2c_addr;
	enum rodin_nfc_transport transport;
	/* Node described as available: enabling the DTS node is
	 * drift, not a step towards a working driver.
	 */
	bool status_okay;
	bool hw_validated;
	/* eSE described on/through this node: the secure element
	 * stays outside this driver, always.
	 */
	bool secure_element_described;
	/* Catch-all for wiring props outside the categories below. */
	bool wiring_described;
	bool irq_described;
	bool gpios_described;
	bool clock_described;
	bool supply_described;
	bool pinctrl_described;
	bool firmware_described;
	/* Claims no offline skeleton may make. */
	bool payment_claimed;
	bool rf_requested;
	/* Positive proof of the exact DT shape (see
	 * rodin_nfc_dt_shape_exact() below): absence of known
	 * wiring props is not proof, so the zero-initialised
	 * value is drift, never the exact identity.
	 */
	bool dt_shape_exact;
};

static inline unsigned int
rodin_nfc_drift_mask(const struct rodin_nfc_gate_data *data)
{
	unsigned int mask = 0U;

	if (!data)
		return RODIN_NFC_DRIFT_NULL;
	if (!data->compatible ||
	    strcmp(data->compatible, RODIN_NFC_COMPAT))
		mask |= RODIN_NFC_DRIFT_COMPAT;
	if (data->i2c_addr != RODIN_NFC_I2C_ADDR)
		mask |= RODIN_NFC_DRIFT_ADDR;
	if (data->transport != RODIN_NFC_TRANSPORT_I2C)
		mask |= RODIN_NFC_DRIFT_TRANSPORT;
	if (data->status_okay)
		mask |= RODIN_NFC_DRIFT_STATUS_OKAY;
	if (data->hw_validated)
		mask |= RODIN_NFC_DRIFT_HW_CLAIM;
	if (data->secure_element_described)
		mask |= RODIN_NFC_DRIFT_ESE;
	if (data->wiring_described)
		mask |= RODIN_NFC_DRIFT_WIRING;
	if (data->irq_described)
		mask |= RODIN_NFC_DRIFT_IRQ;
	if (data->gpios_described)
		mask |= RODIN_NFC_DRIFT_GPIO;
	if (data->clock_described)
		mask |= RODIN_NFC_DRIFT_CLOCK;
	if (data->supply_described)
		mask |= RODIN_NFC_DRIFT_SUPPLY;
	if (data->pinctrl_described)
		mask |= RODIN_NFC_DRIFT_PINCTRL;
	if (data->firmware_described)
		mask |= RODIN_NFC_DRIFT_FIRMWARE;
	if (data->payment_claimed)
		mask |= RODIN_NFC_DRIFT_PAYMENT;
	if (data->rf_requested)
		mask |= RODIN_NFC_DRIFT_RF;
	if (!data->dt_shape_exact)
		mask |= RODIN_NFC_DRIFT_DT_SHAPE;
	return mask;
}

/*
 * Generic property-name classifier (lane6 display+nfc).
 *
 * The .c enumerates known wiring property names, but a finite
 * list is a hole: any unlisted "avdd-supply" or singular
 * "ven-gpio" would describe real wiring while the gate still
 * reported the exact disabled identity (-ENODEV).  DT wiring
 * props follow naming conventions, so classify by suffix/prefix
 * as well: *-supply is a supply, *-gpio(s) is a GPIO,
 * pinctrl-* is pinctrl, assigned-clock* is a clock claim,
 * interrupt* is an IRQ claim, ese-.../secure-element is the eSE
 * boundary and spi-* is transport drift on this I2C node.
 * Benign identity props (compatible/reg/status) classify as no
 * drift; a NULL/empty name is wiring drift, never benign.
 * Pure and host-testable like the drift mask above.
 *
 * Exact-shape inversion (lane2): the binding defines ONLY
 * compatible/reg/status (unevaluatedProperties: false), so the
 * family lists above are not the fence -- they only name the
 * drift.  Any other property name, known family or not (a
 * vendor "nxp,ven-pin", "label", "phandle", "#address-cells",
 * a bare "supply"), is wiring drift.  A finite denylist can
 * never prove the exact disabled identity; the allowlist can.
 */
static inline bool
rodin_nfc_name_has_suffix(const char *name, size_t len,
			  const char *suffix)
{
	size_t slen = strlen(suffix);

	return len >= slen && !strcmp(name + len - slen, suffix);
}

static inline bool
rodin_nfc_name_has_prefix(const char *name, const char *prefix)
{
	return !strncmp(name, prefix, strlen(prefix));
}

static inline unsigned int
rodin_nfc_prop_drift_mask(const char *name)
{
	unsigned int mask = 0U;
	size_t len;

	if (!name || !*name)
		return RODIN_NFC_DRIFT_WIRING;
	if (!strcmp(name, "compatible") || !strcmp(name, "reg") ||
	    !strcmp(name, "status"))
		return RODIN_NFC_DRIFT_NONE;
	len = strlen(name);
	if (rodin_nfc_name_has_suffix(name, len, "-supply"))
		mask |= RODIN_NFC_DRIFT_SUPPLY;
	if (rodin_nfc_name_has_suffix(name, len, "-gpios") ||
	    rodin_nfc_name_has_suffix(name, len, "-gpio") ||
	    !strcmp(name, "gpios") || !strcmp(name, "gpio"))
		mask |= RODIN_NFC_DRIFT_GPIO;
	if (rodin_nfc_name_has_prefix(name, "pinctrl-"))
		mask |= RODIN_NFC_DRIFT_PINCTRL;
	if (rodin_nfc_name_has_prefix(name, "assigned-clock") ||
	    !strcmp(name, "clocks") || !strcmp(name, "clock-names"))
		mask |= RODIN_NFC_DRIFT_CLOCK;
	if (rodin_nfc_name_has_prefix(name, "interrupt"))
		mask |= RODIN_NFC_DRIFT_IRQ;
	if (rodin_nfc_name_has_prefix(name, "ese-") ||
	    rodin_nfc_name_has_prefix(name, "secure-element"))
		mask |= RODIN_NFC_DRIFT_ESE;
	if (rodin_nfc_name_has_prefix(name, "spi-"))
		mask |= RODIN_NFC_DRIFT_WIRING;
	if (!strcmp(name, "firmware-name"))
		mask |= RODIN_NFC_DRIFT_FIRMWARE;
	/* Wiring families the finite .c lists miss entirely
	 * (clock-frequency, power-domain-names, dma-channels,
	 * iommus, operating-points-v2, nfcee-/uicc- eSE
	 * routes, thermal-sensors) or only name exactly
	 * (power-domains, dmas, resets, wakeup-source,
	 * current-speed): classify by family here so the
	 * generic sweep cannot report the exact disabled
	 * identity for a node describing real wiring.
	 */
	if (rodin_nfc_name_has_prefix(name, "clock-"))
		mask |= RODIN_NFC_DRIFT_CLOCK;
	if (rodin_nfc_name_has_prefix(name, "power-domain"))
		mask |= RODIN_NFC_DRIFT_SUPPLY;
	if (rodin_nfc_name_has_prefix(name, "nfcee") ||
	    rodin_nfc_name_has_prefix(name, "uicc"))
		mask |= RODIN_NFC_DRIFT_ESE;
	if (rodin_nfc_name_has_prefix(name, "dma-") ||
	    !strcmp(name, "dmas") ||
	    rodin_nfc_name_has_prefix(name, "iommu") ||
	    rodin_nfc_name_has_prefix(name, "operating-points") ||
	    rodin_nfc_name_has_prefix(name, "opp-") ||
	    rodin_nfc_name_has_prefix(name, "thermal-") ||
	    !strcmp(name, "resets") ||
	    !strcmp(name, "reset-names") ||
	    rodin_nfc_name_has_prefix(name, "wakeup") ||
	    !strcmp(name, "current-speed"))
		mask |= RODIN_NFC_DRIFT_WIRING;
	/* Allowlist fence: not compatible/reg/status (handled
	 * above) means described state this skeleton never
	 * audited, whatever family it matched or missed.
	 */
	if (!mask)
		mask = RODIN_NFC_DRIFT_WIRING;
	return mask;
}

/*
 * Exact DT shape, mirroring the binding (compatible/reg/status
 * only, all required): exactly those three properties, no child
 * node, exactly one compatible string and it is the vendor one,
 * reg is exactly one cell holding 0x28, and status is exactly
 * "disabled" -- not missing, not "fail"/"reserved", which
 * of_device_is_available() would also report as unavailable and
 * let masquerade as the disabled identity.  A second compatible
 * string (a chip-model claim riding behind the vendor one) or a
 * second reg cell is drift for the same reason.  The .c only
 * reads property presence/values to fill this in; nothing is
 * acquired or transacted.  Pure and host-testable.
 */
struct rodin_nfc_dt_shape {
	unsigned int prop_count;
	unsigned int child_count;
	unsigned int compatible_count;
	bool compatible_exact;
	unsigned int reg_cells;
	unsigned int reg_value;
	const char *status;
};

static inline bool
rodin_nfc_dt_shape_exact(const struct rodin_nfc_dt_shape *shape)
{
	if (!shape)
		return false;
	return shape->prop_count == 3U &&
		shape->child_count == 0U &&
		shape->compatible_count == 1U &&
		shape->compatible_exact &&
		shape->reg_cells == 1U &&
		shape->reg_value == RODIN_NFC_I2C_ADDR &&
		shape->status &&
		!strcmp(shape->status, "disabled");
}

static inline int
rodin_nfc_identity_gate(const struct rodin_nfc_gate_data *data)
{
	if (rodin_nfc_drift_mask(data))
		return -EINVAL;

	/* Identity exact, chip still unidentified: refuse. */
	return -ENODEV;
}

#endif /* NFC_MT6899_RODIN_GATE_H */
