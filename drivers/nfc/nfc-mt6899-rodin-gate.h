/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MT6899 (rodin) NFC identity gate -- fail-closed, host-testable.
 *
 * NAO-FLASHABLE, HW=0.  Mirrors rodin-fingerprint-gate.h: the NFC
 * skeleton previously refused probe unconditionally, so DT drift
 * (wrong address, wiring suddenly described, a claim of HW
 * validation) was indistinguishable from the honest disabled
 * node.  This gate makes drift -EINVAL and the exact vendor
 * identity -ENODEV.  There is deliberately no return 0: the NFCC
 * at i2c3 0x28 (compatible "qcom,nq-nci", mt6899-nfc.dtsi) is
 * unidentified, and the eSE (nxp,p61) is never a bind target.
 * Adding a success path needs chip identification, described
 * VEN/IRQ/clock/supply providers, a real NCI transport and
 * Deivison's explicit OK naming the hardware step.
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

#define RODIN_NFC_COMPAT "qcom,nq-nci"
#define RODIN_NFC_I2C_ADDR 0x28U

struct rodin_nfc_gate_data {
	const char *compatible;
	unsigned int i2c_addr;
	bool hw_validated;
	bool secure_element_described;
	bool wiring_described;
};

static inline int
rodin_nfc_identity_gate(const struct rodin_nfc_gate_data *data)
{
	if (!data || !data->compatible)
		return -EINVAL;
	if (data->hw_validated || data->secure_element_described ||
	    data->wiring_described)
		return -EINVAL;
	if (strcmp(data->compatible, RODIN_NFC_COMPAT))
		return -EINVAL;
	if (data->i2c_addr != RODIN_NFC_I2C_ADDR)
		return -EINVAL;

	/* Identity exact, chip still unidentified: refuse. */
	return -ENODEV;
}

#endif /* NFC_MT6899_RODIN_GATE_H */
