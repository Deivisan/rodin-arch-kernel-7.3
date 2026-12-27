/* SPDX-License-Identifier: GPL-2.0 */
/* Host test (compile-only, fraco): NFC + fingerprint gates, HW=0.
 * No gate may ever return 0; exact identity is -ENODEV, drift -EINVAL.
 */
#include <assert.h>
#include <stdio.h>

/* Gate header carries no compatible literal (eSE fence:
 * sole literal lives in the driver .c); the host test
 * defines it for itself, same value. */
#define RODIN_NFC_COMPAT "qcom,nq-nci"
#include "../drivers/nfc/nfc-mt6899-rodin-gate.h"
#include "../drivers/input/rodin-fingerprint-gate.h"

int main(void)
{
	struct rodin_nfc_gate_data nfc = {
		.compatible = RODIN_NFC_COMPAT,
		.i2c_addr = RODIN_NFC_I2C_ADDR,
	};
	struct rodin_fingerprint_gate_data fp = {
		.compatible = RODIN_FP_COMPAT_XIAOMI,
		.spi_max_frequency_hz = RODIN_FP_SPI_MAX_FREQUENCY_HZ,
		.netlink_event = RODIN_FP_NETLINK_EVENT,
		.power_type = RODIN_FP_POWER_TYPE,
		.reg_described = true,
		.reg = 0,
	};
	struct rodin_fingerprint_gate_data ph = {
		.compatible = RODIN_FP_COMPAT_PLACEHOLDER,
	};

	/* Exact identity: still refused, never success. */
	assert(rodin_nfc_identity_gate(&nfc) == -ENODEV);
	assert(rodin_fingerprint_identity_gate(&fp) == -ENODEV);
	assert(rodin_fingerprint_identity_gate(&ph) == -ENODEV);

	/* NFC drift. */
	assert(rodin_nfc_identity_gate(NULL) == -EINVAL);
	nfc.i2c_addr = 0x29;
	assert(rodin_nfc_identity_gate(&nfc) == -EINVAL);
	nfc.i2c_addr = RODIN_NFC_I2C_ADDR;
	nfc.compatible = "nxp,p61"; /* eSE is never a bind target */
	assert(rodin_nfc_identity_gate(&nfc) == -EINVAL);
	nfc.compatible = RODIN_NFC_COMPAT;
	nfc.wiring_described = true;
	assert(rodin_nfc_identity_gate(&nfc) == -EINVAL);
	nfc.wiring_described = false;
	nfc.hw_validated = true;
	assert(rodin_nfc_identity_gate(&nfc) == -EINVAL);

	/* Fingerprint reg drift (new): xiaomi reg must be 0 if present,
	 * placeholder must not invent a reg at all.  Absent reg keeps
	 * the pre-existing host-test behaviour (-ENODEV above via ph,
	 * and fp with reg_described cleared). */
	fp.reg = 1;
	assert(rodin_fingerprint_identity_gate(&fp) == -EINVAL);
	fp.reg = 0;
	fp.reg_described = false;
	assert(rodin_fingerprint_identity_gate(&fp) == -ENODEV);
	ph.reg_described = true;
	ph.reg = 0;
	assert(rodin_fingerprint_identity_gate(&ph) == -EINVAL);
	ph.reg_described = false;
	ph.wiring_described = true;
	assert(rodin_fingerprint_identity_gate(&ph) == -EINVAL);

	puts("PASS nfc+fp gates fail-closed (nunca 0)");
	return 0;
}
