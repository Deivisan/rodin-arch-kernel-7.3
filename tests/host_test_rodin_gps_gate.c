/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Host harness for rodin-gps-gate.c (offline, NAO-FLASHABLE, HW=0).
 * Not built into the kernel image; tests/test_rodin_gps_gate.py
 * compiles gate + harness with the host cc and runs it.
 * Exit 0 and "RODIN_GPS_GATE_TEST_OK <n>" only if every case,
 * including the deterministic light fuzz, matches.
 */
#include <stdio.h>
#include <string.h>

#include "../drivers/gnss/rodin-gps-gate.h"

static int failures;
static int cases;

#define CHECK(cond, name) do { \
	cases++; \
	if (!(cond)) { \
		printf("FAIL %s (line %d)\n", name, __LINE__); \
		failures++; \
	} \
} while (0)

static unsigned short crc16(const unsigned char *buf, unsigned int len)
{
	unsigned short crc = 0xffff;
	unsigned int i;
	int bit;

	for (i = 0; i < len; i++) {
		crc ^= (unsigned short)buf[i] << 8;
		for (bit = 0; bit < 8; bit++)
			crc = (crc & 0x8000) ? (crc << 1) ^ 0x1021 :
					       crc << 1;
	}
	return crc;
}

/* Build a well-formed envelope; returns total length. */
static unsigned int build(unsigned char *buf, unsigned char type,
			  const unsigned char *payload,
			  unsigned int payload_len)
{
	unsigned short crc;

	buf[0] = 'R';
	buf[1] = 'G';
	buf[2] = 1;
	buf[3] = type;
	buf[4] = payload_len & 0xff;
	buf[5] = payload_len >> 8;
	if (payload_len)
		memcpy(buf + 8, payload, payload_len);
	crc = crc16(buf, 6);
	/* Continue over payload: recompute with a scratch copy. */
	{
		unsigned char scratch[64];
		unsigned int i;

		memcpy(scratch, buf, 6);
		for (i = 0; i < payload_len; i++)
			scratch[6 + i] = payload[i];
		crc = crc16(scratch, 6 + payload_len);
	}
	buf[6] = crc & 0xff;
	buf[7] = crc >> 8;
	return 8 + payload_len;
}

static void put_le64(unsigned char *p, unsigned long long v)
{
	int i;

	for (i = 0; i < 8; i++)
		p[i] = (v >> (8 * i)) & 0xff;
}

static void put_le32(unsigned char *p, unsigned int v)
{
	int i;

	for (i = 0; i < 4; i++)
		p[i] = (v >> (8 * i)) & 0xff;
}

