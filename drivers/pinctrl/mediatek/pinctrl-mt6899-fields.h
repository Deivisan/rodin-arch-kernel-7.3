/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 GPIO-window pin field ranges (mode/dir/di/do).
 *
 * NAO-FLASHABLE: data + probe validation only.  The DTS node
 * stays disabled and probe still refuses with -ENODEV; nothing
 * here muxes a pin or touches a register (HW=0).
 *
 * Vendor verbatim, not invented: PIN_FIELD_BASE(s_pin, e_pin,
 * i_base, s_addr, x_addrs, s_bit, x_bits) tuples transcribed
 * mechanically from patches/rodin/0013 (itself the vendor
 * pinctrl-mt6899.c register field ranges, oppo-mt6899-kdm).
 * These four fields live in window 0 (gpio) for every pin;
 * the sparse IOCFG bias fields pupd/r0/r1 (34 pins each, the
 * exact complement of vendor pu/pd) are ported separately in
 * pinctrl-mt6899-iocfg-sparse.h, pu/pd (201 pins each) in
 * pinctrl-mt6899-iocfg-pull.h, and the remaining IOCFG
 * fields (ies/smt/drv/rsel) are deliberately NOT ported
 * yet -- see the missing list in pinctrl-mt6899.c.
 * scripts/check-mt6899-pin-fields.py re-derives every tuple
 * from the 0013 oracle and fails closed on drift.
 */
#ifndef __PINCTRL_MT6899_FIELDS_H
#define __PINCTRL_MT6899_FIELDS_H

#include "pinctrl-mt6899.h"

struct mt6899_pin_field_range {
	unsigned short s_pin;
	unsigned short e_pin;
	unsigned char i_base;	/* register window index */
	unsigned short s_addr;	/* offset in window */
	unsigned char x_addrs;	/* addr stride code (vendor) */
	unsigned char s_bit;
	unsigned char x_bits;	/* field width */
};

#define MT6899_FIELD_RANGE(_s, _e, _b, _a, _x, _sb, _xb) \
	{ .s_pin = (_s), .e_pin = (_e), .i_base = (_b), \
	  .s_addr = (_a), .x_addrs = (_x), .s_bit = (_sb), \
	  .x_bits = (_xb) }

static const struct mt6899_pin_field_range
mt6899_pin_mode_range[] = {
	MT6899_FIELD_RANGE(0, 7, 0, 0x0300, 0x10, 0, 4),
	MT6899_FIELD_RANGE(8, 15, 0, 0x0310, 0x10, 0, 4),
	MT6899_FIELD_RANGE(16, 23, 0, 0x0320, 0x10, 0, 4),
	MT6899_FIELD_RANGE(24, 31, 0, 0x0330, 0x10, 0, 4),
	MT6899_FIELD_RANGE(32, 39, 0, 0x0340, 0x10, 0, 4),
	MT6899_FIELD_RANGE(40, 47, 0, 0x0350, 0x10, 0, 4),
	MT6899_FIELD_RANGE(48, 55, 0, 0x0360, 0x10, 0, 4),
	MT6899_FIELD_RANGE(56, 63, 0, 0x0370, 0x10, 0, 4),
	MT6899_FIELD_RANGE(64, 71, 0, 0x0380, 0x10, 0, 4),
	MT6899_FIELD_RANGE(72, 79, 0, 0x0390, 0x10, 0, 4),
	MT6899_FIELD_RANGE(80, 87, 0, 0x03a0, 0x10, 0, 4),
	MT6899_FIELD_RANGE(88, 95, 0, 0x03b0, 0x10, 0, 4),
	MT6899_FIELD_RANGE(96, 103, 0, 0x03c0, 0x10, 0, 4),
	MT6899_FIELD_RANGE(104, 111, 0, 0x03d0, 0x10, 0, 4),
	MT6899_FIELD_RANGE(112, 119, 0, 0x03e0, 0x10, 0, 4),
	MT6899_FIELD_RANGE(120, 127, 0, 0x03f0, 0x10, 0, 4),
	MT6899_FIELD_RANGE(128, 135, 0, 0x0400, 0x10, 0, 4),
	MT6899_FIELD_RANGE(136, 143, 0, 0x0410, 0x10, 0, 4),
	MT6899_FIELD_RANGE(144, 151, 0, 0x0420, 0x10, 0, 4),
	MT6899_FIELD_RANGE(152, 159, 0, 0x0430, 0x10, 0, 4),
	MT6899_FIELD_RANGE(160, 167, 0, 0x0440, 0x10, 0, 4),
	MT6899_FIELD_RANGE(168, 175, 0, 0x0450, 0x10, 0, 4),
	MT6899_FIELD_RANGE(176, 183, 0, 0x0460, 0x10, 0, 4),
	MT6899_FIELD_RANGE(184, 191, 0, 0x0470, 0x10, 0, 4),
	MT6899_FIELD_RANGE(192, 199, 0, 0x0480, 0x10, 0, 4),
	MT6899_FIELD_RANGE(200, 207, 0, 0x0490, 0x10, 0, 4),
	MT6899_FIELD_RANGE(208, 215, 0, 0x04a0, 0x10, 0, 4),
	MT6899_FIELD_RANGE(216, 223, 0, 0x04b0, 0x10, 0, 4),
	MT6899_FIELD_RANGE(224, 231, 0, 0x04c0, 0x10, 0, 4),
	MT6899_FIELD_RANGE(232, 234, 0, 0x04d0, 0x10, 0, 4),
};

