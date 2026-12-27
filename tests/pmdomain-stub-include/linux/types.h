/* SPDX-License-Identifier: GPL-2.0-only */
/* Host stub of <linux/types.h>: only what the mt6899 pmdomain
 * headers touch.  Never used by a kernel build. */
#ifndef __STUB_LINUX_TYPES_H
#define __STUB_LINUX_TYPES_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

typedef uint8_t u8;
typedef uint32_t u32;

#ifndef ARRAY_SIZE
#define ARRAY_SIZE(a) (sizeof(a) / sizeof((a)[0]))
#endif
#ifndef __maybe_unused
#define __maybe_unused __attribute__((unused))
#endif

#endif
