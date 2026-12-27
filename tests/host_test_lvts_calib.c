// SPDX-License-Identifier: GPL-2.0
/*
 * Host test: MT6899 LVTS calibration proof gate, fail-closed.
 * HW=0, NAO-FLASHABLE.  All words/ranges below are synthetic
 * test vectors, NOT calibration data and NOT proven ranges.
 */
#include <stdio.h>
#include <string.h>

#include "mt6899-lvts-calib.h"

static int checks;
static int failures;

#define CHECK(cond, name) do { \
	checks++; \
	if (!(cond)) { \
		printf("FAIL %s\n", name); \
		failures++; \
	} \
} while (0)

/*
 * Independent layout oracle (docs/real/lvts39-evidencia-vendor.md):
 * deliberately NOT read from the header under test, so a drifted
 * length/offset in the header fails here instead of being
 * mirrored into the vectors.
 */
static const uint32_t expected_lengths[MT6899_LVTS_CALIB_NUM_CELLS] = {
	52U, 8U, 4U, 12U, 20U, 4U, 4U, 8U, 4U,
};
static const unsigned int
expected_offsets[MT6899_LVTS_CALIB_NUM_CELLS] = {
	0U, 13U, 15U, 16U, 19U, 24U, 25U, 26U, 28U,
};

static uint32_t lens[MT6899_LVTS_CALIB_NUM_CELLS];
static uint32_t words[MT6899_LVTS_CALIB_NUM_WORDS];
static struct mt6899_lvts_calib_range
	ranges[MT6899_LVTS_CALIB_NUM_WORDS];
static struct mt6899_lvts_calib_proof proof;

static void reset_synthetic(void)
{
	unsigned int i;

	memcpy(lens, expected_lengths, sizeof(lens));
	for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++) {
		words[i] = 100U + i;	/* synthetic */
		ranges[i].min = 10U;	/* synthetic */
		ranges[i].max = 1000U;	/* synthetic */
	}
	proof.fallback_known = true;
	proof.fallback_active = false;
	proof.provider_proven = true;
	proof.ranges = ranges;
	proof.num_ranges = MT6899_LVTS_CALIB_NUM_WORDS;
}

