// SPDX-License-Identifier: GPL-2.0
/*
 * GPS driver skeleton for the MT6899 connsys GPS function (rodin,
 * Linux 7.3).  NAO-FLASHABLE, HW=0, disabled by default.
 *
 * GPS has no DT node/reg/IRQ of its own: it lives inside the
 * disabled consys combo, so this driver deliberately declares NO
 * of_match_table and invents NO compatible -- it cannot bind to
 * anything in the current DTS.  If it is ever probed, the first
 * thing probe does is call the fail-closed gate
 * (rodin_gps_gate_check() on the current constants), which denies
 * with -EPERM at HW=0 before any resource is requested.  There is
 * no success path, no firmware, no UART/serdev, no clock/regulator
 * and no GNSS subsystem registration here.
 */
#include <linux/errno.h>
#include <linux/module.h>
#include <linux/platform_device.h>

#include "rodin-gps-gate.h"

static int rodin_gps_probe(struct platform_device *pdev)
{
	struct rodin_gps_gate_state st = rodin_gps_gate_current();
	int rc;

	if (!pdev)
		return -EINVAL;

	rc = rodin_gps_gate_check(&st);
	if (rc) {
		dev_info(&pdev->dev,
			 "rodin-gps: NAO-FLASHABLE HW0, gate denies probe (%d)\n",
			 rc);
		return rc;
	}

	/* Unreachable while gate constants are 0; still fail-closed. */
	return -EPERM;
}

static void rodin_gps_remove(struct platform_device *pdev)
{
	(void)pdev;
}

static struct platform_driver rodin_gps_driver = {
	.probe = rodin_gps_probe,
	.remove = rodin_gps_remove,
	.driver = {
		.name = "rodin-gps",
		/* No of_match_table: no GPS node exists to bind to. */
	},
};
module_platform_driver(rodin_gps_driver);

MODULE_LICENSE("GPL");
MODULE_AUTHOR("Deivinho (Muse)");
MODULE_DESCRIPTION("rodin MT6899 connsys GPS gate - NAO-FLASHABLE HW0");
