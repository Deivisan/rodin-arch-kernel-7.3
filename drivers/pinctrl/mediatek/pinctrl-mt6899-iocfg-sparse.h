/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 sparse IOCFG bias field ranges (pupd/r0/r1).
 *
 * NAO-FLASHABLE: data + probe validation only.  The DTS node
 * stays disabled and probe still refuses with -ENODEV; nothing
 * here muxes a pin, sets a bias or touches a register (HW=0).
 *
 * Vendor verbatim, not invented: PIN_FIELD_BASE(s_pin, e_pin,
 * i_base, s_addr, x_addrs, s_bit, x_bits) tuples transcribed
 * mechanically from patches/rodin/0013 (itself the vendor
 * pinctrl-mt6899.c register field ranges, oppo-mt6899-kdm),
 * the same oracle pinctrl-mt6899-fields.h uses for the dense
 * GPIO-window fields.  These three fields are sparse: each
 * covers exactly the same 34 single pins (44..49, 66..83,
 * 192, 193, 195..202 -- note 194 is absent) and no others.
 * That set is exactly the complement of the vendor pu/pd
 * fields (201 pins each in the same oracle): pu/pd and
 * pupd/r0/r1 partition pins 0..234 with no overlap, so a pin
 * described by one family must never gain an invented entry
 * in the other.  pu/pd are ported in
 * pinctrl-mt6899-iocfg-pull.h; ies/smt/drv/rsel are
 * still NOT ported -- see the missing list in
 * pinctrl-mt6899.c.  Every i_base below is the pin's IOCFG
 * window from pinctrl-mt6899-iocfg.h (never window 0).
 * scripts/check-mt6899-pin-fields.py re-derives every tuple
 * from the 0013 oracle, checks the pu/pupd partition and the
 * i_base cross-map, and fails closed on drift.
 */
#ifndef __PINCTRL_MT6899_IOCFG_SPARSE_H
#define __PINCTRL_MT6899_IOCFG_SPARSE_H

#include "pinctrl-mt6899-fields.h"

/* Vendor count for each of pupd/r0/r1 in oracle 0013. */
#define MT6899_SPARSE_BIAS_NPINS	34

static const struct mt6899_pin_field_range
mt6899_pin_pupd_range[] = {
	MT6899_FIELD_RANGE(44, 44, 10, 0x00a0, 0x10, 0, 1),
	MT6899_FIELD_RANGE(45, 45, 10, 0x00a0, 0x10, 1, 1),
	MT6899_FIELD_RANGE(46, 46, 10, 0x00a0, 0x10, 2, 1),
	MT6899_FIELD_RANGE(47, 47, 10, 0x00a0, 0x10, 3, 1),
	MT6899_FIELD_RANGE(48, 48, 10, 0x00a0, 0x10, 5, 1),
	MT6899_FIELD_RANGE(49, 49, 10, 0x00a0, 0x10, 4, 1),
	MT6899_FIELD_RANGE(66, 66, 11, 0x0050, 0x10, 0, 1),
	MT6899_FIELD_RANGE(67, 67, 11, 0x0050, 0x10, 2, 1),
	MT6899_FIELD_RANGE(68, 68, 11, 0x0050, 0x10, 1, 1),
	MT6899_FIELD_RANGE(69, 69, 11, 0x0050, 0x10, 3, 1),
	MT6899_FIELD_RANGE(70, 70, 11, 0x0050, 0x10, 5, 1),
	MT6899_FIELD_RANGE(71, 71, 11, 0x0050, 0x10, 4, 1),
	MT6899_FIELD_RANGE(72, 72, 9, 0x00a0, 0x10, 0, 1),
	MT6899_FIELD_RANGE(73, 73, 9, 0x00a0, 0x10, 1, 1),
	MT6899_FIELD_RANGE(74, 74, 9, 0x00a0, 0x10, 2, 1),
	MT6899_FIELD_RANGE(75, 75, 9, 0x00a0, 0x10, 3, 1),
	MT6899_FIELD_RANGE(76, 76, 9, 0x00a0, 0x10, 4, 1),
	MT6899_FIELD_RANGE(77, 77, 9, 0x00a0, 0x10, 5, 1),
	MT6899_FIELD_RANGE(78, 78, 9, 0x00a0, 0x10, 6, 1),
	MT6899_FIELD_RANGE(79, 79, 9, 0x00a0, 0x10, 7, 1),
	MT6899_FIELD_RANGE(80, 80, 9, 0x00a0, 0x10, 8, 1),
	MT6899_FIELD_RANGE(81, 81, 9, 0x00a0, 0x10, 9, 1),
	MT6899_FIELD_RANGE(82, 82, 9, 0x00a0, 0x10, 10, 1),
	MT6899_FIELD_RANGE(83, 83, 9, 0x00a0, 0x10, 11, 1),
	MT6899_FIELD_RANGE(192, 192, 3, 0x0070, 0x10, 2, 1),
	MT6899_FIELD_RANGE(193, 193, 3, 0x0070, 0x10, 3, 1),
	MT6899_FIELD_RANGE(195, 195, 3, 0x0070, 0x10, 5, 1),
	MT6899_FIELD_RANGE(196, 196, 3, 0x0070, 0x10, 6, 1),
	MT6899_FIELD_RANGE(197, 197, 3, 0x0070, 0x10, 7, 1),
	MT6899_FIELD_RANGE(198, 198, 3, 0x0070, 0x10, 8, 1),
	MT6899_FIELD_RANGE(199, 199, 3, 0x0070, 0x10, 9, 1),
	MT6899_FIELD_RANGE(200, 200, 3, 0x0070, 0x10, 4, 1),
	MT6899_FIELD_RANGE(201, 201, 3, 0x0070, 0x10, 0, 1),
	MT6899_FIELD_RANGE(202, 202, 3, 0x0070, 0x10, 1, 1),
};

