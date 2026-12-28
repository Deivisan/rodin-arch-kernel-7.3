/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Gate puro bateria/fuel-gauge + ET7480 (rodin) -- fail-closed.
 *
 * Diagnostico HW real (.166, leitura): charger quebrado
 * ("can't find et7480 charger") e fuel gauge sem battery
 * power_supply.  Ou seja: provider ET7480 ausente e psy ausente
 * sao o estado medido, nao hipotese.  ET7480 consta no repo so
 * como USB switch (docs/real/73-defconfig-dropped-audit.md,
 * USB_SWITCH_ET7480); nenhum compatible ET7480 e conhecido --
 * nenhum e inventado aqui.
 *
 * Regras por construcao:
 *  - probe: sem ET7480 ou sem battery psy => -ENODEV; sem
 *    limites de carga validados em HW => -EOPNOTSUPP.
 *  - escrita de corrente/tensao/charge-enable: -EPERM sempre,
 *    sem flag de enable que um flip possa ligar.
 *  - SOC: so diagnostico, com sanidade (faixa percentual,
 *    frescor); nunca vira entrada de algoritmo de carga.
 * Header sem dependencias de kernel p/ teste em userspace.
 */
#ifndef RODIN_BATTERY_GATE_H
#define RODIN_BATTERY_GATE_H

#ifndef ENODEV
#define RODIN_BAT_ENODEV 19
#else
#define RODIN_BAT_ENODEV ENODEV
#endif
#ifndef EPERM
#define RODIN_BAT_EPERM 1
#else
#define RODIN_BAT_EPERM EPERM
#endif
#ifndef EOPNOTSUPP
#define RODIN_BAT_EOPNOTSUPP 95
#else
#define RODIN_BAT_EOPNOTSUPP EOPNOTSUPP
#endif
#ifndef ERANGE
#define RODIN_BAT_ERANGE 34
#else
#define RODIN_BAT_ERANGE ERANGE
#endif
#ifndef ENODATA
#define RODIN_BAT_ENODATA 61
#else
#define RODIN_BAT_ENODATA ENODATA
#endif
#ifndef EINVAL
#define RODIN_BAT_EINVAL 22
#else
#define RODIN_BAT_EINVAL EINVAL
#endif

/* Sanidade diagnostica generica, NAO limite de design/carga. */
#define RODIN_BAT_SOC_MIN_PCT 0
#define RODIN_BAT_SOC_MAX_PCT 100
#define RODIN_BAT_SOC_MAX_AGE_MS 60000

struct rodin_battery_gate_in {
	int node_available;	/* status != "disabled" */
	int et7480_present;	/* HW .166: 0 ("can't find et7480") */
	int fuel_gauge_psy_present; /* HW .166: 0 (sem battery psy) */
	int limits_validated;	/* limites medidos em HW: 0 */
};

/* 0 somente se tudo provado; hoje sempre recusa. */
static inline int rodin_battery_gate(const struct rodin_battery_gate_in *in)
{
	if (!in || !in->node_available)
		return -RODIN_BAT_ENODEV;
	if (!in->et7480_present)
		return -RODIN_BAT_ENODEV;
	if (!in->fuel_gauge_psy_present)
		return -RODIN_BAT_ENODEV;
	if (!in->limits_validated)
		return -RODIN_BAT_EOPNOTSUPP;
	return 0;
}

/*
 * Escrita de carga proibida por construcao: sem parametro de
 * enable, sem caminho que retorne 0.  Quem um dia validar
 * limites em HW escreve outra funcao, com revisao -- nao vira
 * uma flag nesta.
 */
static inline int rodin_battery_write_charge_current_ua(int current_ua)
{
	(void)current_ua;
	return -RODIN_BAT_EPERM;
}

static inline int rodin_battery_write_charge_voltage_uv(int voltage_uv)
{
	(void)voltage_uv;
	return -RODIN_BAT_EPERM;
}

static inline int rodin_battery_write_charge_enable(int enable)
{
	(void)enable;
	return -RODIN_BAT_EPERM;
}

/*
 * SOC so diagnostico: valida faixa percentual e frescor da
 * amostra.  Retorna 0 e copia p/ *soc_pct_out apenas se sano;
 * -ERANGE fora da faixa, -ENODATA amostra velha/ausente,
 * -EINVAL ponteiro nulo.  Nao autoriza carga nem psy.
 */
static inline int rodin_battery_soc_diag(int soc_pct, int age_ms,
					 int *soc_pct_out)
{
	if (!soc_pct_out)
		return -RODIN_BAT_EINVAL;
	if (age_ms < 0 || age_ms > RODIN_BAT_SOC_MAX_AGE_MS)
		return -RODIN_BAT_ENODATA;
	if (soc_pct < RODIN_BAT_SOC_MIN_PCT ||
	    soc_pct > RODIN_BAT_SOC_MAX_PCT)
		return -RODIN_BAT_ERANGE;
	*soc_pct_out = soc_pct;
	return 0;
}

#endif /* RODIN_BATTERY_GATE_H */
