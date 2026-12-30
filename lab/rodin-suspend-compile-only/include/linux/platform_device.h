/* SPDX-License-Identifier: GPL-2.0 */
/* Compile-only stub: platform_device/driver shapes only.
 * register/unregister are extern on purpose: they must show up as
 * the only driver-core undefined symbols in the .o, proving no
 * suspend/cpuidle/PSCI actuation symbol is referenced. */
#ifndef _STUB_LINUX_PLATFORM_DEVICE_H
#define _STUB_LINUX_PLATFORM_DEVICE_H
#include <linux/of.h>
struct device { struct device_node *of_node; };
struct device_driver {
	const char *name;
	const struct of_device_id *of_match_table;
};
struct platform_device { struct device dev; };
struct platform_driver {
	int (*probe)(struct platform_device *pdev);
	struct device_driver driver;
};
int dev_err(const struct device *dev, const char *fmt, ...);
int platform_driver_register(struct platform_driver *drv);
void platform_driver_unregister(struct platform_driver *drv);
#endif
