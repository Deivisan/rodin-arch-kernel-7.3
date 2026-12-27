/* SPDX-License-Identifier: GPL-2.0 */
/* Host stub for compile-only mini-build of ufs-mt6899.c. */
#pragma once
#include <linux/of.h>
struct platform_device { struct device dev; };
struct device_driver {
	const char *name;
	const struct of_device_id *of_match_table;
};
struct platform_driver {
	int (*probe)(struct platform_device *pdev);
	struct device_driver driver;
};
static inline int dev_info(const struct device *dev, const char *fmt, ...)
{
	(void)dev; (void)fmt;
	return 0;
}
