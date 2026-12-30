// SPDX-License-Identifier: GPL-2.0
/*
 * Pure NMEA 0183 parser for the MT6899 connsys GPS function (rodin).
 * See rodin-connsys-nmea.h: no UART, no firmware, no power/clock
 * ownership, no MMIO.  Integer arithmetic only, fail-closed on every
 * framing, checksum, field-count and range violation.
 */

#ifdef __KERNEL__
#include <linux/string.h>
#else
#include <string.h>
#endif

#include "rodin-connsys-nmea.h"

#define MAX_FIELDS	24

struct field {
	const char *ptr;
	unsigned int len;
};

static bool is_digit(char c)
{
	return c >= '0' && c <= '9';
}

static int hex_val(char c)
{
	if (c >= '0' && c <= '9')
		return c - '0';
	if (c >= 'A' && c <= 'F')
		return c - 'A' + 10;
	if (c >= 'a' && c <= 'f')
		return c - 'a' + 10;
	return -1;
}

/* Split @buf[0..len) on commas.  Returns field count or -EINVAL. */
static int split_fields(const char *buf, unsigned int len,
			struct field *fields)
{
	unsigned int i, n = 0, start = 0;

	for (i = 0; i <= len; i++) {
		if (i == len || buf[i] == ',') {
			if (n >= MAX_FIELDS)
				return -EINVAL;
			fields[n].ptr = buf + start;
			fields[n].len = i - start;
			n++;
			start = i + 1;
		}
	}
	return (int)n;
}

static bool field_eq(const struct field *f, const char *s)
{
	unsigned int len = (unsigned int)strlen(s);

	return f->len == len && memcmp(f->ptr, s, len) == 0;
}

/*
 * Parse an unsigned decimal field scaled by 10^@scale_digits,
 * truncating (never rounding up) extra fractional digits.
 * Empty field: -ENODATA.  Anything else malformed: -EINVAL.
 */
static int parse_scaled(const struct field *f, unsigned int scale_digits,
			s32 *out)
{
	unsigned int i = 0, frac = 0;
	long long value = 0;
	bool any = false;

	if (f->len == 0)
		return -ENODATA;
	while (i < f->len && is_digit(f->ptr[i])) {
		value = value * 10 + (f->ptr[i] - '0');
		if (value > 100000000LL)
			return -EINVAL;
		any = true;
		i++;
	}
	if (!any)
		return -EINVAL;
	if (i < f->len && f->ptr[i] == '.') {
		i++;
		while (i < f->len && is_digit(f->ptr[i])) {
			if (frac < scale_digits) {
				value = value * 10 + (f->ptr[i] - '0');
				frac++;
			}
			i++;
		}
	}
	if (i != f->len)
		return -EINVAL;
	while (frac < scale_digits) {
		value *= 10;
		frac++;
	}
	/*
	 * The integer-part cap above does not bound the scaled
	 * result: "434303.7296" scales to 4343037296, which wraps
	 * in s32 to a plausible 48deg07 coordinate.  Reject any
	 * scaled value that does not fit s32 instead of letting
	 * the cast invent a position.
	 */
	if (value > 2147483647LL)
		return -EINVAL;
	*out = (s32)value;
	return 0;
}

/* Signed variant for altitude (metres -> millimetres). */
static int parse_altitude_mm(const struct field *f, s32 *out)
{
	struct field rest = *f;
	bool neg = false;
	int rc;

	if (f->len == 0)
		return -ENODATA;
	if (f->ptr[0] == '-' || f->ptr[0] == '+') {
		neg = f->ptr[0] == '-';
		rest.ptr++;
		rest.len--;
	}
	rc = parse_scaled(&rest, 3, out);
	if (rc)
		return rc;
	if (neg)
		*out = -*out;
	return 0;
}

/* "hhmmss" optionally ".fff" -> seconds of day. */
static int parse_utc(const struct field *f, s32 *out)
{
	unsigned int i;
	int hh, mm, ss;

	if (f->len == 0)
		return -ENODATA;
	if (f->len < 6)
		return -EINVAL;
	for (i = 0; i < 6; i++)
		if (!is_digit(f->ptr[i]))
			return -EINVAL;
	if (f->len > 6) {
		if (f->ptr[6] != '.' || f->len == 7)
			return -EINVAL;
		for (i = 7; i < f->len; i++)
			if (!is_digit(f->ptr[i]))
				return -EINVAL;
	}
	hh = (f->ptr[0] - '0') * 10 + (f->ptr[1] - '0');
	mm = (f->ptr[2] - '0') * 10 + (f->ptr[3] - '0');
	ss = (f->ptr[4] - '0') * 10 + (f->ptr[5] - '0');
	if (hh > 23 || mm > 59 || ss > 60) /* ss == 60: leap second */
		return -EINVAL;
	*out = hh * 3600 + mm * 60 + ss;
	return 0;
}

