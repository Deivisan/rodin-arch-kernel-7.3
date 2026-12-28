// SPDX-License-Identifier: GPL-2.0
/*
 * GPS gate + internal control-message parser, MT6899 connsys GPS
 * function (rodin, Linux 7.3).  NAO-FLASHABLE, HW=0.
 * See rodin-gps-gate.h: pure validation, no transport/firmware/
 * power/clock/MMIO, actuation denied -EPERM by construction.
 */

#ifdef __KERNEL__
#include <linux/string.h>
#else
#include <string.h>
#endif

#include "rodin-gps-gate.h"

int rodin_gps_gate_check(const struct rodin_gps_gate_state *st)
{
	if (!st)
		return -EINVAL;
	if (!st->hw_measured || !st->combo_owner_ready ||
	    !st->firmware_measured || !st->transport_measured ||
	    !st->node_enabled)
		return -EPERM;
	return 0;
}

static u16 crc16_update(u16 crc, const u8 *buf, unsigned int len)
{
	unsigned int i;
	int bit;

	for (i = 0; i < len; i++) {
		crc ^= (u16)buf[i] << 8;
		for (bit = 0; bit < 8; bit++)
			crc = (crc & 0x8000) ? (crc << 1) ^ 0x1021 :
					       crc << 1;
	}
	return crc;
}

static u16 get_le16(const u8 *p)
{
	return p[0] | ((u16)p[1] << 8);
}

static u32 get_le32(const u8 *p)
{
	return p[0] | ((u32)p[1] << 8) | ((u32)p[2] << 16) |
	       ((u32)p[3] << 24);
}

static u64 get_le64(const u8 *p)
{
	return get_le32(p) | ((u64)get_le32(p + 4) << 32);
}

/* Exact payload length per type; -1 = variable (ephemeris). */
static int expected_payload(enum rodin_gps_msg_type type)
{
	switch (type) {
	case RODIN_GPS_MSG_START:
	case RODIN_GPS_MSG_STOP:
	case RODIN_GPS_MSG_QUERY_STATUS:
		return 0;
	case RODIN_GPS_MSG_ASSIST_TIME:
		return 8;
	case RODIN_GPS_MSG_ASSIST_POSITION:
		return 12;
	case RODIN_GPS_MSG_ASSIST_EPHEMERIS:
		return -1;
	}
	return -2;
}

int rodin_gps_msg_parse(const u8 *buf, unsigned int len,
			struct rodin_gps_msg *out)
{
	const u8 *payload;
	u16 payload_len, crc_stored, crc_calc;
	int expected;

	if (!out)
		return -EINVAL;
	memset(out, 0, sizeof(*out));
	if (!buf || len < RODIN_GPS_MSG_HDR_LEN ||
	    len > RODIN_GPS_MSG_MAX_LEN)
		return -EINVAL;
	if (buf[0] != RODIN_GPS_MSG_MAGIC0 ||
	    buf[1] != RODIN_GPS_MSG_MAGIC1 ||
	    buf[2] != RODIN_GPS_MSG_VERSION)
		return -EINVAL;

	payload_len = get_le16(buf + 4);
	if (payload_len > RODIN_GPS_MSG_MAX_PAYLOAD ||
	    len != (unsigned int)RODIN_GPS_MSG_HDR_LEN + payload_len)
		return -EINVAL;

	/* CRC covers header[0..5] and payload; field itself excluded. */
	crc_stored = get_le16(buf + 6);
	crc_calc = crc16_update(0xffff, buf, 6);
	crc_calc = crc16_update(crc_calc, buf + RODIN_GPS_MSG_HDR_LEN,
				payload_len);
	if (crc_calc != crc_stored)
		return -EINVAL;

	expected = expected_payload(buf[3]);
	if (expected == -2)
		return -EINVAL;
	if (expected >= 0 && payload_len != (u16)expected)
		return -EINVAL;

	payload = buf + RODIN_GPS_MSG_HDR_LEN;
	out->type = buf[3];
	out->payload_len = payload_len;

	switch (out->type) {
	case RODIN_GPS_MSG_ASSIST_TIME:
		out->time_ms = get_le64(payload);
		if (out->time_ms < RODIN_GPS_TIME_MIN_MS ||
		    out->time_ms > RODIN_GPS_TIME_MAX_MS)
			goto invalid;
		break;
	case RODIN_GPS_MSG_ASSIST_POSITION:
		out->lat_udeg = (s32)get_le32(payload);
		out->lon_udeg = (s32)get_le32(payload + 4);
		out->alt_mm = (s32)get_le32(payload + 8);
		if (out->lat_udeg < -RODIN_GPS_LAT_MAX_UDEG ||
		    out->lat_udeg > RODIN_GPS_LAT_MAX_UDEG ||
		    out->lon_udeg < -RODIN_GPS_LON_MAX_UDEG ||
		    out->lon_udeg > RODIN_GPS_LON_MAX_UDEG ||
		    out->alt_mm < RODIN_GPS_ALT_MIN_MM ||
		    out->alt_mm > RODIN_GPS_ALT_MAX_MM)
			goto invalid;
		break;
	case RODIN_GPS_MSG_ASSIST_EPHEMERIS:
		/* payload[0] = sat count; rest opaque, never applied. */
		if (payload_len < 1 || payload[0] < 1 ||
		    payload[0] > RODIN_GPS_MSG_MAX_SATS ||
		    payload_len != (u16)(1 + payload[0]))
			goto invalid;
		out->sat_count = payload[0];
		break;
	default:
		break;
	}
	return 0;

invalid:
	memset(out, 0, sizeof(*out));
	return -EINVAL;
}

/*
 * Shared actuation path: the message must parse, must be of an
 * expected type, and then the gate still denies it.  No branch
 * returns success while the gate constants are zero, and there is
 * deliberately no code after the gate check to fall through to.
 */
static int rodin_gps_actuate(const u8 *buf, unsigned int len,
			     enum rodin_gps_msg_type want_a,
			     enum rodin_gps_msg_type want_b,
			     enum rodin_gps_msg_type want_c)
{
	struct rodin_gps_gate_state st = rodin_gps_gate_current();
	struct rodin_gps_msg msg;
	int rc;

	rc = rodin_gps_msg_parse(buf, len, &msg);
	if (rc)
		return rc;
	if (msg.type != want_a && msg.type != want_b &&
	    msg.type != want_c)
		return -EINVAL;
	return rodin_gps_gate_check(&st);
}

int rodin_gps_start(const u8 *buf, unsigned int len)
{
	return rodin_gps_actuate(buf, len, RODIN_GPS_MSG_START,
				 RODIN_GPS_MSG_START, RODIN_GPS_MSG_START);
}

int rodin_gps_stop(const u8 *buf, unsigned int len)
{
	return rodin_gps_actuate(buf, len, RODIN_GPS_MSG_STOP,
				 RODIN_GPS_MSG_STOP, RODIN_GPS_MSG_STOP);
}

int rodin_gps_assist(const u8 *buf, unsigned int len)
{
	return rodin_gps_actuate(buf, len, RODIN_GPS_MSG_ASSIST_TIME,
				 RODIN_GPS_MSG_ASSIST_POSITION,
				 RODIN_GPS_MSG_ASSIST_EPHEMERIS);
}
