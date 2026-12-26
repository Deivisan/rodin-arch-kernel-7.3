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
int dev_err(const struct device *dev, const char *fmt, ...);
