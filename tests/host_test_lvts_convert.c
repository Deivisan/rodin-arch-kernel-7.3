// SPDX-License-Identifier: GPL-2.0
/*
 * Host test: MT6899 LVTS raw->mC conversion machinery and
 * disabled provider.  HW=0, NAO-FLASHABLE.
 *
 * Every coefficient below is SYNTHETIC, chosen so the
 * expected milli-Celsius values are exact by hand; none is
 * a vendor/upstream coefficient and none may be copied
 * into the driver.  Expected values are literals, not
 * recomputed with the header's formula, so a swapped
 * coefficient, flipped sign or dropped bound fails here.
 */
#include <stdio.h>
#include <string.h>

#include "mt6899-lvts-convert.h"

static int checks;
static int failures;

#define CHECK(cond, name) do { \
	checks++; \
	if (!(cond)) { \
		printf("FAIL %s\n", name); \
		failures++; \
	} \
} while (0)

#define SENTINEL 0x12345678

static int32_t out;

static void expect_ok(const struct mt6899_lvts_convert_coef *coef,
		      uint32_t raw, int32_t expected,
		      const char *name)
{
	out = SENTINEL;
	CHECK(mt6899_lvts_convert_raw_to_mc(coef, raw, &out) == 0 &&
	      out == expected, name);
}

static void expect_err(const struct mt6899_lvts_convert_coef *coef,
		       uint32_t raw, int expected, const char *name)
{
	out = SENTINEL;
	CHECK(mt6899_lvts_convert_raw_to_mc(coef, raw, &out) ==
	      expected && out == SENTINEL, name);
}