static const struct mt6899_pin_field_range
mt6899_pin_r0_range[] = {
	MT6899_FIELD_RANGE(44, 44, 10, 0x00c0, 0x10, 0, 1),
	MT6899_FIELD_RANGE(45, 45, 10, 0x00c0, 0x10, 1, 1),
	MT6899_FIELD_RANGE(46, 46, 10, 0x00c0, 0x10, 2, 1),
	MT6899_FIELD_RANGE(47, 47, 10, 0x00c0, 0x10, 3, 1),
	MT6899_FIELD_RANGE(48, 48, 10, 0x00c0, 0x10, 5, 1),
	MT6899_FIELD_RANGE(49, 49, 10, 0x00c0, 0x10, 4, 1),
	MT6899_FIELD_RANGE(66, 66, 11, 0x0060, 0x10, 0, 1),
	MT6899_FIELD_RANGE(67, 67, 11, 0x0060, 0x10, 2, 1),
	MT6899_FIELD_RANGE(68, 68, 11, 0x0060, 0x10, 1, 1),
	MT6899_FIELD_RANGE(69, 69, 11, 0x0060, 0x10, 3, 1),
	MT6899_FIELD_RANGE(70, 70, 11, 0x0060, 0x10, 5, 1),
	MT6899_FIELD_RANGE(71, 71, 11, 0x0060, 0x10, 4, 1),
	MT6899_FIELD_RANGE(72, 72, 9, 0x00c0, 0x10, 0, 1),
	MT6899_FIELD_RANGE(73, 73, 9, 0x00c0, 0x10, 1, 1),
	MT6899_FIELD_RANGE(74, 74, 9, 0x00c0, 0x10, 2, 1),
	MT6899_FIELD_RANGE(75, 75, 9, 0x00c0, 0x10, 3, 1),
	MT6899_FIELD_RANGE(76, 76, 9, 0x00c0, 0x10, 4, 1),
	MT6899_FIELD_RANGE(77, 77, 9, 0x00c0, 0x10, 5, 1),
	MT6899_FIELD_RANGE(78, 78, 9, 0x00c0, 0x10, 6, 1),
	MT6899_FIELD_RANGE(79, 79, 9, 0x00c0, 0x10, 7, 1),
	MT6899_FIELD_RANGE(80, 80, 9, 0x00c0, 0x10, 8, 1),
	MT6899_FIELD_RANGE(81, 81, 9, 0x00c0, 0x10, 9, 1),
	MT6899_FIELD_RANGE(82, 82, 9, 0x00c0, 0x10, 10, 1),
	MT6899_FIELD_RANGE(83, 83, 9, 0x00c0, 0x10, 11, 1),
	MT6899_FIELD_RANGE(192, 192, 3, 0x0080, 0x10, 2, 1),
	MT6899_FIELD_RANGE(193, 193, 3, 0x0080, 0x10, 3, 1),
	MT6899_FIELD_RANGE(195, 195, 3, 0x0080, 0x10, 5, 1),
	MT6899_FIELD_RANGE(196, 196, 3, 0x0080, 0x10, 6, 1),
	MT6899_FIELD_RANGE(197, 197, 3, 0x0080, 0x10, 7, 1),
	MT6899_FIELD_RANGE(198, 198, 3, 0x0080, 0x10, 8, 1),
	MT6899_FIELD_RANGE(199, 199, 3, 0x0080, 0x10, 9, 1),
	MT6899_FIELD_RANGE(200, 200, 3, 0x0080, 0x10, 4, 1),
	MT6899_FIELD_RANGE(201, 201, 3, 0x0080, 0x10, 0, 1),
	MT6899_FIELD_RANGE(202, 202, 3, 0x0080, 0x10, 1, 1),
};