/*
 * Coordinate: latitude "ddmm.mmmm" / longitude "dddmm.mmmm" plus a
 * hemisphere field.  Result in microdegrees.  Minutes must be < 60
 * and the total must not exceed @max_deg (90 / 180).
 */
static int parse_coord(const struct field *value,
		       const struct field *hemi, char pos, char neg,
		       s32 max_deg, s32 *out)
{
	s32 scaled; /* degrees*100 + minutes, scaled by 10^4 */
	s32 deg, min_x10000;
	int rc;

	if (value->len == 0 && hemi->len == 0)
		return -ENODATA;
	if (hemi->len != 1 || (hemi->ptr[0] != pos && hemi->ptr[0] != neg))
		return -EINVAL;
	rc = parse_scaled(value, 4, &scaled);
	if (rc)
		return rc;
	deg = scaled / 1000000;
	min_x10000 = scaled % 1000000;
	if (min_x10000 >= 600000)
		return -EINVAL;
	if (deg > max_deg || (deg == max_deg && min_x10000 != 0))
		return -EINVAL;
	/* minutes -> microdegrees: min * 1e6 / 60, min is x10000 */
	*out = deg * 1000000 + (s32)(((long long)min_x10000 * 100) / 60);
	if (hemi->ptr[0] == neg)
		*out = -*out;
	return 0;
}

/* "ddmmyy" -> YYYYMMDD with real month lengths (2000+yy leap rule). */
static int parse_date(const struct field *f, s32 *out)
{
	static const u8 days_in_month[12] = {
		31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31
	};
	unsigned int i;
	int dd, mm, yy, max_day;

	if (f->len == 0)
		return -ENODATA;
	if (f->len != 6)
		return -EINVAL;
	for (i = 0; i < 6; i++)
		if (!is_digit(f->ptr[i]))
			return -EINVAL;
	dd = (f->ptr[0] - '0') * 10 + (f->ptr[1] - '0');
	mm = (f->ptr[2] - '0') * 10 + (f->ptr[3] - '0');
	yy = (f->ptr[4] - '0') * 10 + (f->ptr[5] - '0');
	if (mm < 1 || mm > 12 || dd < 1)
		return -EINVAL;
	max_day = days_in_month[mm - 1];
	if (mm == 2 && ((2000 + yy) % 4 == 0))
		max_day = 29;
	if (dd > max_day)
		return -EINVAL;
	*out = (2000 + yy) * 10000 + mm * 100 + dd;
	return 0;
}

static int parse_gga(const struct field *f, int n,
		     struct rodin_nmea_fix *out)
{
	int rc, lat_rc, lon_rc;

	/* $--GGA,time,lat,N,lon,E,quality,sats,hdop,alt,M,geoid,M,age,stn */
	if (n != 15)
		return -EINVAL;
	rc = parse_utc(&f[1], &out->utc_seconds);
	if (rc && rc != -ENODATA)
		return rc;
	lat_rc = parse_coord(&f[2], &f[3], 'N', 'S', 90, &out->lat_udeg);
	lon_rc = parse_coord(&f[4], &f[5], 'E', 'W', 180, &out->lon_udeg);
	if ((lat_rc && lat_rc != -ENODATA) ||
	    (lon_rc && lon_rc != -ENODATA))
		return -EINVAL;
	if (!lat_rc != !lon_rc)
		return -EINVAL; /* half a position is not a position */
	rc = parse_scaled(&f[6], 0, &out->fix_quality);
	if (rc || out->fix_quality > 8)
		return -EINVAL;
	if (out->fix_quality > 0 && lat_rc != 0)
		return -EINVAL; /* claims a fix, carries no position */
	rc = parse_scaled(&f[7], 0, &out->satellites);
	if (rc && rc != -ENODATA)
		return rc;
	if (out->satellites > 64)
		return -EINVAL;
	rc = parse_altitude_mm(&f[9], &out->altitude_mm);
	if (rc && rc != -ENODATA)
		return rc;
	if (f[10].len && !field_eq(&f[10], "M"))
		return -EINVAL;
	out->fix_valid = lat_rc == 0 && out->fix_quality > 0;
	if (out->fix_quality == 0 && lat_rc == 0)
		out->fix_valid = false; /* stale coords, no fix */
	return 0;
}