static const struct mt6899_pin_field_range
mt6899_pin_dir_range[] = {
	MT6899_FIELD_RANGE(0, 31, 0, 0x0000, 0x10, 0, 1),
	MT6899_FIELD_RANGE(32, 63, 0, 0x0010, 0x10, 0, 1),
	MT6899_FIELD_RANGE(64, 95, 0, 0x0020, 0x10, 0, 1),
	MT6899_FIELD_RANGE(96, 127, 0, 0x0030, 0x10, 0, 1),
	MT6899_FIELD_RANGE(128, 159, 0, 0x0040, 0x10, 0, 1),
	MT6899_FIELD_RANGE(160, 191, 0, 0x0050, 0x10, 0, 1),
	MT6899_FIELD_RANGE(192, 223, 0, 0x0060, 0x10, 0, 1),
	MT6899_FIELD_RANGE(224, 234, 0, 0x0070, 0x10, 0, 1),
};

static const struct mt6899_pin_field_range
mt6899_pin_di_range[] = {
	MT6899_FIELD_RANGE(0, 31, 0, 0x0200, 0x10, 0, 1),
	MT6899_FIELD_RANGE(32, 63, 0, 0x0210, 0x10, 0, 1),
	MT6899_FIELD_RANGE(64, 95, 0, 0x0220, 0x10, 0, 1),
	MT6899_FIELD_RANGE(96, 127, 0, 0x0230, 0x10, 0, 1),
	MT6899_FIELD_RANGE(128, 159, 0, 0x0240, 0x10, 0, 1),
	MT6899_FIELD_RANGE(160, 191, 0, 0x0250, 0x10, 0, 1),
	MT6899_FIELD_RANGE(192, 223, 0, 0x0260, 0x10, 0, 1),
	MT6899_FIELD_RANGE(224, 234, 0, 0x0270, 0x10, 0, 1),
};

static const struct mt6899_pin_field_range
mt6899_pin_do_range[] = {
	MT6899_FIELD_RANGE(0, 31, 0, 0x0100, 0x10, 0, 1),
	MT6899_FIELD_RANGE(32, 63, 0, 0x0110, 0x10, 0, 1),
	MT6899_FIELD_RANGE(64, 95, 0, 0x0120, 0x10, 0, 1),
	MT6899_FIELD_RANGE(96, 127, 0, 0x0130, 0x10, 0, 1),
	MT6899_FIELD_RANGE(128, 159, 0, 0x0140, 0x10, 0, 1),
	MT6899_FIELD_RANGE(160, 191, 0, 0x0150, 0x10, 0, 1),
	MT6899_FIELD_RANGE(192, 223, 0, 0x0160, 0x10, 0, 1),
	MT6899_FIELD_RANGE(224, 234, 0, 0x0170, 0x10, 0, 1),
};

#endif /* __PINCTRL_MT6899_FIELDS_H */