int main(void)
{
	/* Synthetic A: mC = -10000 + 3*raw/2, raw 0..65535. */
	const struct mt6899_lvts_convert_coef a = {
		.slope_num = 3, .slope_den = 2, .offset_mc = -10000,
		.raw_min = 0, .raw_max = 65535,
	};
	/* Synthetic B: negative slope, mC = 90000 - 3*raw/2. */
	const struct mt6899_lvts_convert_coef b = {
		.slope_num = -3, .slope_den = 2, .offset_mc = 90000,
		.raw_min = 100, .raw_max = 65535,
	};
	struct mt6899_lvts_convert_coef bad;

	/* Exact values incl. truncation toward zero. */
	expect_ok(&a, 0, -10000, "a-raw-min");
	expect_ok(&a, 1, -9999, "a-trunca-1.5");
	expect_ok(&a, 2, -9997, "a-raw-2");
	expect_ok(&a, 6666, -1, "a-quase-zero");
	expect_ok(&a, 6667, 0, "a-zero");
	expect_ok(&a, 65535, 88302, "a-raw-max");
	expect_ok(&b, 100, 89850, "b-raw-min");
	expect_ok(&b, 101, 89849, "b-trunca-negativo");
	expect_ok(&b, 65535, -8302, "b-raw-max-sinal");

	/* Raw borders: outside is -ERANGE, never clamped. */
	expect_err(&a, 65536, -ERANGE, "a-acima-raw-max");
	expect_err(&a, 0xffffffffU, -ERANGE, "a-raw-u32-max");
	expect_err(&b, 99, -ERANGE, "b-abaixo-raw-min");
	expect_err(&b, 0, -ERANGE, "b-raw-zero-fora");

	/* Malformed coefficient sets prove nothing. */
	bad = a; bad.slope_den = 0;
	expect_err(&bad, 10, -EINVAL, "den-zero");
	bad = a; bad.slope_num = 0;
	expect_err(&bad, 10, -EINVAL, "slope-zero");
	bad = a; bad.raw_min = 200; bad.raw_max = 100;
	expect_err(&bad, 150, -EINVAL, "dominio-invertido");
	bad = a; bad.raw_min = 0; bad.raw_max = 0xffffffffU;
	expect_err(&bad, 10, -EINVAL, "dominio-vacuo-full-u32");
	/* Effectively constant: swing < 1 mC over the domain. */
	bad = a; bad.slope_num = 1; bad.slope_den = 0xffffffffU;
	expect_err(&bad, 65535, -EINVAL, "quase-constante-den-enorme");
	bad = a; bad.slope_num = 1; bad.slope_den = 65536;
	expect_err(&bad, 65535, -EINVAL, "swing-abaixo-1mc");
	bad = a; bad.raw_min = 1000; bad.raw_max = 1000;
	expect_err(&bad, 1000, -EINVAL, "dominio-degenerado-ponto");
	bad = a; bad.slope_num = -1; bad.slope_den = 0xffffffffU;
	expect_err(&bad, 65535, -EINVAL, "quase-constante-negativo");
	/* Boundary: swing exactly 1 mC is not constant. */
	bad = a; bad.slope_num = 1; bad.slope_den = 65535;
	bad.offset_mc = 0;
	expect_ok(&bad, 65535, 1, "swing-exato-1mc");
	CHECK(mt6899_lvts_convert_raw_to_mc(NULL, 0, &out) ==
	      -EINVAL, "coef-null");
	CHECK(mt6899_lvts_convert_raw_to_mc(&a, 0, NULL) ==
	      -EINVAL, "out-null");

	/*
	 * Overflow borders (vendor u32-overflow class): exact
	 * s64 product, s32 result range-checked, no wrap.
	 */
	{
		const struct mt6899_lvts_convert_coef big = {
			.slope_num = 2147483647, .slope_den = 1,
			.offset_mc = 0, .raw_min = 0,
			.raw_max = 0xfffffffeU,
		};
		const struct mt6899_lvts_convert_coef neg = {
			.slope_num = -2147483647 - 1, .slope_den = 1,
			.offset_mc = 0, .raw_min = 0,
			.raw_max = 0xfffffffeU,
		};
		const struct mt6899_lvts_convert_coef edge = {
			.slope_num = 1, .slope_den = 1,
			.offset_mc = 1, .raw_min = 0,
			.raw_max = 0xfffffffeU,
		};

		expect_ok(&big, 1, 2147483647, "s32-max-exato");
		expect_err(&big, 2, -ERANGE, "acima-s32-max");
		expect_err(&big, 0xfffffffeU, -ERANGE,
			   "produto-max-sem-wrap");
		expect_ok(&neg, 1, -2147483647 - 1, "s32-min-exato");
		expect_err(&neg, 2, -ERANGE, "abaixo-s32-min");
		expect_err(&edge, 2147483647U, -ERANGE,
			   "offset-estoura-s32");
		expect_ok(&edge, 2147483646U, 2147483647,
			  "offset-na-fronteira");
	}

	/*
	 * Provider stays disabled: even a structurally proven
	 * synthetic calibration set + well-formed coefficients
	 * yields -ENODEV with *out untouched; proof/coef/raw
	 * errors propagate exactly.
	 */
	{
		static const uint32_t lens[MT6899_LVTS_CALIB_NUM_CELLS] = {
			52U, 8U, 4U, 12U, 20U, 4U, 4U, 8U, 4U,
		};
		uint32_t words[MT6899_LVTS_CALIB_NUM_WORDS];
		struct mt6899_lvts_calib_range
			ranges[MT6899_LVTS_CALIB_NUM_WORDS];
		struct mt6899_lvts_calib_proof proof;
		unsigned int i;

		for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++) {
			words[i] = 100U + i;
			ranges[i].min = 10U;
			ranges[i].max = 1000U;
		}
		proof.fallback_known = true;
		proof.fallback_active = false;
		proof.provider_proven = true;
		proof.ranges = ranges;
		proof.num_ranges = MT6899_LVTS_CALIB_NUM_WORDS;

		out = SENTINEL;
		CHECK(mt6899_lvts_provider_raw_to_mc(
			      lens, words, &proof, &a, 6667, &out) ==
		      -ENODEV && out == SENTINEL,
		      "provider-disabled-sempre-enodev");
		out = SENTINEL;
		CHECK(mt6899_lvts_provider_raw_to_mc(
			      NULL, NULL, NULL, &a, 6667, &out) ==
		      -EINVAL && out == SENTINEL,
		      "provider-sem-prova");
		proof.fallback_active = true;
		out = SENTINEL;
		CHECK(mt6899_lvts_provider_raw_to_mc(
			      lens, words, &proof, &a, 6667, &out) ==
		      -ENODATA && out == SENTINEL,
		      "provider-fallback-ativo");
		proof.fallback_active = false;
		out = SENTINEL;
		CHECK(mt6899_lvts_provider_raw_to_mc(
			      lens, words, &proof, &a, 65536, &out) ==
		      -ERANGE && out == SENTINEL,
		      "provider-raw-fora");
		CHECK(mt6899_lvts_provider_raw_to_mc(
			      lens, words, &proof, &a, 0, NULL) ==
		      -EINVAL, "provider-out-null");
	}


	/*
	 * Channel provider: identity, channel bound and an
	 * exact 29-entry coefficient table are required
	 * before calibration/conversion, and even then the
	 * answer is -ENODEV with *out untouched.
	 */
	{
		static const uint32_t lens[MT6899_LVTS_CALIB_NUM_CELLS] = {
			52U, 8U, 4U, 12U, 20U, 4U, 4U, 8U, 4U,
		};
		uint32_t words[MT6899_LVTS_CALIB_NUM_WORDS];
		struct mt6899_lvts_calib_range
			ranges[MT6899_LVTS_CALIB_NUM_WORDS];
		struct mt6899_lvts_calib_proof proof;
		struct mt6899_lvts_convert_coef
			coefs[MT6899_LVTS_GATE_NUM_CHANNELS];
		struct mt6899_lvts_gate_data gate = {
			.compatible = "mediatek,mt6899-lvts",
			.num_reg_windows = 4,
			.num_channels = 29,
			.hw_validated = false,
			.calibration_described = false,
			.providers_described = false,
			.cooling_allowed = false,
		};
		unsigned int i;

		for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++) {
			words[i] = 100U + i;
			ranges[i].min = 10U;
			ranges[i].max = 1000U;
		}
		for (i = 0; i < MT6899_LVTS_GATE_NUM_CHANNELS; i++)
			coefs[i] = a;
		proof.fallback_known = true;
		proof.fallback_active = false;
		proof.provider_proven = true;
		proof.ranges = ranges;
		proof.num_ranges = MT6899_LVTS_CALIB_NUM_WORDS;

