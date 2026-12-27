/* SPDX-License-Identifier: GPL-2.0 */
/* Compile-only stub: module macros expand to plain init/exit that
 * only (un)register the platform driver. Nothing is linked or run;
 * the checker compiles with -c and inspects the object only. */
#ifndef _STUB_LINUX_MODULE_H
#define _STUB_LINUX_MODULE_H
#include <linux/kernel.h>
#include <linux/platform_device.h>
#define MODULE_DEVICE_TABLE(type, name) \
	static const char __maybe_unused __mod_##type##_table[] = #name
#define MODULE_DESCRIPTION(desc) \
	static const char __maybe_unused __mod_description[] = desc
#define MODULE_LICENSE(lic) \
	static const char __maybe_unused __mod_license[] = lic
#define module_platform_driver(drv) \
	int init_module(void) { return platform_driver_register(&(drv)); } \
	void cleanup_module(void) { platform_driver_unregister(&(drv)); }
#endif