static int parse_rmc(const struct field *f, int n,
		     struct rodin_nmea_fix *out)
{
	s32 knots_x1000, course_x100;
	int rc, lat_rc, lon_rc;
	bool active;

	/* $--RMC,time,status,lat,N,lon,E,speed,course,date,magvar,E/W[,mode] */
	if (n != 12 && n != 13)
		return -EINVAL;
	rc = parse_utc(&f[1], &out->utc_seconds);
	if (rc && rc != -ENODATA)
		return rc;
	if (f[2].len != 1 || (f[2].ptr[0] != 'A' && f[2].ptr[0] != 'V'))
		return -EINVAL;
	active = f[2].ptr[0] == 'A';
	lat_rc = parse_coord(&f[3], &f[4], 'N', 'S', 90, &out->lat_udeg);
	lon_rc = parse_coord(&f[5], &f[6], 'E', 'W', 180, &out->lon_udeg);
	if ((lat_rc && lat_rc != -ENODATA) ||
	    (lon_rc && lon_rc != -ENODATA))
		return -EINVAL;
	if (!lat_rc != !lon_rc)
		return -EINVAL;
	if (active && lat_rc != 0)
		return -EINVAL; /* claims a fix, carries no position */
	rc = parse_scaled(&f[7], 3, &knots_x1000);
	if (rc && rc != -ENODATA)
		return rc;
	if (rc == 0) {
		if (knots_x1000 > 2000000) /* > 2000 kn: not this device */
			return -EINVAL;
		/* 1 kn = 1852 m/h exactly -> mm/s = kn * 1852 / 3.6 */
		out->speed_mm_s =
			(s32)(((long long)knots_x1000 * 1852) / 3600);
	}
	rc = parse_scaled(&f[8], 2, &course_x100);
	if (rc && rc != -ENODATA)
		return rc;
	if (rc == 0) {
		if (course_x100 >= 36000)
			return -EINVAL;
		out->course_cdeg = course_x100;
	}
	rc = parse_date(&f[9], &out->date_yyyymmdd);
	if (rc && rc != -ENODATA)
		return rc;
	out->fix_valid = active && lat_rc == 0;
	return 0;
}

static int parse_vtg(const struct field *f, int n,
		     struct rodin_nmea_fix *out)
{
	s32 course_x100, kmh_x1000, knots_x1000;
	int rc;

	/* $--VTG,course,T,course_m,M,speed_kn,N,speed_kmh,K[,mode] */
	if (n != 9 && n != 10)
		return -EINVAL;
	if ((f[2].len && !field_eq(&f[2], "T")) ||
	    (f[4].len && !field_eq(&f[4], "M")) ||
	    (f[6].len && !field_eq(&f[6], "N")) ||
	    (f[8].len && !field_eq(&f[8], "K")))
		return -EINVAL;
	rc = parse_scaled(&f[1], 2, &course_x100);
	if (rc && rc != -ENODATA)
		return rc;
	if (rc == 0) {
		if (course_x100 >= 36000)
			return -EINVAL;
		out->course_cdeg = course_x100;
	}
	/*
	 * Magnetic course (f[3]) and speed in knots (f[5]) are not
	 * reported, but they must not be garbage either: a sentence
	 * whose ignored fields are non-numeric or out of range is
	 * corrupt, and accepting it would let a mangled VTG pass as
	 * a valid speed/course report.  Same caps as RMC course and
	 * speed (360 deg, 2000 kn).
	 */
	rc = parse_scaled(&f[3], 2, &course_x100);
	if (rc && rc != -ENODATA)
		return rc;
	if (rc == 0 && course_x100 >= 36000)
		return -EINVAL;
	rc = parse_scaled(&f[5], 3, &knots_x1000);
	if (rc && rc != -ENODATA)
		return rc;
	if (rc == 0 && knots_x1000 > 2000000)
		return -EINVAL;
	rc = parse_scaled(&f[7], 3, &kmh_x1000);
	if (rc && rc != -ENODATA)
		return rc;
	if (rc == 0) {
		if (kmh_x1000 > 3704000)
			return -EINVAL;
		out->speed_mm_s = (s32)(((long long)kmh_x1000 * 1000) / 3600);
	}
	return 0;
}

static int parse_gll(const struct field *f, int n,
		     struct rodin_nmea_fix *out)
{
	int rc, lat_rc, lon_rc;
	bool active;

