/* SPDX-License-Identifier: GPL-2.0-only */
/*
 * Lane 39 LVTS MT6899: forma vendor da calibracao, fail-closed.
 *
 * NAO-FLASHABLE, HW=0. Somente a FORMA documentada no repo
 * (fonte-interna-nao-publica docs/arch1-lvts-shape-and-math.md): 9
 * celulas lvts_e_data1..9, comprimentos exatos por celula,
 * 116 bytes / 29 words, provider mediatek,devinfo. Nenhum
 * valor de eFuse, registrador, formula de temperatura ou
 * cooling e descrito, lido ou inventado aqui. Validar a
 * forma NAO prova calibracao, nao abre gate e nao autoriza
 * flip: fallback all-zero (coeficientes default vendor) e
 * rejeitado como prova, e o driver esqueleto segue -ENODEV.
 */
#ifndef LVTS39_CALIB_SHAPE_H
#define LVTS39_CALIB_SHAPE_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define LVTS39_NUM_CELLS 9U
#define LVTS39_TOTAL_BYTES 116U
#define LVTS39_WORDS 29U

/* Comprimentos descritos nas duas DTBs arquivadas, em ordem. */
static const uint32_t lvts39_cell_lengths[LVTS39_NUM_CELLS] = {
	52U, 8U, 4U, 12U, 20U, 4U, 4U, 8U, 4U,
};

enum lvts39_shape_result {
	LVTS39_SHAPE_OK = 0,
	LVTS39_SHAPE_NULL = -1,
	LVTS39_SHAPE_LENGTH = -2,	/* curto/longo/redistribuido */
	LVTS39_SHAPE_FALLBACK = -3,	/* tudo zero: default vendor */
};

/*
 * Exige comprimento exato por celula (o parser vendor
 * concatena words: bloco curto desloca os coeficientes
 * seguintes e total igual nao salva) e rejeita o conjunto
 * all-zero que dispara o fallback de coeficientes default.
 * @words pode ser NULL apenas se @check_values for false.
 */
static inline enum lvts39_shape_result
lvts39_validate_shape(const uint32_t *lengths,
		      const uint32_t *words, bool check_values)
{
	uint32_t total = 0;
	bool any_nonzero = false;
	unsigned int i;

	if (!lengths || (check_values && !words))
		return LVTS39_SHAPE_NULL;
	for (i = 0; i < LVTS39_NUM_CELLS; i++) {
		if (lengths[i] != lvts39_cell_lengths[i])
			return LVTS39_SHAPE_LENGTH;
		total += lengths[i];
	}
	if (total != LVTS39_TOTAL_BYTES ||
	    total / 4U != LVTS39_WORDS)
		return LVTS39_SHAPE_LENGTH;
	if (check_values) {
		for (i = 0; i < LVTS39_WORDS; i++)
			any_nonzero = any_nonzero || words[i] != 0U;
		if (!any_nonzero)
			return LVTS39_SHAPE_FALLBACK;
	}
	return LVTS39_SHAPE_OK;
}

/*
 * Oraculo aritmetico do termo vendor documentado
 * (280000 * count_r / 14437, count_r de 16 bits): o produto
 * em 32 bits estoura a partir de count_r=15340, entao o
 * calculo e promovido a 64 bits. Isto NAO e conversao de
 * temperatura nem coeficiente aplicado: e so a expressao
 * exata, para um futuro port nao reintroduzir o overflow.
 */
static inline uint32_t lvts39_coef_term_oracle(uint16_t count_r)
{
	return (uint32_t)(((uint64_t)280000U * count_r) / 14437U);
}

#endif /* LVTS39_CALIB_SHAPE_H */
