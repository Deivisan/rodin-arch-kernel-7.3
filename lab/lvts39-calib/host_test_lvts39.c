// SPDX-License-Identifier: GPL-2.0-only
/* Host test lane 39: forma exata, fallback e overflow. HW=0. */
#include <stdio.h>
#include <string.h>

#include "lvts39_calib_shape.h"

static int failures;

#define CHECK(cond, name) do { \
	if (!(cond)) { \
		printf("FAIL %s\n", name); \
		failures++; \
	} \
} while (0)

int main(void)
{
	uint32_t lens[LVTS39_NUM_CELLS];
	uint32_t words[LVTS39_WORDS];
	unsigned int i;

	memcpy(lens, lvts39_cell_lengths, sizeof(lens));
	memset(words, 0, sizeof(words));
	words[0] = 1U; /* marcador sintetico, nao calibracao */

	CHECK(lvts39_validate_shape(lens, words, true) ==
	      LVTS39_SHAPE_OK, "forma-exata");
	CHECK(lvts39_validate_shape(NULL, words, true) ==
	      LVTS39_SHAPE_NULL, "null-lengths");
	CHECK(lvts39_validate_shape(lens, NULL, true) ==
	      LVTS39_SHAPE_NULL, "null-words");
	CHECK(lvts39_validate_shape(lens, NULL, false) ==
	      LVTS39_SHAPE_OK, "sem-valores-so-forma");

	/* Curto, longo e redistribuido com o mesmo total. */
	for (i = 0; i < LVTS39_NUM_CELLS; i++) {
		uint32_t bad[LVTS39_NUM_CELLS];

		memcpy(bad, lens, sizeof(bad));
		bad[i] -= 4U;
		CHECK(lvts39_validate_shape(bad, words, true) ==
		      LVTS39_SHAPE_LENGTH, "celula-curta");
		memcpy(bad, lens, sizeof(bad));
		bad[i] += 4U;
		CHECK(lvts39_validate_shape(bad, words, true) ==
		      LVTS39_SHAPE_LENGTH, "celula-longa");
	}
	{
		uint32_t redist[LVTS39_NUM_CELLS];

		memcpy(redist, lens, sizeof(redist));
		redist[0] -= 4U;
		redist[1] += 4U; /* total segue 116 */
		CHECK(lvts39_validate_shape(redist, words, true) ==
		      LVTS39_SHAPE_LENGTH, "redistribuido-mesmo-total");
	}

	/* All-zero = fallback default vendor, nao e prova. */
	memset(words, 0, sizeof(words));
	CHECK(lvts39_validate_shape(lens, words, true) ==
	      LVTS39_SHAPE_FALLBACK, "fallback-all-zero");

	/* Oraculo: fronteira do overflow 32 bits e dominio todo. */
	CHECK(lvts39_coef_term_oracle(0U) == 0U, "coef-0");
	CHECK(lvts39_coef_term_oracle(15339U) ==
	      (uint32_t)((280000ULL * 15339ULL) / 14437ULL),
	      "coef-antes-overflow");
	CHECK(lvts39_coef_term_oracle(15340U) ==
	      (uint32_t)((280000ULL * 15340ULL) / 14437ULL),
	      "coef-no-overflow");
	CHECK(lvts39_coef_term_oracle(65535U) ==
	      (uint32_t)((280000ULL * 65535ULL) / 14437ULL),
	      "coef-max-u16");

	if (failures) {
		printf("LVTS39 HOST FAIL %d\n", failures);
		return 1;
	}
	printf("LVTS39 HOST PASS\n");
	return 0;
}
