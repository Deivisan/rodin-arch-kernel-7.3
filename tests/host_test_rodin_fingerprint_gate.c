/* SPDX-License-Identifier: GPL-2.0 */
/* Host test: rodin-fingerprint-gate.h identity gate (NAO-FLASHABLE). */
#include <assert.h>
#include <errno.h>
#include <stdio.h>

#include "../drivers/input/rodin-fingerprint-gate.h"

static const struct rodin_fingerprint_gate_data xiaomi = {
	.compatible = "xiaomi,xiaomi-fp",
	.spi_max_frequency_hz = 8000000U,
	.netlink_event = 29U,
	.power_type = 1U,
	.hw_validated = false,
	.secure_channel_described = false,
	.wiring_described = false,
};

static const struct rodin_fingerprint_gate_data placeholder = {
	.compatible = "mediatek,goodix-fp",
	.spi_max_frequency_hz = 0U,
	.netlink_event = 0U,
	.power_type = 0U,
	.hw_validated = false,
	.secure_channel_described = false,
	.wiring_described = false,
};

int main(void)
{
	struct rodin_fingerprint_gate_data d;

	/* Exact vendor identity: still inert, never success. */
	assert(rodin_fingerprint_identity_gate(&xiaomi) == -ENODEV);
	assert(rodin_fingerprint_identity_gate(&placeholder) == -ENODEV);
	assert(rodin_fingerprint_identity_gate(NULL) == -EINVAL);

	d = xiaomi; d.compatible = NULL;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	/* Invented vendor/model must not pass as identity. */
	d = xiaomi; d.compatible = "acme,fp9000";
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	d = xiaomi; d.compatible = "goodix,gf3626";
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	/* Vendor value drift. */
	d = xiaomi; d.spi_max_frequency_hz = 16000000U;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	d = xiaomi; d.spi_max_frequency_hz = 0U;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	d = xiaomi; d.netlink_event = 30U;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	d = xiaomi; d.power_type = 0U;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	/* Placeholder must not gain invented properties. */
	d = placeholder; d.spi_max_frequency_hz = 8000000U;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	d = placeholder; d.netlink_event = 29U;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	d = placeholder; d.power_type = 1U;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	/* No claim may arm the sensor. */
	d = xiaomi; d.hw_validated = true;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	d = xiaomi; d.secure_channel_described = true;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	d = xiaomi; d.wiring_described = true;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	d = placeholder; d.wiring_described = true;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	/* Both compatibles on one node: identity drift. */
	d = xiaomi; d.ambiguous_compatible = true;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	/* Described reg must be the vendor reg 0. */
	d = xiaomi; d.reg_described = true; d.reg = 0;
	assert(rodin_fingerprint_identity_gate(&d) == -ENODEV);
	d.reg = 1;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);
	d = placeholder; d.reg_described = true; d.reg = 0;
	assert(rodin_fingerprint_identity_gate(&d) == -EINVAL);

	puts("host_test_rodin_fingerprint_gate: PASS");
	return 0;
}
