// SPDX-License-Identifier: GPL-2.0
/*
 * Host harness for rodin-connsys-nmea.c (offline, NAO-FLASHABLE).
 * Not built into the kernel image; tests/test_rodin_connsys_nmea.py
 * compiles parser + harness with the host cc and runs it.
 * Exit 0 and "RODIN_NMEA_TEST_OK <n>" only if every case matches.
 */
#include <stdio.h>
#include <string.h>

#include "rodin-connsys-nmea.h"

static int failures;
static int cases;

#define CHECK(cond, name) do { \
	cases++; \
	if (!(cond)) { \
		printf("FAIL %s (line %d)\n", name, __LINE__); \
		failures++; \
	} \
} while (0)

static int parse(const char *s, struct rodin_nmea_fix *fix)
{
	return rodin_nmea_parse(s, fix);
}

int main(void)
{
	struct rodin_nmea_fix f;

	/* ---- valid sentences ---- */
	CHECK(parse("$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,"
		    "545.4,M,46.9,M,,*47\r\n", &f) == 0, "gga-ok");
	CHECK(f.type == RODIN_NMEA_GGA && f.fix_valid, "gga-fix");
	CHECK(strcmp(f.talker, "GP") == 0, "gga-talker");
	CHECK(f.utc_seconds == 12 * 3600 + 35 * 60 + 19, "gga-utc");
	/* 48 + 7.038/60 = 48.117300 deg; 11 + 31/60 = 11.516666 */
	CHECK(f.lat_udeg == 48117300, "gga-lat");
	CHECK(f.lon_udeg == 11516666, "gga-lon");
	CHECK(f.fix_quality == 1 && f.satellites == 8, "gga-quality");
	CHECK(f.altitude_mm == 545400, "gga-alt");

	CHECK(parse("$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,"
		    "084.4,230394,003.1,W*6A", &f) == 0, "rmc-ok");
	CHECK(f.type == RODIN_NMEA_RMC && f.fix_valid, "rmc-fix");
	CHECK(f.date_yyyymmdd == 20940323, "rmc-date");
	CHECK(f.course_cdeg == 8440, "rmc-course");
	/* 22.4 kn * 1852 / 3.6 = 11523 mm/s (integer truncation) */
	CHECK(f.speed_mm_s == 11523, "rmc-speed");

	/* No-fix GGA: valid sentence, no position claimed. */
	CHECK(parse("$GNGGA,000000,,,,,0,00,,,M,,M,,*78", &f) == 0,
	      "gga-nofix-ok");
	CHECK(!f.fix_valid && f.fix_quality == 0, "gga-nofix-flag");

	/* Southern/western hemispheres, negative altitude. */
	CHECK(parse("$GPGGA,235959,8959.999,S,17959.999,W,2,12,1.0,"
		    "-15.5,M,0.0,M,,*6F", &f) == 0, "gga-sw-ok");
	CHECK(f.lat_udeg < 0 && f.lon_udeg < 0 && f.altitude_mm == -15500,
	      "gga-sw-signs");

	/* Void RMC: valid sentence, fix_valid false. */
	CHECK(parse("$GNRMC,120000,V,,,,,,,010126,,,N*4A", &f) == 0,
	      "rmc-void-ok");
	CHECK(!f.fix_valid && f.date_yyyymmdd == 20260101, "rmc-void-flag");

	CHECK(parse("$GPVTG,084.4,T,,M,022.4,N,41.5,K*5C", &f) == 0,
	      "vtg-ok");
	CHECK(f.course_cdeg == 8440 && f.speed_mm_s == 11527, "vtg-values");

	/* Recognised, not decoded: type reported, no invented fix. */
	CHECK(parse("$GPGSA,A,3,04,05,,09,12,,,,,,,,1.8,1.0,1.5*35", &f) == 0,
	      "gsa-ok");
	CHECK(f.type == RODIN_NMEA_GSA && !f.fix_valid, "gsa-type");
	CHECK(parse("$GPGSV,2,1,08,01,40,083,46,02,17,308,41*74", &f) == 0,
	      "gsv-ok");
	CHECK(f.type == RODIN_NMEA_GSV && !f.fix_valid, "gsv-type");

	/* Malformed GSA/GSV: recognised type is not a free pass. */
	CHECK(parse("$GPGSA,X,9,04,05,,09,12,,,,,,,,2.5,1.3,2.1*2C",
		    &f) < 0, "gsa-mode-fixtype");
	CHECK(parse("$GPGSV,1,1,01,01,91,083,46*48", &f) < 0,
	      "gsv-elev-over");
	CHECK(parse("$GPGSV,1,2,01,01,40,083,46*47", &f) < 0,
	      "gsv-msg-over-total");

	/* Lowercase checksum hex is legal NMEA. */
	CHECK(parse("$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,"
		    "084.4,230394,003.1,W*6a", &f) == 0, "cksum-lower");

	/* ---- invalid sentences: all must be rejected ---- */
	CHECK(parse(NULL, &f) < 0, "null");
	CHECK(parse("", &f) < 0, "empty");
	CHECK(parse("GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,"
		    "545.4,M,46.9,M,,*47", &f) < 0, "no-dollar");
	/* Corrupted checksum (valid sentence ends *47). */
	CHECK(parse("$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,"
		    "545.4,M,46.9,M,,*46", &f) < 0, "bad-checksum");
	/* One payload digit flipped, checksum now stale. */
	CHECK(parse("$GPGGA,123519,4807.039,N,01131.000,E,1,08,0.9,"
		    "545.4,M,46.9,M,,*47", &f) < 0, "tampered-payload");
	/* Trailing garbage after *HH. */
	CHECK(parse("$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,"
		    "545.4,M,46.9,M,,*47XX", &f) < 0, "trailing-garbage");
	/* Proprietary sentence: never decoded as a fix. */
	CHECK(parse("$PMTK001,314,3*36", &f) == -95 /* -EOPNOTSUPP */,
	      "proprietary");
	/* Unknown type with a *valid* checksum ($GPXXX,1*52). */
	CHECK(parse("$GPXXX,1*52", &f) < 0, "unknown-type");
	/* Minutes >= 60 (checksum recomputed for the bad payload). */
	CHECK(parse("$GPGGA,123519,4860.000,N,01131.000,E,1,08,0.9,"
		    "545.4,M,46.9,M,,*4D", &f) < 0, "minutes-60");
	/* Latitude beyond the pole: 91 degrees. */
	CHECK(parse("$GPGGA,123519,9100.000,N,01131.000,E,1,08,0.9,"
		    "545.4,M,46.9,M,,*4F", &f) < 0, "lat-91");
	/* Bad hemisphere. */
	CHECK(parse("$GPGGA,123519,4807.038,X,01131.000,E,1,08,0.9,"
		    "545.4,M,46.9,M,,*51", &f) < 0, "bad-hemi");
	/* Impossible time 24:00:00. */
	CHECK(parse("$GPGGA,240000,4807.038,N,01131.000,E,1,08,0.9,"
		    "545.4,M,46.9,M,,*4C", &f) < 0, "time-24h");
	/* Impossible date 31 Feb. */
	CHECK(parse("$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,"
		    "084.4,310294,003.1,W*68", &f) < 0, "date-31feb");
	/* RMC claims active fix but carries no position. */
	CHECK(parse("$GPRMC,120000,A,,,,,,,010126,,,N*43", &f) < 0,
	      "rmc-active-nopos");
	/* Half a position (lat only) in GGA. */
	CHECK(parse("$GPGGA,123519,4807.038,N,,,1,08,0.9,545.4,M,"
		    "46.9,M,,*2E", &f) < 0, "gga-half-pos");
	/* Wrong field count (truncated GGA, checksum fixed up). */
	CHECK(parse("$GPGGA,123519,4807.038,N*27", &f) < 0,
	      "gga-truncated");
	/* Overlong sentence (> 82 chars) even with valid framing. */
	{
		char big[128];
		int i;

		strcpy(big, "$GPGGA,");
		for (i = 0; i < 90; i++)
			strcat(big, "1");
		strcat(big, "*00");
		CHECK(parse(big, &f) < 0, "overlong");
	}
	/* Embedded second '$' (sentence injection). */
	CHECK(parse("$GPGGA,$GPRMC,1*00", &f) < 0, "injection");
	/* Non-numeric coordinate. */
	CHECK(parse("$GPGGA,123519,abcd,N,01131.000,E,1,08,0.9,"
		    "545.4,M,46.9,M,,*5D", &f) < 0, "coord-alpha");
	/* Longitude beyond the antimeridian: 181 degrees. */
	CHECK(parse("$GPGGA,123519,4807.038,N,18100.000,E,1,08,0.9,"
		    "545.4,M,46.9,M,,*4D", &f) < 0, "lon-181");
	/* GGA claims a fix (quality 1) but position fields are empty:
	 * an empty required field must not become a 0.0 coordinate.
	 */
	CHECK(parse("$GPGGA,123519,,,,,1,08,0.9,545.4,M,46.9,M,,*7E",
		    &f) < 0, "gga-fix-nopos");
	/* Scaled-field overflow: 434303.7296 scales past s32 and used
	 * to wrap into a plausible 48deg07 fix; reject, never wrap.
	 */
	CHECK(parse("$GPGGA,123519,434303.7296,N,01131.000,E,1,08,0.9,"
		    "545.4,M,46.9,M,,*7E", &f) < 0, "coord-overflow");
	CHECK(!f.fix_valid, "coord-overflow-nofix");

	/* GLL carries a position and is validated like GGA/RMC. */
	CHECK(parse("$GPGLL,4807.038,N,01131.000,E,123519,A,A*48",
		    &f) == 0, "gll-ok");
	CHECK(f.type == RODIN_NMEA_GLL && f.fix_valid &&
	      f.lat_udeg == 48117300 && f.lon_udeg == 11516666,
	      "gll-fix");
	CHECK(parse("$GPGLL,9100.000,N,01131.000,E,123519,A,A*40",
		    &f) < 0, "gll-lat-91");
	CHECK(parse("$GPGLL,,,,,123519,A,A*71", &f) < 0,
	      "gll-active-nopos");
	/* Void GLL: valid sentence, fix_valid false. */
	CHECK(parse("$GPGLL,,,,,123519,V,N*69", &f) == 0, "gll-void-ok");
	CHECK(!f.fix_valid, "gll-void-flag");

	/* VTG ignored fields are still validated: magnetic course
	 * and knots garbage/out-of-range must not pass as valid.
	 */
	CHECK(parse("$GPVTG,084.4,T,090.0,M,022.4,N,41.5,K*7B", &f) == 0,
	      "vtg-mag-ok");
	CHECK(parse("$GPVTG,084.4,T,garbage,M,022.4,N,41.5,K*29", &f) < 0,
	      "vtg-mag-alpha");
	CHECK(parse("$GPVTG,084.4,T,,M,garbage,N,41.5,K*03", &f) < 0,
	      "vtg-knots-alpha");
	CHECK(parse("$GPVTG,084.4,T,360.0,M,022.4,N,41.5,K*77", &f) < 0,
	      "vtg-mag-360");
	CHECK(parse("$GPVTG,084.4,T,,M,2000.1,N,41.5,K*6B", &f) < 0,
	      "vtg-knots-over");

	/* ---- connsys ownership: single owner or nobody ---- */
	CHECK(rodin_connsys_ownership_check(0, 0) == 0, "own-none");
	CHECK(rodin_connsys_ownership_check(RODIN_CONNSYS_OWNER_COMBO,
					    RODIN_CONNSYS_OWNER_COMBO) == 0,
	      "own-combo");
	CHECK(rodin_connsys_ownership_check(RODIN_CONNSYS_OWNER_COMBO,
					    0) == 0, "own-combo-power");
	/* GPS claiming power or clock: double possession, reject. */
	CHECK(rodin_connsys_ownership_check(RODIN_CONNSYS_OWNER_GPS,
					    0) < 0, "own-gps-power");
	CHECK(rodin_connsys_ownership_check(0,
					    RODIN_CONNSYS_OWNER_GPS) < 0,
	      "own-gps-clock");
	/* Two claimants at once, even if one is the combo. */
	CHECK(rodin_connsys_ownership_check(
		RODIN_CONNSYS_OWNER_COMBO | RODIN_CONNSYS_OWNER_WIFI,
		RODIN_CONNSYS_OWNER_COMBO) < 0, "own-double-power");
	CHECK(rodin_connsys_ownership_check(
		RODIN_CONNSYS_OWNER_COMBO,
		RODIN_CONNSYS_OWNER_BT | RODIN_CONNSYS_OWNER_GPS) < 0,
	      "own-double-clock");
	/* Unknown claimant bit. */
	CHECK(rodin_connsys_ownership_check(1U << 9, 0) < 0,
	      "own-unknown-bit");

	if (failures) {
		printf("RODIN_NMEA_TEST_FAIL %d/%d\n", failures, cases);
		return 1;
	}
	printf("RODIN_NMEA_TEST_OK %d\n", cases);
	return 0;
}
