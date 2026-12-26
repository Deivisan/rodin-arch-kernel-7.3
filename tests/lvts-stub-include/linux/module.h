#pragma once
#define MODULE_DEVICE_TABLE(type, name)
#define MODULE_DESCRIPTION(x)
#define MODULE_AUTHOR(x)
#define MODULE_LICENSE(x)
#define module_platform_driver(drv) \
	static struct platform_driver *const __attribute__((used)) __drv_ref = &(drv)
