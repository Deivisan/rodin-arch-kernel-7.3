/* SPDX-License-Identifier: GPL-2.0-or-later */
/*
 * Host test da logica pura MT6375 rodin (sem HW, sem I2C).
 * Compilar: cc -std=c11 -Wall -Wextra -Werror -I drivers/mfd \
 *   tests/host_test_mt6375_rodin.c -o /tmp/host_test_mt6375_rodin
 * Negativos: cada desvio do contrato reprova; gate sempre -ENODEV.
 */
#include <stdio.h>
#include <string.h>

#include "mt6375-rodin.h"

static int failures;

#define CHECK(cond) do { \
	if (!(cond)) { \
		printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond); \
		failures++; \
	} \
} while (0)

static struct mt6375_rodin_contract ok_contract(void)
{
	struct mt6375_rodin_contract c;

	memset(&c, 0, sizeof(c));
	c.addr = MT6375_RODIN_I2C_ADDR;
	c.has_charger_child = true;
	c.has_gauge_child = true;
	return c;
}

int main(void)
{
	struct mt6375_rodin_contract c;

	/* Contrato exato do DTS/binding valida -- mas nao liga. */
	c = ok_contract();
	CHECK(mt6375_rodin_validate(&c) == 0);
	CHECK(mt6375_rodin_probe_gate() == -19);

	/* NULL e endereco errado (outro chip no barramento). */
	CHECK(mt6375_rodin_validate(NULL) == -22);
	c = ok_contract(); c.addr = 0x35;
	CHECK(mt6375_rodin_validate(&c) == -22);
	c = ok_contract(); c.addr = 0;
	CHECK(mt6375_rodin_validate(&c) == -22);

	/* Filho faltando: contrato incompleto, nao e este MFD. */
	c = ok_contract(); c.has_charger_child = false;
	CHECK(mt6375_rodin_validate(&c) == -19);
	c = ok_contract(); c.has_gauge_child = false;
	CHECK(mt6375_rodin_validate(&c) == -19);
	c = ok_contract();
	c.has_charger_child = false; c.has_gauge_child = false;
	CHECK(mt6375_rodin_validate(&c) == -19);

	/* Flip parcial do DTS: cada propriedade proibida reprova. */
	c = ok_contract(); c.has_interrupts = true;
	CHECK(mt6375_rodin_validate(&c) == -22);
	c = ok_contract(); c.has_supply = true;
	CHECK(mt6375_rodin_validate(&c) == -22);
	c = ok_contract(); c.has_monitored_battery = true;
	CHECK(mt6375_rodin_validate(&c) == -22);
	c = ok_contract(); c.has_pinctrl = true;
	CHECK(mt6375_rodin_validate(&c) == -22);
	c = ok_contract(); c.has_extra_property = true;
	CHECK(mt6375_rodin_validate(&c) == -22);

	/* Filho fora do contrato (okay/supply/duplicado/terceiro):
	 * antes so presenca era conferida e validava 0. */
	c = ok_contract(); c.has_child_violation = true;
	CHECK(mt6375_rodin_validate(&c) == -22);

	/* Gate nao tem caminho de sucesso. */
	CHECK(mt6375_rodin_probe_gate() != 0);
	CHECK(mt6375_rodin_probe_gate() != -517); /* nunca EPROBE_DEFER */

	if (failures) {
		printf("MT6375_HOST_FAIL %d\n", failures);
		return 1;
	}
	printf("MT6375_HOST_OK\n");
	return 0;
}
