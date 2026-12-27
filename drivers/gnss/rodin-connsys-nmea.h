/* SPDX-License-Identifier: GPL-2.0 */
#ifndef __RODIN_CONNSYS_NMEA_H
#define __RODIN_CONNSYS_NMEA_H

/*
 * Pure NMEA 0183 sentence parser for the MT6899 connsys GPS function
 * (rodin, Linux 7.3 bring-up).  NAO-FLASHABLE, HW=0.
 *
 * This is deliberately NOT a GNSS driver: no UART/tty, no firmware,
 * no regulator, no clock, no power domain, no MMIO and no DT node.
 * GPS on rodin lives inside the Wi-Fi/BT/GPS combo described by
 * arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi (all nodes
 * status = "disabled") and owned, if it is ever powered, by the
 * single connsys combo driver
 * (drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c), whose
 * probe currently refuses to bind.  This parser only turns an
 * already-received byte string into validated integers, so it can be
 * unit-tested offline long before any transport exists.
 *
 * Ownership rule (fail-closed): the connsys power domain and the
 * conn_infra clocks have exactly one possible owner, the combo
 * driver.  A GPS/Wi-Fi/BT function claiming either of them, or two
 * claimants at once, is a double-ownership bug and is rejected by
 * rodin_connsys_ownership_check() instead of being arbitrated here.
 *
 * All arithmetic is integer-only (microdegrees, millimetres,
 * mm/s, centidegrees) so the same code builds in-kernel and in the
 * host test harness without floating point.
 */

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/bits.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
typedef int s32;
typedef unsigned int u32;
typedef unsigned char u8;
#define BIT(nr) (1U << (nr))
#endif

/* NMEA 0183 caps a sentence at 82 characters including '$' and CRLF. */
#define RODIN_NMEA_MAX_LEN	82

enum rodin_nmea_type {
	RODIN_NMEA_UNKNOWN = 0,
	RODIN_NMEA_GGA,
	RODIN_NMEA_RMC,
	RODIN_NMEA_GSA,
	RODIN_NMEA_GSV,
	RODIN_NMEA_VTG,
	RODIN_NMEA_GLL,
};

struct rodin_nmea_fix {
	enum rodin_nmea_type type;
	/* Talker id, e.g. "GP"/"GN"/"GL"/"GA"/"GB", NUL-terminated. */
	char talker[3];
	/* UTC time of day; -1 when the sentence carries none. */
	s32 utc_seconds;
	/* Position; meaningful only when fix_valid is true. */
	bool fix_valid;
	s32 lat_udeg;		/* microdegrees, +N / -S */
	s32 lon_udeg;		/* microdegrees, +E / -W */
	/* GGA only; -1 when absent. */
	s32 fix_quality;
	s32 satellites;
	s32 altitude_mm;
	/* RMC/VTG only; -1 when absent. */
	s32 speed_mm_s;
	s32 course_cdeg;	/* centidegrees, 0..35999 */
	/* RMC date as YYYYMMDD (year 2000+yy); -1 when absent. */
	s32 date_yyyymmdd;
};

/*
 * Parse one complete NMEA sentence ("$...*HH", optional trailing
 * CRLF/LF).  Returns 0 and fills @out on success, or a negative
 * errno: -EINVAL for framing/checksum/field/range violations,
 * -EOPNOTSUPP for a well-formed sentence type this parser does not
 * decode (including proprietary "$P..." sentences).  @out is zeroed
 * on entry and left untouched-by-contract on error except for the
 * zeroing, so a caller can never consume a half-parsed fix.
 *
 * A no-fix GGA (quality 0, empty position) and a void RMC/GLL
 * (status 'V') are valid sentences: they return 0 with
 * fix_valid = false.  A sentence claiming a fix (GGA quality > 0,
 * RMC/GLL status 'A') without a position is rejected, as is any
 * scaled field that would overflow s32.
 */
int rodin_nmea_parse(const char *sentence, struct rodin_nmea_fix *out);

/* Claimants for connsys power/clock; bitmask, one bit per claimant. */
#define RODIN_CONNSYS_OWNER_NONE	0U
#define RODIN_CONNSYS_OWNER_COMBO	BIT(0) /* connsys combo drv */
#define RODIN_CONNSYS_OWNER_GPS		BIT(1)
#define RODIN_CONNSYS_OWNER_WIFI	BIT(2)
#define RODIN_CONNSYS_OWNER_BT		BIT(3)

/*
 * Reject double ownership of the shared connsys resources.
 * @power_claims/@clock_claims are RODIN_CONNSYS_OWNER_* masks.
 * The only acceptable states are "nobody owns it yet" (0) and
 * "the combo driver owns it" (OWNER_COMBO) -- independently for
 * power and clock.  Any function-level claim (GPS/Wi-Fi/BT), any
 * unknown bit, or more than one claimant returns -EBUSY.
 */
int rodin_connsys_ownership_check(u32 power_claims, u32 clock_claims);

#endif /* __RODIN_CONNSYS_NMEA_H */