	/* $--GLL,lat,N,lon,E,time,status[,mode] */
	if (n != 7 && n != 8)
		return -EINVAL;
	lat_rc = parse_coord(&f[1], &f[2], 'N', 'S', 90, &out->lat_udeg);
	lon_rc = parse_coord(&f[3], &f[4], 'E', 'W', 180, &out->lon_udeg);
	if ((lat_rc && lat_rc != -ENODATA) ||
	    (lon_rc && lon_rc != -ENODATA))
		return -EINVAL;
	if (!lat_rc != !lon_rc)
		return -EINVAL; /* half a position is not a position */
	rc = parse_utc(&f[5], &out->utc_seconds);
	if (rc && rc != -ENODATA)
		return rc;
	if (f[6].len != 1 || (f[6].ptr[0] != 'A' && f[6].ptr[0] != 'V'))
		return -EINVAL;
	active = f[6].ptr[0] == 'A';
	if (active && lat_rc != 0)
		return -EINVAL; /* claims a fix, carries no position */
	out->fix_valid = active && lat_rc == 0;
	return 0;
}

/* Optional numeric field: empty is -ENODATA-tolerated, garbage is not. */
static int parse_opt_range(const struct field *f, unsigned int scale,
			   s32 min, s32 max)
{
	s32 value;
	int rc = parse_scaled(f, scale, &value);

	if (rc == -ENODATA)
		return 0;
	if (rc || value < min || value > max)
		return -EINVAL;
	return 0;
}

/*
 * GSA/GSV carry no fix decoded here, but they must still be
 * well-formed: accepting any field count or out-of-range value
 * would let a corrupt sentence pass as a valid report, breaking
 * the fail-closed contract at the top of this file.
 */
static int parse_gsa(const struct field *f, int n)
{
	int i;

	/* $--GSA,mode,fixtype,prn x12,pdop,hdop,vdop[,system] */
	if (n != 18 && n != 19)
		return -EINVAL;
	if (f[1].len != 1 || (f[1].ptr[0] != 'M' && f[1].ptr[0] != 'A'))
		return -EINVAL;
	if (f[2].len != 1 || f[2].ptr[0] < '1' || f[2].ptr[0] > '3')
		return -EINVAL;
	for (i = 3; i <= 14; i++)
		if (parse_opt_range(&f[i], 0, 1, 999))
			return -EINVAL;
	for (i = 15; i <= 17; i++)
		if (parse_opt_range(&f[i], 2, 0, 99999))
			return -EINVAL;
	if (n == 19 && parse_opt_range(&f[18], 0, 1, 99))
		return -EINVAL;
	return 0;
}

static int parse_gsv(const struct field *f, int n)
{
	static const s32 group_max[4] = { 999, 90, 359, 99 };
	s32 total, msg, in_view;
	unsigned int groups, g, i;
	bool signal_id = false;

	/* $--GSV,total,msg,inview,(prn,elev,azim,snr) x<=4[,signal] */
	if (n < 4)
		return -EINVAL;
	if ((n - 4) % 4 == 0) {
		groups = (n - 4) / 4;
	} else if ((n - 5) % 4 == 0) {
		groups = (n - 5) / 4;
		signal_id = true;
	} else {
		return -EINVAL;
	}
	if (groups > 4)
		return -EINVAL;
	if (parse_scaled(&f[1], 0, &total) || total < 1 || total > 99)
		return -EINVAL;
	if (parse_scaled(&f[2], 0, &msg) || msg < 1 || msg > total)
		return -EINVAL;
	if (parse_scaled(&f[3], 0, &in_view) || in_view > 99 ||
	    groups > (unsigned int)in_view)
		return -EINVAL;
	for (g = 0; g < groups; g++)
		for (i = 0; i < 4; i++)
			if (parse_opt_range(&f[4 + g * 4 + i], 0,
					    i == 0 ? 1 : 0, group_max[i]))
				return -EINVAL;
	if (signal_id && f[n - 1].len &&
	    (f[n - 1].len != 1 || hex_val(f[n - 1].ptr[0]) < 0))
		return -EINVAL;
	return 0;
}

