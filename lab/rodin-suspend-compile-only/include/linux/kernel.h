/* SPDX-License-Identifier: GPL-2.0 */
/* Compile-only stub: ARRAY_SIZE/__maybe_unused only. */
#ifndef _STUB_LINUX_KERNEL_H
#define _STUB_LINUX_KERNEL_H
#include <stddef.h>
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#define __maybe_unused __attribute__((unused))
#endif
