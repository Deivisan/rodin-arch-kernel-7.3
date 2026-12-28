/* SPDX-License-Identifier: GPL-2.0 */
#ifndef __RODIN_GPS_GATE_H
#define __RODIN_GPS_GATE_H

/*
 * GPS gate + internal control-message parser for the MT6899 connsys
 * GPS function (rodin, Linux 7.3).  NAO-FLASHABLE, HW=0.
 *
 * Ledger (driver parcial, disabled): GPS has no node/reg/IRQ of its
 * own in this tree; it lives inside the disabled consys combo
 * (Wi-Fi/BT/GPS) whose single power/clock owner would be the combo
 * driver.  The NMEA sentence parser already exists separately
 * (rodin-connsys-nmea.h).  What was missing, and what this file adds,
 * is the actuation side: a fail-closed gate that the probe calls
 * before anything else, and a strictly bounded parser for internal
 * start/stop/assistance request messages.
 *
 * The message envelope below is an INTERNAL ledger format, not a
 * hardware wire protocol: no transport, firmware, UART, MMIO,
 * regulator or clock is described or touched, and no compatible is
 * invented.  Parsing a message never authorises acting on it:
 * rodin_gps_start(), rodin_gps_stop() and rodin_gps_assist() return
 * -EPERM by construction while every RODIN_GPS_*_MEASURED constant
 * below is 0.  Flipping one is a deliberate, reviewed change that
 * must come with hardware evidence; the checker
 * (scripts/check-rodin-gps-gate.py) rejects any flip without it.
 */

#ifdef __KERNEL__
#include <linux/errno.h>
#include <linux/types.h>
#else
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
typedef int s32;
typedef unsigned int u32;
typedef unsigned short u16;
typedef unsigned char u8;
typedef long long s64;
typedef unsigned long long u64;
#endif

/* Gate inputs: all zero until measured on hardware (HW=0). */
#define RODIN_GPS_HW_MEASURED		0
#define RODIN_GPS_COMBO_OWNER_READY	0
#define RODIN_GPS_FIRMWARE_MEASURED	0
#define RODIN_GPS_TRANSPORT_MEASURED	0
#define RODIN_GPS_NODE_ENABLED		0

struct rodin_gps_gate_state {
	bool hw_measured;
	bool combo_owner_ready;
	bool firmware_measured;
	bool transport_measured;
	bool node_enabled;
};

/* State built only from the constants above; probe uses this. */
static inline struct rodin_gps_gate_state rodin_gps_gate_current(void)
{
	struct rodin_gps_gate_state st = {
		.hw_measured = RODIN_GPS_HW_MEASURED,
		.combo_owner_ready = RODIN_GPS_COMBO_OWNER_READY,
		.firmware_measured = RODIN_GPS_FIRMWARE_MEASURED,
		.transport_measured = RODIN_GPS_TRANSPORT_MEASURED,
		.node_enabled = RODIN_GPS_NODE_ENABLED,
	};

	return st;
}

/*
 * Fail-closed gate: 0 only if every input is true, -EPERM if any is
 * missing, -EINVAL for a NULL state.  With the constants above the
 * current state always yields -EPERM.
 */
int rodin_gps_gate_check(const struct rodin_gps_gate_state *st);

/* Internal control-message envelope (ledger format, not HW wire). */
#define RODIN_GPS_MSG_MAGIC0		'R'
#define RODIN_GPS_MSG_MAGIC1		'G'
#define RODIN_GPS_MSG_VERSION		1
#define RODIN_GPS_MSG_HDR_LEN		8
#define RODIN_GPS_MSG_MAX_LEN		64
#define RODIN_GPS_MSG_MAX_PAYLOAD	(RODIN_GPS_MSG_MAX_LEN - \
					 RODIN_GPS_MSG_HDR_LEN)
#define RODIN_GPS_MSG_MAX_SATS		32
/* Assistance time window: 2020-01-01 .. 2100-01-01 UTC, in ms. */
#define RODIN_GPS_TIME_MIN_MS		1577836800000ULL
#define RODIN_GPS_TIME_MAX_MS		4102444800000ULL
#define RODIN_GPS_LAT_MAX_UDEG		90000000
#define RODIN_GPS_LON_MAX_UDEG		180000000
#define RODIN_GPS_ALT_MIN_MM		(-500000)
#define RODIN_GPS_ALT_MAX_MM		10000000

enum rodin_gps_msg_type {
	RODIN_GPS_MSG_START = 1,
	RODIN_GPS_MSG_STOP = 2,
	RODIN_GPS_MSG_ASSIST_TIME = 3,
	RODIN_GPS_MSG_ASSIST_POSITION = 4,
	RODIN_GPS_MSG_ASSIST_EPHEMERIS = 5,
	RODIN_GPS_MSG_QUERY_STATUS = 6,
};

struct rodin_gps_msg {
	enum rodin_gps_msg_type type;
	u16 payload_len;
	/* ASSIST_TIME only; 0 otherwise. */
	u64 time_ms;
	/* ASSIST_POSITION only; microdegrees / millimetres. */
	s32 lat_udeg;
	s32 lon_udeg;
	s32 alt_mm;
	/* ASSIST_EPHEMERIS only: declared satellite count, 1..32. */
	u8 sat_count;
};

/*
 * Parse one complete envelope:
 *   [0]='R' [1]='G' [2]=version [3]=type [4..5]=payload_len LE
 *   [6..7]=crc16-ccitt LE over header[0..5] + payload, then payload.
 * Exact length required: truncated, trailing, oversized (>64),
 * unknown type/version, non-zero reserved bits in type, wrong
 * per-type payload length and out-of-range fields are all -EINVAL.
 * @out is zeroed on entry, so an error never leaves a half-message.
 */
int rodin_gps_msg_parse(const u8 *buf, unsigned int len,
			struct rodin_gps_msg *out);

/*
 * Actuation entry points.  Each parses/validates first, then the
 * gate denies: -EPERM by construction at HW=0, for every message,
 * including a perfectly formed one.  There is no success path.
 */
int rodin_gps_start(const u8 *buf, unsigned int len);
int rodin_gps_stop(const u8 *buf, unsigned int len);
int rodin_gps_assist(const u8 *buf, unsigned int len);

#endif /* __RODIN_GPS_GATE_H */
