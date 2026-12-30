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
		.transport = RODIN_NFC_TRANSPORT_I2C,
		.dt_shape_exact = true,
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
	nfc.hw_validated = false;

	/* Issue #40 drift: every category alone is -EINVAL with
	 * its own mask bit; exact identity mask is 0 yet refused.
	 */
	assert(rodin_nfc_drift_mask(&nfc) == 0);
	assert(rodin_nfc_drift_mask(NULL) == RODIN_NFC_DRIFT_NULL);
	nfc.transport = RODIN_NFC_TRANSPORT_SPI;
	assert(rodin_nfc_identity_gate(&nfc) == -EINVAL);
	assert(rodin_nfc_drift_mask(&nfc) == RODIN_NFC_DRIFT_TRANSPORT);
	nfc.transport = RODIN_NFC_TRANSPORT_UART;
	assert(rodin_nfc_identity_gate(&nfc) == -EINVAL);
	nfc.transport = RODIN_NFC_TRANSPORT_UNKNOWN;
	assert(rodin_nfc_identity_gate(&nfc) == -EINVAL);
	nfc.transport = RODIN_NFC_TRANSPORT_I2C;
	nfc.status_okay = true;
	assert(rodin_nfc_drift_mask(&nfc) ==
	       RODIN_NFC_DRIFT_STATUS_OKAY);
	nfc.status_okay = false;
	nfc.secure_element_described = true;
	assert(rodin_nfc_drift_mask(&nfc) == RODIN_NFC_DRIFT_ESE);
	nfc.secure_element_described = false;
	nfc.irq_described = true;
	assert(rodin_nfc_drift_mask(&nfc) == RODIN_NFC_DRIFT_IRQ);
	nfc.irq_described = false;
	nfc.gpios_described = true;
	assert(rodin_nfc_drift_mask(&nfc) == RODIN_NFC_DRIFT_GPIO);
	nfc.gpios_described = false;
	nfc.clock_described = true;
	assert(rodin_nfc_drift_mask(&nfc) == RODIN_NFC_DRIFT_CLOCK);
	nfc.clock_described = false;
	nfc.supply_described = true;
	assert(rodin_nfc_drift_mask(&nfc) == RODIN_NFC_DRIFT_SUPPLY);
	nfc.supply_described = false;
	nfc.pinctrl_described = true;
	assert(rodin_nfc_drift_mask(&nfc) == RODIN_NFC_DRIFT_PINCTRL);
	nfc.pinctrl_described = false;
	nfc.firmware_described = true;
	assert(rodin_nfc_drift_mask(&nfc) == RODIN_NFC_DRIFT_FIRMWARE);
	nfc.firmware_described = false;
	nfc.payment_claimed = true;
	assert(rodin_nfc_drift_mask(&nfc) == RODIN_NFC_DRIFT_PAYMENT);
	nfc.payment_claimed = false;
	nfc.rf_requested = true;
	assert(rodin_nfc_drift_mask(&nfc) == RODIN_NFC_DRIFT_RF);
	nfc.rf_requested = false;
	/* Combined drift accumulates bits, still never success. */
	nfc.status_okay = true;
	nfc.payment_claimed = true;
	assert(rodin_nfc_identity_gate(&nfc) == -EINVAL);
	assert(rodin_nfc_drift_mask(&nfc) ==
	       (RODIN_NFC_DRIFT_STATUS_OKAY | RODIN_NFC_DRIFT_PAYMENT));
	nfc.status_okay = false;
	nfc.payment_claimed = false;
	assert(rodin_nfc_identity_gate(&nfc) == -ENODEV);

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
