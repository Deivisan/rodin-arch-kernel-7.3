/* SPDX-License-Identifier: GPL-2.0 */
/* Host stub for compile-only mini-build of ufs-mt6899.c. */
#pragma once
#define MODULE_DEVICE_TABLE(type, name)
#define MODULE_DESCRIPTION(x)
#define MODULE_LICENSE(x)
#define module_platform_driver(drv) \
	static struct platform_driver *const \
		__attribute__((used)) __ufs_mt6899_drv_ref = &(drv)
