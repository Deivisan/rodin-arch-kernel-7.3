// SPDX-License-Identifier: GPL-2.0-only
/*
 * Lane 39 LVTS MT6899: objeto de bancada da forma de
 * calibracao. NAO-FLASHABLE, HW=0, sem acesso a hardware,
 * eFuse, registrador ou cooling. Compilar este objeto nao
 * prova calibracao nem autoriza flip (gate segue fechado).
 */
#include "lvts39_calib_shape.h"

/* Simbolos nao-static para o objeto ser inspecionavel (nm). */
enum lvts39_shape_result
lvts39_shape_check(const uint32_t *lengths,
		   const uint32_t *words, bool check_values)
{
	return lvts39_validate_shape(lengths, words, check_values);
}

uint32_t lvts39_coef_term(uint16_t count_r)
{
	return lvts39_coef_term_oracle(count_r);
}

const uint32_t lvts39_expected_lengths[LVTS39_NUM_CELLS] = {
	52U, 8U, 4U, 12U, 20U, 4U, 4U, 8U, 4U,
};
