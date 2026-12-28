/* SPDX-License-Identifier: GPL-2.0 */
/* Teste host do gate bateria/ET7480: cc -I drivers/power/supply */
#include <assert.h>
#include <errno.h>
#include <stdio.h>

#include "rodin-battery-gate.h"

int main(void)
{
	struct rodin_battery_gate_in in = { 1, 0, 0, 0 };
	int soc = -1;

	/* Estado HW medido (.166): sem ET7480, sem psy. */
	assert(rodin_battery_gate(&in) == -ENODEV);
	assert(rodin_battery_gate(NULL) == -ENODEV);
	in.node_available = 0; in.et7480_present = 1;
	in.fuel_gauge_psy_present = 1; in.limits_validated = 1;
	assert(rodin_battery_gate(&in) == -ENODEV);
	in.node_available = 1; in.limits_validated = 0;
	assert(rodin_battery_gate(&in) == -EOPNOTSUPP);
	in.limits_validated = 1;
	assert(rodin_battery_gate(&in) == 0);

	/* Escrita de carga: -EPERM sempre, qualquer valor. */
	assert(rodin_battery_write_charge_current_ua(0) == -EPERM);
	assert(rodin_battery_write_charge_current_ua(3000000) == -EPERM);
	assert(rodin_battery_write_charge_voltage_uv(4400000) == -EPERM);
	assert(rodin_battery_write_charge_enable(1) == -EPERM);
	assert(rodin_battery_write_charge_enable(0) == -EPERM);

	/* SOC diagnostico: faixa + frescor. */
	assert(rodin_battery_soc_diag(55, 1000, &soc) == 0 && soc == 55);
	assert(rodin_battery_soc_diag(0, 0, &soc) == 0 && soc == 0);
	assert(rodin_battery_soc_diag(100, 60000, &soc) == 0 && soc == 100);
	assert(rodin_battery_soc_diag(101, 0, &soc) == -ERANGE);
	assert(rodin_battery_soc_diag(-1, 0, &soc) == -ERANGE);
	assert(rodin_battery_soc_diag(55, 60001, &soc) == -ENODATA);
	assert(rodin_battery_soc_diag(55, -1, &soc) == -ENODATA);
	assert(rodin_battery_soc_diag(55, 0, NULL) == -EINVAL);

	puts("PASS host rodin-battery-gate");
	return 0;
}
