/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 pin -> IOCFG window map, pins 0..234.
 *
 * NAO-FLASHABLE: data only.  The DTS node stays disabled and
 * probe still refuses with -ENODEV; this table authorises
 * no pinmux, gpio or interrupt use (HW=0).
 *
 * Vendor verbatim, not invented: extracted from
 * kernel_device_modules-6.6 drivers/pinctrl/mediatek/
 * pinctrl-mt6899.c (sha256 33801af5a370cfcca04e193ad0474e
 * 97266a874efc4aa8f2a83b4e5224714a94) on the local build machine.
 * In that file PIN_FIELD_BASE(s_pin, e_pin, i_base, ...)
 * carries the register-window index in i_base.  The ies,
 * smt and drv ranges each cover all 235 pins and agree
 * pin-for-pin; pu/pd (201 pins), pupd/r0/r1 (34), eh (70)
 * and rsel (50) agree wherever present.  mode/dir/di/do
 * are window 0 (gpio) for every pin and are not IOCFG.
 * Window indices follow vendor DT reg/reg-names order
 * (mt6899.dts pio node): 0=gpio, 1=iocfg_rt1 .. 15=
 * iocfg_tm2, matching mt6899_pinctrl_bases[] in
 * pinctrl-mt6899.h.  Every pin maps to exactly one IOCFG
 * window in 1..15; none maps to window 0 for IOCFG fields.
 * scripts/check-mt6899-iocfg.py re-derives this table
 * from a vendor copy (--vendor) and fails closed on drift.
 */
#ifndef __PINCTRL_MT6899_IOCFG_H
#define __PINCTRL_MT6899_IOCFG_H

#include "pinctrl-mt6899.h"

/* Index is the pin number; value is the IOCFG window (1..15). */
static const unsigned char mt6899_pin_iocfg_base[MT6899_NPINS] = {
	14, 14, 14, 14,  6,  6,  6, 15, 14, 14,	/* pins 0..9 */
	14, 14, 14, 14, 14, 12, 12, 12, 12, 12,	/* pins 10..19 */
	12, 12, 12, 12, 12, 12, 12, 13, 13, 13,	/* pins 20..29 */
	13,  8,  7,  8,  8,  8, 13, 13, 13, 13,	/* pins 30..39 */
	14, 14, 14, 14, 10, 10, 10, 10, 10, 10,	/* pins 40..49 */
	14, 14, 14, 14, 10, 10, 10, 10, 14, 14,	/* pins 50..59 */
	14, 14,  6,  6,  6,  6, 11, 11, 11, 11,	/* pins 60..69 */
	11, 11,  9,  9,  9,  9,  9,  9,  9,  9,	/* pins 70..79 */
	 9,  9,  9,  9, 13,  8,  8,  8,  8,  8,	/* pins 80..89 */
	 8,  8,  8,  8,  8,  8,  8,  8,  8,  8,	/* pins 90..99 */
	 8,  8,  8,  8,  8,  5,  5,  5,  5,  5,	/* pins 100..109 */
	 5,  5,  5,  5,  5,  1,  4,  4,  7,  1,	/* pins 110..119 */
	 4,  4,  7,  1,  4,  4,  7,  1,  4,  4,	/* pins 120..129 */
	 7,  6,  6, 15, 14, 15, 15,  6,  6,  8,	/* pins 130..139 */
	 8,  1,  1, 13, 13,  4,  4, 15, 15, 12,	/* pins 140..149 */
	12,  6,  6,  4,  4,  7,  7,  1,  1,  4,	/* pins 150..159 */
	 4,  4,  4,  7,  7, 10, 10, 15, 15, 10,	/* pins 160..169 */
	10, 10, 10,  2,  2,  2,  2,  2,  2,  2,	/* pins 170..179 */
	 2,  2,  2,  2,  2,  2,  2,  2,  2,  2,	/* pins 180..189 */
	 2,  2,  3,  3,  2,  3,  3,  3,  3,  3,	/* pins 190..199 */
	 3,  3,  3, 12, 12, 12, 12,  6,  6,  6,	/* pins 200..209 */
	 6,  6,  6,  6, 15, 15, 15, 15,  9,  9,	/* pins 210..219 */
	 9,  9, 15, 15, 15, 15, 15, 15, 15, 15,	/* pins 220..229 */
	15, 15, 10,  9,  9,	/* pins 230..234 */
};

/* Pins per IOCFG window, index 0 (gpio) unused for IOCFG. */
static const unsigned char mt6899_iocfg_pin_count[MT6899_NBASES] = {
	 0,  8, 20, 10, 16, 10, 20,  9, 26, 18, 17,  6, 18, 11, 24, 22,
};

#endif /* __PINCTRL_MT6899_IOCFG_H */