int main(void)
{
	unsigned char buf[80], payload[40];
	struct rodin_gps_gate_state st = rodin_gps_gate_current();
	struct rodin_gps_gate_state all = { 1, 1, 1, 1, 1 };
	struct rodin_gps_msg m;
	unsigned int n;
	int i;

	/* Gate: current constants deny; only all-true passes. */
	CHECK(rodin_gps_gate_check(&st) == -EPERM, "gate-current-eperm");
	CHECK(rodin_gps_gate_check(NULL) == -EINVAL, "gate-null");
	CHECK(rodin_gps_gate_check(&all) == 0, "gate-all-true");
	for (i = 0; i < 5; i++) {
		struct rodin_gps_gate_state one = all;

		((bool *)&one)[i] = false;
		CHECK(rodin_gps_gate_check(&one) == -EPERM,
		      "gate-one-missing");
	}

	/* Valid messages parse, but actuation is always -EPERM. */
	n = build(buf, RODIN_GPS_MSG_START, NULL, 0);
	CHECK(rodin_gps_msg_parse(buf, n, &m) == 0 &&
	      m.type == RODIN_GPS_MSG_START, "parse-start");
	CHECK(rodin_gps_start(buf, n) == -EPERM, "start-eperm");
	CHECK(rodin_gps_stop(buf, n) == -EINVAL, "start-as-stop");
	n = build(buf, RODIN_GPS_MSG_STOP, NULL, 0);
	CHECK(rodin_gps_stop(buf, n) == -EPERM, "stop-eperm");

	put_le64(payload, 1767225600000ULL); /* 2026-01-01 UTC ms */
	n = build(buf, RODIN_GPS_MSG_ASSIST_TIME, payload, 8);
	CHECK(rodin_gps_msg_parse(buf, n, &m) == 0 &&
	      m.time_ms == 1767225600000ULL, "parse-assist-time");
	CHECK(rodin_gps_assist(buf, n) == -EPERM, "assist-time-eperm");

	put_le32(payload, (unsigned int)-12345678);
	put_le32(payload + 4, 87654321);
	put_le32(payload + 8, 500000);
	n = build(buf, RODIN_GPS_MSG_ASSIST_POSITION, payload, 12);
	CHECK(rodin_gps_msg_parse(buf, n, &m) == 0 &&
	      m.lat_udeg == -12345678 && m.lon_udeg == 87654321,
	      "parse-assist-pos");
	CHECK(rodin_gps_assist(buf, n) == -EPERM, "assist-pos-eperm");

	payload[0] = 3;
	payload[1] = 1;
	payload[2] = 2;
	payload[3] = 3;
	n = build(buf, RODIN_GPS_MSG_ASSIST_EPHEMERIS, payload, 4);
	CHECK(rodin_gps_msg_parse(buf, n, &m) == 0 && m.sat_count == 3,
	      "parse-assist-eph");
	CHECK(rodin_gps_assist(buf, n) == -EPERM, "assist-eph-eperm");

	/* Framing / limits / ranges: all -EINVAL, out zeroed. */
	n = build(buf, RODIN_GPS_MSG_START, NULL, 0);
	CHECK(rodin_gps_msg_parse(buf, n - 1, &m) == -EINVAL, "truncated");
	CHECK(m.type == 0 && m.payload_len == 0, "out-zeroed-on-error");
	buf[n] = 0;
	CHECK(rodin_gps_msg_parse(buf, n + 1, &m) == -EINVAL, "trailing");
	CHECK(rodin_gps_msg_parse(NULL, n, &m) == -EINVAL, "null-buf");
	CHECK(rodin_gps_msg_parse(buf, n, NULL) == -EINVAL, "null-out");
	memset(buf, 0, sizeof(buf));
	CHECK(rodin_gps_msg_parse(buf, 65, &m) == -EINVAL, "oversized");
	n = build(buf, RODIN_GPS_MSG_START, NULL, 0);
	buf[0] = 'X';
	CHECK(rodin_gps_msg_parse(buf, n, &m) == -EINVAL, "bad-magic");
	n = build(buf, 99, NULL, 0);
	CHECK(rodin_gps_msg_parse(buf, n, &m) == -EINVAL, "bad-type");
	n = build(buf, RODIN_GPS_MSG_START, payload, 1);
	CHECK(rodin_gps_msg_parse(buf, n, &m) == -EINVAL, "start-payload");
	put_le64(payload, 1);
	n = build(buf, RODIN_GPS_MSG_ASSIST_TIME, payload, 8);
	CHECK(rodin_gps_msg_parse(buf, n, &m) == -EINVAL, "time-range");
	put_le32(payload, 90000001);
	put_le32(payload + 4, 0);
	put_le32(payload + 8, 0);
	n = build(buf, RODIN_GPS_MSG_ASSIST_POSITION, payload, 12);
	CHECK(rodin_gps_msg_parse(buf, n, &m) == -EINVAL, "lat-range");
	payload[0] = 33;
	n = build(buf, RODIN_GPS_MSG_ASSIST_EPHEMERIS, payload, 34);
	CHECK(rodin_gps_msg_parse(buf, n, &m) == -EINVAL, "sat-range");
	n = build(buf, RODIN_GPS_MSG_START, NULL, 0);
	buf[6] ^= 0xff;
	CHECK(rodin_gps_msg_parse(buf, n, &m) == -EINVAL, "bad-crc");
	CHECK(rodin_gps_start(buf, n) == -EINVAL, "bad-crc-not-eperm");

	/*
	 * Light deterministic fuzz: mutate a valid assist-position
	 * envelope with an LCG.  Invariants: never crash; an accepted
	 * message is always in-range and actuation still -EPERM; a
	 * rejected one leaves @m zeroed.
	 */
	put_le32(payload, 1000000);
	put_le32(payload + 4, 2000000);
	put_le32(payload + 8, 0);
	n = build(buf, RODIN_GPS_MSG_ASSIST_POSITION, payload, 12);
	{
		unsigned int seed = 0x6899;
		int iter, accepted = 0;

		for (iter = 0; iter < 20000; iter++) {
			unsigned char mut[80];
			unsigned int len = n;
			int rc;

			memcpy(mut, buf, n);
			seed = seed * 1664525u + 1013904223u;
			mut[(seed >> 16) % n] ^= (seed >> 24) & 0xff;
			if ((seed & 0x3f) == 0)
				len = (seed >> 8) % 80;
			rc = rodin_gps_msg_parse(mut, len, &m);
			if (rc == 0) {
				accepted++;
				CHECK(m.lat_udeg >= -90000000 &&
				      m.lat_udeg <= 90000000 &&
				      m.lon_udeg >= -180000000 &&
				      m.lon_udeg <= 180000000,
				      "fuzz-accepted-in-range");
				CHECK(rodin_gps_assist(mut, len) == -EPERM ||
				      rodin_gps_start(mut, len) == -EPERM ||
				      rodin_gps_stop(mut, len) == -EPERM,
				      "fuzz-actuate-eperm");
			} else {
				CHECK(rc == -EINVAL && m.type == 0,
				      "fuzz-rejected-zeroed");
			}
		}
		CHECK(accepted < 20000, "fuzz-not-all-accepted");
		printf("fuzz accepted=%d/20000\n", accepted);
	}

	if (failures) {
		printf("RODIN_GPS_GATE_TEST_FAIL %d/%d\n", failures, cases);
		return 1;
	}
	printf("RODIN_GPS_GATE_TEST_OK %d\n", cases);
	return 0;
}