static const struct mt6899_pin_field_range
mt6899_pin_r1_range[] = {
	MT6899_FIELD_RANGE(44, 44, 10, 0x00d0, 0x10, 0, 1),
	MT6899_FIELD_RANGE(45, 45, 10, 0x00d0, 0x10, 1, 1),
	MT6899_FIELD_RANGE(46, 46, 10, 0x00d0, 0x10, 2, 1),
	MT6899_FIELD_RANGE(47, 47, 10, 0x00d0, 0x10, 3, 1),
	MT6899_FIELD_RANGE(48, 48, 10, 0x00d0, 0x10, 5, 1),
	MT6899_FIELD_RANGE(49, 49, 10, 0x00d0, 0x10, 4, 1),
	MT6899_FIELD_RANGE(66, 66, 11, 0x0070, 0x10, 0, 1),
	MT6899_FIELD_RANGE(67, 67, 11, 0x0070, 0x10, 2, 1),
	MT6899_FIELD_RANGE(68, 68, 11, 0x0070, 0x10, 1, 1),
	MT6899_FIELD_RANGE(69, 69, 11, 0x0070, 0x10, 3, 1),
	MT6899_FIELD_RANGE(70, 70, 11, 0x0070, 0x10, 5, 1),
	MT6899_FIELD_RANGE(71, 71, 11, 0x0070, 0x10, 4, 1),
	MT6899_FIELD_RANGE(72, 72, 9, 0x00d0, 0x10, 0, 1),
	MT6899_FIELD_RANGE(73, 73, 9, 0x00d0, 0x10, 1, 1),
	MT6899_FIELD_RANGE(74, 74, 9, 0x00d0, 0x10, 2, 1),
	MT6899_FIELD_RANGE(75, 75, 9, 0x00d0, 0x10, 3, 1),
	MT6899_FIELD_RANGE(76, 76, 9, 0x00d0, 0x10, 4, 1),
	MT6899_FIELD_RANGE(77, 77, 9, 0x00d0, 0x10, 5, 1),
	MT6899_FIELD_RANGE(78, 78, 9, 0x00d0, 0x10, 6, 1),
	MT6899_FIELD_RANGE(79, 79, 9, 0x00d0, 0x10, 7, 1),
	MT6899_FIELD_RANGE(80, 80, 9, 0x00d0, 0x10, 8, 1),
	MT6899_FIELD_RANGE(81, 81, 9, 0x00d0, 0x10, 9, 1),
	MT6899_FIELD_RANGE(82, 82, 9, 0x00d0, 0x10, 10, 1),
	MT6899_FIELD_RANGE(83, 83, 9, 0x00d0, 0x10, 11, 1),
	MT6899_FIELD_RANGE(192, 192, 3, 0x0090, 0x10, 2, 1),
	MT6899_FIELD_RANGE(193, 193, 3, 0x0090, 0x10, 3, 1),
	MT6899_FIELD_RANGE(195, 195, 3, 0x0090, 0x10, 5, 1),
	MT6899_FIELD_RANGE(196, 196, 3, 0x0090, 0x10, 6, 1),
	MT6899_FIELD_RANGE(197, 197, 3, 0x0090, 0x10, 7, 1),
	MT6899_FIELD_RANGE(198, 198, 3, 0x0090, 0x10, 8, 1),
	MT6899_FIELD_RANGE(199, 199, 3, 0x0090, 0x10, 9, 1),
	MT6899_FIELD_RANGE(200, 200, 3, 0x0090, 0x10, 4, 1),
	MT6899_FIELD_RANGE(201, 201, 3, 0x0090, 0x10, 0, 1),
	MT6899_FIELD_RANGE(202, 202, 3, 0x0090, 0x10, 1, 1),
};

#endif /* __PINCTRL_MT6899_IOCFG_SPARSE_H */
