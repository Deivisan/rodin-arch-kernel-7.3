// SPDX-License-Identifier: GPL-2.0
/*
 * Host test: MT6899 LVTS efuse presence gate, fail-closed.
 * HW=0, NAO-FLASHABLE.  Names are the vendor cell names from
 * the DTS comment; no cell is acquired or read anywhere.
 * Matrix: absent=-ENODATA, partial/malformed=-EINVAL,
 * exact=-ENODEV (still inert).  No case returns 0.
 */
#include <stdio.h>
#include <string.h>

#include "mt6899-lvts.h"

static int checks;
static int failures;

#define CHECK(cond, name) do { \
	checks++; \
	if (!(cond)) { \
		printf("FAIL %s\n", name); \
		failures++; \
	} \
} while (0)

int main(void)
{
	const char *exact[MT6899_LVTS_NUM_EFUSE_CELLS];
	const char *mut[MT6899_LVTS_NUM_EFUSE_CELLS];
	unsigned int i;

	for (i = 0; i < MT6899_LVTS_NUM_EFUSE_CELLS; i++)
		exact[i] = mt6899_lvts_efuse_cell_names[i];

	/* Absent calibration (current DTS): -ENODATA, not exact. */
	CHECK(mt6899_lvts_efuse_presence_gate(false, -EINVAL, exact) ==
	      -ENODATA, "ausente-enodata");
	/* Cells without names / names without cells: partial. */
	CHECK(mt6899_lvts_efuse_presence_gate(true, -EINVAL, exact) ==
	      -EINVAL, "celulas-sem-nomes");
	CHECK(mt6899_lvts_efuse_presence_gate(false, 9, exact) ==
	      -EINVAL, "nomes-sem-celulas");
	/* Empty name list (count 0) was indistinguishable from
	 * exact before this gate; unreadable/other errors too. */
	CHECK(mt6899_lvts_efuse_presence_gate(true, 0, exact) ==
	      -EINVAL, "lista-vazia-count0");
	CHECK(mt6899_lvts_efuse_presence_gate(false, 0, exact) ==
	      -EINVAL, "lista-vazia-sem-celulas");
	CHECK(mt6899_lvts_efuse_presence_gate(true, -ENODATA, exact) ==
	      -EINVAL, "count-erro-leitura");
	/* Wrong counts: partial and over-long. */
	for (i = 1; i < MT6899_LVTS_NUM_EFUSE_CELLS; i++)
		CHECK(mt6899_lvts_efuse_presence_gate(true, (int)i,
						      exact) == -EINVAL,
		      "contagem-parcial");
	CHECK(mt6899_lvts_efuse_presence_gate(true, 10, exact) ==
	      -EINVAL, "contagem-excedente");
	/* Exact names + cells: still -ENODEV, never 0. */
	CHECK(mt6899_lvts_efuse_presence_gate(true, 9, exact) ==
	      -ENODEV, "exato-ainda-enodev");
	/* Reordered, duplicated, NULL and foreign names. */
	memcpy(mut, exact, sizeof(mut));
	mut[0] = exact[1];
	mut[1] = exact[0];
	CHECK(mt6899_lvts_efuse_presence_gate(true, 9, mut) ==
	      -EINVAL, "reordenado");
	memcpy(mut, exact, sizeof(mut));
	mut[8] = exact[0];
	CHECK(mt6899_lvts_efuse_presence_gate(true, 9, mut) ==
	      -EINVAL, "duplicado");
	memcpy(mut, exact, sizeof(mut));
	mut[4] = NULL;
	CHECK(mt6899_lvts_efuse_presence_gate(true, 9, mut) ==
	      -EINVAL, "null-no-meio");
	memcpy(mut, exact, sizeof(mut));
	mut[8] = "lvts_e_data10";
	CHECK(mt6899_lvts_efuse_presence_gate(true, 9, mut) ==
	      -EINVAL, "nome-estranho");
	CHECK(mt6899_lvts_efuse_presence_gate(true, 9, NULL) ==
	      -EINVAL, "nomes-null");

	if (failures) {
		printf("LVTS-EFUSE-GATE HOST FAIL %d/%d\n",
		       failures, checks);
		return 1;
	}
	printf("LVTS-EFUSE-GATE HOST PASS %d checks\n", checks);
	return 0;
}
