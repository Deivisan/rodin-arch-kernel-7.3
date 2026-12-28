/* SPDX-License-Identifier: GPL-2.0 */
#ifndef _FOCALTECH_FT3683G_H
#define _FOCALTECH_FT3683G_H

/*
 * FocalTech FT3683G (vendor "focal3683g") on rodin / MT6899.
 *
 * Board facts are vendor-verbatim from the rodin DTS lane
 * (mt6899-touch-focaltech.dtsi, read on the local build machine from
 * xiaomi_rodin_mt6899_touch.dtsi): the FT3683G is the SECOND
 * source on the same spi1 child as the Goodix GT9916R -- same
 * CS0, same 15 MHz, IRQ GPIO9, reset GPIO134, avdd GPIO73,
 * iovdd mt6368_vtp 1.8 V.  Vendor 6.6 builds it as
 * focaltech_touch_rodin.ko (TOUCHSCREEN_FOCALTECH_TOUCH) and
 * CONFIG_TOUCHSCREEN_MTK_TOUCH="ft3683g GT9916R".
 *
 * What is NOT known in this tree, and therefore not invented
 * here: the FT3683G register map, chip-ID register/value,
 * report frame format and firmware-upgrade protocol.  The
 * vendor driver source is not in the 7.3 tree; guessing a
 * register address could poke the Goodix part fitted on the
 * other units.  Port those from the vendor source first.
 */

#define FT3683G_SPI_MAX_HZ		15000000
#define FT3683G_MAX_TOUCH_POINTS	10
#define FT3683G_SUPER_RESOLUTION	100
/* focaltech,display-coords = <0 0 121999 271199> (super-res) */
#define FT3683G_COORD_MAX_X		121999
#define FT3683G_COORD_MAX_Y		271199
/* focaltech,fod-lx/ly/x-size/y-size, inert until panel+FOD proven */
#define FT3683G_FOD_LX			505
#define FT3683G_FOD_LY			2339
#define FT3683G_FOD_SIZE		210

/*
 * IRQ storm guard contract for the future handler.  The INT
 * line (GPIO9) is shared by both second sources and storms on
 * proven 6.6 hardware (~135 IRQ/s, INT stuck low, SPI header
 * all zero).  Any FT3683G handler must therefore count invalid
 * frames (bus error, empty/all-zero header, bad checksum,
 * unknown status) and trip exactly like the Goodix guard:
 * disable the IRQ after 16 consecutive invalid frames or 64
 * invalid frames within 1 s, rearm with backoff, and latch off
 * after 5 episodes with no valid frame in between.  A valid
 * frame resets the consecutive counter.  PASS on hardware
 * stays: IRQ delta <= 5 in 60 s at rest plus a real touch.
 */
#define FT3683G_STORM_CONSECUTIVE_MAX	16
#define FT3683G_STORM_WINDOW_MAX	64
#define FT3683G_STORM_WINDOW_MS		1000
#define FT3683G_STORM_EPISODES_MAX	5

struct ft3683g_board_data {
	unsigned int max_touch_points;
	unsigned int super_resolution;
	unsigned int coord_max_x;
	unsigned int coord_max_y;
	bool support_fod;
};

#endif /* _FOCALTECH_FT3683G_H */