int rodin_nmea_parse(const char *sentence, struct rodin_nmea_fix *out)
{
	struct field fields[MAX_FIELDS];
	struct rodin_nmea_fix tmp;
	unsigned int len, body_len, i;
	int n, hi, lo;
	u8 checksum = 0;

	if (!sentence || !out)
		return -EINVAL;
	memset(out, 0, sizeof(*out));
	out->utc_seconds = -1;
	out->fix_quality = -1;
	out->satellites = -1;
	out->altitude_mm = -1;
	out->speed_mm_s = -1;
	out->course_cdeg = -1;
	out->date_yyyymmdd = -1;

	len = (unsigned int)strlen(sentence);
	/* Optional CRLF/LF terminator, nothing else may follow *HH. */
	while (len && (sentence[len - 1] == '\n' || sentence[len - 1] == '\r'))
		len--;
	if (len < 10 || len > RODIN_NMEA_MAX_LEN)
		return -EINVAL;
	if (sentence[0] != '$' || sentence[len - 3] != '*')
		return -EINVAL;
	hi = hex_val(sentence[len - 2]);
	lo = hex_val(sentence[len - 1]);
	if (hi < 0 || lo < 0)
		return -EINVAL;
	body_len = len - 4; /* between '$' and '*', exclusive */
	for (i = 0; i < body_len; i++) {
		char c = sentence[1 + i];

		/* Printable ASCII only: no NUL/control/DEL/high bytes,
		 * no second '$' or '*' smuggled inside the body.
		 */
		if (c < 0x20 || c > 0x7e || c == '$' || c == '*')
			return -EINVAL;
		checksum ^= (u8)c;
	}
	if (checksum != (u8)((hi << 4) | lo))
		return -EINVAL;

	n = split_fields(sentence + 1, body_len, fields);
	if (n < 1)
		return -EINVAL;
	/* Address field: 2-char talker + 3-char type.  "$P..." is a
	 * proprietary sentence, never a fix: refuse to decode it.
	 */
	if (fields[0].len != 5)
		return -EOPNOTSUPP;
	if (fields[0].ptr[0] < 'A' || fields[0].ptr[0] > 'Z' ||
	    fields[0].ptr[1] < 'A' || fields[0].ptr[1] > 'Z')
		return -EINVAL;

	tmp = *out;
	memcpy(tmp.talker, fields[0].ptr, 2);
	tmp.talker[2] = '\0';

	if (memcmp(fields[0].ptr + 2, "GGA", 3) == 0) {
		tmp.type = RODIN_NMEA_GGA;
		if (parse_gga(fields, n, &tmp))
			return -EINVAL;
	} else if (memcmp(fields[0].ptr + 2, "RMC", 3) == 0) {
		tmp.type = RODIN_NMEA_RMC;
		if (parse_rmc(fields, n, &tmp))
			return -EINVAL;
	} else if (memcmp(fields[0].ptr + 2, "VTG", 3) == 0) {
		tmp.type = RODIN_NMEA_VTG;
		if (parse_vtg(fields, n, &tmp))
			return -EINVAL;
	} else if (memcmp(fields[0].ptr + 2, "GLL", 3) == 0) {
		/* GLL carries a position: validate it like GGA/RMC
		 * instead of reporting the type sight unseen, or a
		 * 91-degree latitude would pass as a valid sentence.
		 */
		tmp.type = RODIN_NMEA_GLL;
		if (parse_gll(fields, n, &tmp))
			return -EINVAL;
	} else if (memcmp(fields[0].ptr + 2, "GSA", 3) == 0) {
		/* Recognised but not decoded into a fix here; still
		 * validate the sentence instead of inventing fields.
		 */
		tmp.type = RODIN_NMEA_GSA;
		if (parse_gsa(fields, n))
			return -EINVAL;
	} else if (memcmp(fields[0].ptr + 2, "GSV", 3) == 0) {
		tmp.type = RODIN_NMEA_GSV;
		if (parse_gsv(fields, n))
			return -EINVAL;
	} else {
		return -EOPNOTSUPP;
	}

	*out = tmp;
	return 0;
}

int rodin_connsys_ownership_check(u32 power_claims, u32 clock_claims)
{
	const u32 known = RODIN_CONNSYS_OWNER_COMBO |
			  RODIN_CONNSYS_OWNER_GPS |
			  RODIN_CONNSYS_OWNER_WIFI |
			  RODIN_CONNSYS_OWNER_BT;

	/*
	 * Single-owner rule: power and clock each belong to nobody
	 * yet, or to the connsys combo driver alone.  A GPS (or
	 * Wi-Fi/BT) function claiming either is exactly the double
	 * possession this lane must reject -- the combo is powered
	 * as one block, functions never power it themselves.
	 */
	if (power_claims & ~known || clock_claims & ~known)
		return -EBUSY;
	if (power_claims != RODIN_CONNSYS_OWNER_NONE &&
	    power_claims != RODIN_CONNSYS_OWNER_COMBO)
		return -EBUSY;
	if (clock_claims != RODIN_CONNSYS_OWNER_NONE &&
	    clock_claims != RODIN_CONNSYS_OWNER_COMBO)
		return -EBUSY;
	return 0;
}