int main(void)
{
	unsigned int cell, i;
	uint32_t out;

	/* Header layout must match the independent oracle. */
	{
		unsigned int first = 0;

		for (cell = 0; cell < MT6899_LVTS_CALIB_NUM_CELLS;
		     cell++) {
			CHECK(mt6899_lvts_calib_cell_lengths[cell] ==
			      expected_lengths[cell],
			      "comprimento-vs-oraculo");
			CHECK(first == expected_offsets[cell],
			      "offset-cumulativo-vs-oraculo");
			first += expected_lengths[cell] / 4U;
		}
		CHECK(first == MT6899_LVTS_CALIB_NUM_WORDS &&
		      first * 4U == MT6899_LVTS_CALIB_TOTAL_BYTES,
		      "layout-fecha-29-words-116B");
	}

	/* Structurally proven synthetic set: validation only. */
	reset_synthetic();
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) == 0,
	      "sintetico-valido-so-estrutura");
	/* ...but enabling and extraction still refuse. */
	CHECK(mt6899_lvts_calib_enable_gate(lens, words, &proof) ==
	      -ENODEV, "enable-sempre-enodev");
	out = 0xdeadbeefU;
	CHECK(mt6899_lvts_calib_coefficient(lens, words, &proof, 0,
					    &out) == -ENODEV &&
	      out == 0xdeadbeefU, "coeficiente-nunca-entregue");
	CHECK(mt6899_lvts_calib_coefficient(lens, words, &proof,
					    MT6899_LVTS_CALIB_NUM_WORDS,
					    &out) == -EINVAL &&
	      out == 0xdeadbeefU, "coeficiente-indice-fora");
	CHECK(mt6899_lvts_calib_coefficient(lens, words, &proof, 0,
					    NULL) == -EINVAL,
	      "coeficiente-out-null");
	/* Extraction refuses at every index, not only 0. */
	for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++) {
		reset_synthetic();
		out = 0xdeadbeefU;
		CHECK(mt6899_lvts_calib_coefficient(lens, words,
						    &proof, i, &out) ==
		      -ENODEV && out == 0xdeadbeefU,
		      "coeficiente-todos-indices-enodev");
	}
	/* A magic first word is not a success path anywhere. */
	reset_synthetic();
	words[0] = 0x12345678U;
	out = 0xdeadbeefU;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ERANGE, "magic-nao-valida");
	CHECK(mt6899_lvts_calib_enable_gate(lens, words, &proof) ==
	      -ERANGE, "magic-nao-habilita");
	CHECK(mt6899_lvts_calib_coefficient(lens, words, &proof, 28,
					    &out) == -ERANGE &&
	      out == 0xdeadbeefU, "magic-nao-extrai");

	/* NULL inputs. */
	reset_synthetic();
	CHECK(mt6899_lvts_calib_validate_proof(NULL, words, &proof) ==
	      -EINVAL, "null-lengths");
	CHECK(mt6899_lvts_calib_validate_proof(lens, NULL, &proof) ==
	      -EINVAL, "null-words");
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, NULL) ==
	      -EINVAL, "null-proof");

	/* Exact per-cell lengths: short, long, redistributed. */
	for (cell = 0; cell < MT6899_LVTS_CALIB_NUM_CELLS; cell++) {
		reset_synthetic();
		lens[cell] -= 4U;
		CHECK(mt6899_lvts_calib_validate_proof(lens, words,
						       &proof) == -EINVAL,
		      "celula-curta");
		reset_synthetic();
		lens[cell] += 4U;
		CHECK(mt6899_lvts_calib_validate_proof(lens, words,
						       &proof) == -EINVAL,
		      "celula-longa");
	}
	reset_synthetic();
	lens[0] -= 4U;
	lens[1] += 4U;	/* total still 116 */
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -EINVAL, "redistribuido-mesmo-total");

	/* Missing proof is an error, never a default. */
	reset_synthetic();
	proof.fallback_known = false;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "fallback-desconhecido");
	reset_synthetic();
	proof.fallback_active = true;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "fallback-ativo");
	reset_synthetic();
	proof.provider_proven = false;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "provider-nao-provado");
	reset_synthetic();
	proof.ranges = NULL;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "sem-tabela-faixas");
	reset_synthetic();
	proof.num_ranges = MT6899_LVTS_CALIB_NUM_WORDS - 1U;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "tabela-faixas-curta");
	reset_synthetic();
	proof.num_ranges = MT6899_LVTS_CALIB_NUM_WORDS + 1U;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "tabela-faixas-longa");

	/*
	 * Per-cell presence: one dead cell among live ones must
	 * fail (the lab shape check passes this).  All-zero and
	 * all-ones, each cell in turn.
	 */
	for (cell = 0; cell < MT6899_LVTS_CALIB_NUM_CELLS; cell++) {
		unsigned int first = expected_offsets[cell];
		unsigned int count = expected_lengths[cell] / 4U;

		reset_synthetic();
		for (i = 0; i < count; i++)
			words[first + i] = 0U;
		CHECK(mt6899_lvts_calib_validate_proof(lens, words,
						       &proof) == -ENODATA,
		      "celula-all-zero");
		reset_synthetic();
		for (i = 0; i < count; i++)
			words[first + i] = 0xffffffffU;
		CHECK(mt6899_lvts_calib_validate_proof(lens, words,
						       &proof) == -ENODATA,
		      "celula-all-ones");
	}
	reset_synthetic();
	memset(words, 0, sizeof(words));
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "global-all-zero-fallback");
	reset_synthetic();
	memset(words, 0xff, sizeof(words));
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "global-all-ones");

	/*
	 * Constant fill: a multi-word cell repeating one
	 * in-range word is missing data (unprogrammed or
	 * read-failed efuse test pattern), not calibration.
	 * 500U lies inside the synthetic ranges, so every
	 * case below passed validation before this gate.
	 */
	for (cell = 0; cell < MT6899_LVTS_CALIB_NUM_CELLS; cell++) {
		unsigned int first = expected_offsets[cell];
		unsigned int count = expected_lengths[cell] / 4U;

		if (count < 2U)
			continue;
		reset_synthetic();
		for (i = 0; i < count; i++)
			words[first + i] = 500U;
		CHECK(mt6899_lvts_calib_validate_proof(lens, words,
						       &proof) == -ENODATA,
		      "celula-fill-constante");
		/* One differing word: presence is proven again. */
		words[first + count - 1U] = 501U;
		CHECK(mt6899_lvts_calib_validate_proof(lens, words,
						       &proof) == 0,
		      "celula-fill-mais-um-diferente");
	}
	reset_synthetic();
	for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++)
		words[i] = 500U;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "global-fill-constante");
	CHECK(mt6899_lvts_calib_enable_gate(lens, words, &proof) ==
	      -ENODATA, "enable-fill-constante");
	/* Single-word cells are trivially constant: still valid. */
	reset_synthetic();
	words[expected_offsets[2]] = 500U;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) == 0,
	      "celula-1word-constante-ok");

	/*
	 * Binary pattern: alternating two in-range values over
	 * all 29 words passes every per-cell check (no
	 * multi-word cell is constant) but is a test pattern,
	 * not calibration.  Both phases, and extraction too.
	 */
	reset_synthetic();
	for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++)
		words[i] = (i & 1U) ? 501U : 500U;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "padrao-binario-alternado");
	CHECK(mt6899_lvts_calib_enable_gate(lens, words, &proof) ==
	      -ENODATA, "enable-padrao-binario");
	out = 0xdeadbeefU;
	CHECK(mt6899_lvts_calib_coefficient(lens, words, &proof, 0,
					    &out) == -ENODATA &&
	      out == 0xdeadbeefU, "extracao-padrao-binario");
	reset_synthetic();
	for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++)
		words[i] = (i & 1U) ? 500U : 501U;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "padrao-binario-fase-invertida");
	/*
	 * A third distinct word is not data again: 500/501
	 * are still duplicated across different cells, so
	 * two cells share coefficient words (see unicidade
	 * block below).  This passed before that gate.
	 */
	words[28] = 502U;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "padrao-binario-mais-um-duplicado-entre-celulas");

	/* Malformed / vacuous range tables prove nothing. */
	reset_synthetic();
	ranges[7].min = 1001U;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -EINVAL, "faixa-invertida");
	reset_synthetic();
	ranges[7].min = 0U;
	ranges[7].max = 0xffffffffU;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -EINVAL, "faixa-vacua-full-u32");
	/*
	 * Sentinel-inclusive ranges: either bound alone reaching
	 * 0 / all-ones admits a missing/saturated word (and a
	 * near-vacuous range proves nothing), even when the
	 * current word is live and the cell stays present via
	 * its other words.  All four passed before this gate.
	 */
	reset_synthetic();
	ranges[7].min = 0U;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -EINVAL, "faixa-inclui-zero-sentinela");
	reset_synthetic();
	ranges[7].max = 0xffffffffU;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -EINVAL, "faixa-inclui-ones-sentinela");
	reset_synthetic();
	ranges[0].min = 0U;
	ranges[0].max = 0xfffffffeU;	/* near-vacuous */
	words[0] = 0U;	/* sentinel word, 13-word cell live */
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -EINVAL, "word-zero-sentinela-celula-viva");
	reset_synthetic();
	ranges[0].min = 1U;
	ranges[0].max = 0xffffffffU;	/* near-vacuous */
	words[0] = 0xffffffffU;	/* saturated word, cell live */
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -EINVAL, "word-ones-sentinela-celula-viva");

	/*
	 * Out-of-range coefficient: -ERANGE at every position,
	 * above and below; never clamped or defaulted.  Exact
	 * boundaries are structurally accepted.
	 */
	for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++) {
		reset_synthetic();
		words[i] = ranges[i].max + 1U;
		CHECK(mt6899_lvts_calib_validate_proof(lens, words,
						       &proof) == -ERANGE,
		      "coef-acima-da-faixa");
		reset_synthetic();
		words[i] = ranges[i].min - 1U;
		CHECK(mt6899_lvts_calib_validate_proof(lens, words,
						       &proof) == -ERANGE,
		      "coef-abaixo-da-faixa");
	}
	reset_synthetic();
	words[0] = ranges[0].min;
	words[1] = ranges[1].max;
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) == 0,
	      "coef-nas-fronteiras");
	/* Out-of-range also blocks enable/extraction, out intact. */
	reset_synthetic();
	words[3] = ranges[3].max + 1U;
	out = 0xdeadbeefU;
	CHECK(mt6899_lvts_calib_enable_gate(lens, words, &proof) ==
	      -ERANGE, "enable-fora-da-faixa");
	CHECK(mt6899_lvts_calib_coefficient(lens, words, &proof, 3,
					    &out) == -ERANGE &&
	      out == 0xdeadbeefU, "extracao-fora-da-faixa");

	/*
	 * Per-cell extraction gate: last in-cell word of every
	 * cell still refuses -ENODEV (out intact); the word
	 * right after it is the next cell's first word and is
	 * -EINVAL, never an alias of this cell.  Bounds use the
	 * independent oracle lengths, not the header's.
	 */
	for (cell = 0; cell < MT6899_LVTS_CALIB_NUM_CELLS; cell++) {
		unsigned int count = expected_lengths[cell] / 4U;

		reset_synthetic();
		out = 0xdeadbeefU;
		CHECK(mt6899_lvts_calib_cell_coefficient(
			      lens, words, &proof, cell, count - 1U,
			      &out) == -ENODEV &&
		      out == 0xdeadbeefU,
		      "celula-ultima-word-enodev");
		reset_synthetic();
		out = 0xdeadbeefU;
		CHECK(mt6899_lvts_calib_cell_coefficient(
			      lens, words, &proof, cell, count,
			      &out) == -EINVAL &&
		      out == 0xdeadbeefU,
		      "celula-word-seguinte-eh-outra-celula");
	}
	reset_synthetic();
	out = 0xdeadbeefU;
	CHECK(mt6899_lvts_calib_cell_coefficient(
		      lens, words, &proof,
		      MT6899_LVTS_CALIB_NUM_CELLS, 0U, &out) ==
	      -EINVAL && out == 0xdeadbeefU, "celula-indice-fora");
	CHECK(mt6899_lvts_calib_cell_coefficient(
		      lens, words, &proof, 1000U, 0U, &out) ==
	      -EINVAL && out == 0xdeadbeefU, "celula-indice-enorme");
	CHECK(mt6899_lvts_calib_cell_coefficient(
		      lens, words, &proof, 0U, 0U, NULL) == -EINVAL,
	      "celula-out-null");
	/* Proof failure propagates through the per-cell gate. */
	reset_synthetic();
	proof.fallback_known = false;
	out = 0xdeadbeefU;
	CHECK(mt6899_lvts_calib_cell_coefficient(
		      lens, words, &proof, 8U, 0U, &out) ==
	      -ENODATA && out == 0xdeadbeefU,
	      "celula-fallback-desconhecido");
	reset_synthetic();
	words[expected_offsets[2]] = ranges[expected_offsets[2]].max + 1U;
	out = 0xdeadbeefU;
	CHECK(mt6899_lvts_calib_cell_coefficient(
		      lens, words, &proof, 2U, 0U, &out) ==
	      -ERANGE && out == 0xdeadbeefU,
	      "celula-fora-da-faixa");
	/* Cell bound is decided before proof, like flat index. */
	reset_synthetic();
	proof.fallback_known = false;
	out = 0xdeadbeefU;
	CHECK(mt6899_lvts_calib_cell_coefficient(
		      lens, words, &proof,
		      MT6899_LVTS_CALIB_NUM_CELLS, 0U, &out) ==
	      -EINVAL && out == 0xdeadbeefU,
	      "celula-bound-antes-da-prova");

	/*
	 * Unicidade entre celulas: a coefficient word duplicated
	 * in a different cell means two sensors/cells share one
	 * coefficient (copied or aliased efuse data), even when
	 * the value is in range, the set has many distinct
	 * words and no cell is constant.  Every case below
	 * passed validation before this gate.  A repeat inside
	 * one cell is not rejected here: the field layout is
	 * unproven and constant fill already covers a cell
	 * carrying no data.
	 */
	reset_synthetic();
	words[expected_offsets[8]] = words[expected_offsets[2]];
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "coef-duplicado-celulas-1word");
	reset_synthetic();
	words[expected_offsets[1]] = words[0];
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "coef-duplicado-celula0-na-celula1");
	reset_synthetic();
	words[expected_offsets[5]] = 500U;	/* in range */
	words[expected_offsets[6]] = 500U;	/* same, other cell */
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -ENODATA, "coef-duplicado-in-range-500");
	/* Every ordered pair of single-word cells: 2, 5, 6, 8. */
	{
		static const unsigned int single[4] = { 2U, 5U, 6U, 8U };
		unsigned int a, b;

		for (a = 0; a < 4U; a++) {
			for (b = 0; b < 4U; b++) {
				if (a == b)
					continue;
				reset_synthetic();
				words[expected_offsets[single[b]]] =
					words[expected_offsets[single[a]]];
				CHECK(mt6899_lvts_calib_validate_proof(
					      lens, words, &proof) ==
				      -ENODATA,
				      "coef-duplicado-par-1word");
			}
		}
	}
	/* Repeat inside one cell only: still structurally ok. */
	reset_synthetic();
	words[1] = words[0];
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) == 0,
	      "coef-repetido-na-mesma-celula-ok");
	/* Duplication also blocks enable/extraction, out intact. */
	reset_synthetic();
	words[expected_offsets[8]] = words[expected_offsets[2]];
	CHECK(mt6899_lvts_calib_enable_gate(lens, words, &proof) ==
	      -ENODATA, "enable-coef-duplicado");
	out = 0xdeadbeefU;
	CHECK(mt6899_lvts_calib_coefficient(lens, words, &proof,
					    expected_offsets[8], &out) ==
	      -ENODATA && out == 0xdeadbeefU,
	      "extracao-coef-duplicado");

	/*
	 * Sentinel coefficient: one zero (or all-ones) word is
	 * missing/saturated data at every position, even with
	 * a valid range table and the rest of its cell live.
	 * It is -ENODATA, not a coefficient outside a range.
	 */
	for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++) {
		reset_synthetic();
		words[i] = 0U;
		CHECK(mt6899_lvts_calib_validate_proof(lens, words,
						       &proof) == -ENODATA,
		      "coef-zero-sentinela");
		reset_synthetic();
		words[i] = 0xffffffffU;
		CHECK(mt6899_lvts_calib_validate_proof(lens, words,
						       &proof) == -ENODATA,
		      "coef-ones-sentinela");
	}

	/*
	 * Degenerate range (min == max) proves nothing: it
	 * restates the word instead of bounding it, even when
	 * the word equals that single admitted value.
	 */
	reset_synthetic();
	ranges[7].min = words[7];
	ranges[7].max = words[7];
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -EINVAL, "faixa-degenerada-min-eq-max");
	reset_synthetic();
	for (i = 0; i < MT6899_LVTS_CALIB_NUM_WORDS; i++) {
		ranges[i].min = words[i];
		ranges[i].max = words[i];
	}
	CHECK(mt6899_lvts_calib_validate_proof(lens, words, &proof) ==
	      -EINVAL, "faixas-degeneradas-tautologicas");

	if (failures) {
		printf("LVTS-CALIB HOST FAIL %d/%d\n", failures, checks);
		return 1;
	}
	printf("LVTS-CALIB HOST PASS %d checks\n", checks);
	return 0;
}