#define CHAN(ch, tbl, n, rawv) \
	mt6899_lvts_provider_channel_raw_to_mc(&gate, ch, lens, \
		words, &proof, tbl, n, rawv, &out)
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 29, 6667) == -ENODEV &&
		      out == SENTINEL, "canal0-disabled");
		out = SENTINEL;
		CHECK(CHAN(28, coefs, 29, 6667) == -ENODEV &&
		      out == SENTINEL, "canal28-disabled");
		out = SENTINEL;
		CHECK(CHAN(29, coefs, 29, 6667) == -EINVAL &&
		      out == SENTINEL, "canal29-alias");
		out = SENTINEL;
		CHECK(CHAN(0xffffffffU, coefs, 29, 6667) == -EINVAL &&
		      out == SENTINEL, "canal-max-alias");
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 1, 6667) == -ENODATA &&
		      out == SENTINEL, "coef-unico-alias-todos");
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 28, 6667) == -ENODATA &&
		      out == SENTINEL, "tabela-28");
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 30, 6667) == -ENODATA &&
		      out == SENTINEL, "tabela-30");
		out = SENTINEL;
		CHECK(CHAN(0, NULL, 29, 6667) == -ENODATA &&
		      out == SENTINEL, "tabela-null");
		coefs[17].slope_den = 0;
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 29, 6667) == -EINVAL &&
		      out == SENTINEL, "coef-outro-canal-lixo");
		coefs[17] = a;
		coefs[28].raw_min = 0;
		coefs[28].raw_max = 0xffffffffU;
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 29, 6667) == -EINVAL &&
		      out == SENTINEL, "coef-outro-canal-vacuo");
		coefs[28] = a;
		coefs[17].slope_num = 1;
		coefs[17].slope_den = 0xffffffffU;
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 29, 6667) == -EINVAL &&
		      out == SENTINEL,
		      "coef-outro-canal-constante");
		coefs[17] = a;
		coefs[13].slope_num = -a.slope_num;
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 29, 6667) == -EINVAL &&
		      out == SENTINEL,
		      "coef-sinal-misturado-outro-canal");
		coefs[13] = a;
		coefs[0].slope_num = -a.slope_num;
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 29, 6667) == -EINVAL &&
		      out == SENTINEL,
		      "coef-sinal-misturado-canal0");
		coefs[0] = a;
		for (i = 0; i < MT6899_LVTS_GATE_NUM_CHANNELS; i++)
			coefs[i] = b;
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 29, 6667) == -ENODEV &&
		      out == SENTINEL,
		      "coef-sinal-negativo-consistente");
		for (i = 0; i < MT6899_LVTS_GATE_NUM_CHANNELS; i++)
			coefs[i] = a;
		gate.compatible = "mediatek,mt6999-lvts";
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 29, 6667) == -EINVAL &&
		      out == SENTINEL, "identidade-errada");
		gate.compatible = "mediatek,mt6899-lvts";
		gate.hw_validated = true;
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 29, 6667) == -EINVAL &&
		      out == SENTINEL, "claim-hw-validado");
		gate.hw_validated = false;
		out = SENTINEL;
		CHECK(mt6899_lvts_provider_channel_raw_to_mc(
			      NULL, 0, lens, words, &proof,
			      coefs, 29, 6667, &out) == -EINVAL &&
		      out == SENTINEL, "gate-null");
		out = SENTINEL;
		CHECK(CHAN(0, coefs, 29, 65536) == -ERANGE &&
		      out == SENTINEL, "canal-raw-fora");
#undef CHAN
	}

	if (failures) {
		printf("LVTS-CONVERT HOST FAIL %d/%d\n",
		       failures, checks);
		return 1;
	}
	printf("LVTS-CONVERT HOST PASS %d checks\n", checks);
	return 0;
}
