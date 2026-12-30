/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Gate puro do charger MT6363 (rodin) — fail-closed.
 * Sem provider (MFD/SPMI/regmap validado) => -ENODEV.
 * Provider so conta se o pai for o MT6363 de verdade:
 * compatible "mediatek,mt6363" (binding mfd/mediatek,mt6363.yaml,
 * const) E no pai disponivel (status != "disabled"; hoje o
 * main-pmic@4 de mt6899-mt6363.dtsi e o binding pinam disabled,
 * entao provider_available=0 e o probe recusa sempre).
 * drvdata de qualquer outro pai (ex. MT6375) nao e provider.
 * Com provider mas sem limites de carga validados em HW => -EOPNOTSUPP.
 * Nunca autoriza escrita em registrador nem registro de power_supply
 * enquanto limites nao forem validados (HW=0, NAO-FLASHABLE).
 * Header sem dependencias de kernel p/ teste focado em userspace.
 */
#ifndef MT6363_CHARGER_GATE_H
#define MT6363_CHARGER_GATE_H

#ifndef ENODEV
#define MT6363_ENODEV 19
#else
#define MT6363_ENODEV ENODEV
#endif
#ifndef EOPNOTSUPP
#define MT6363_EOPNOTSUPP 95
#else
#define MT6363_EOPNOTSUPP EOPNOTSUPP
#endif

struct mt6363_charger_gate_in {
	int node_available;	/* status != "disabled" */
	int has_provider;	/* parent MFD com drvdata/regmap */
	int provider_compatible_ok; /* pai compatible mediatek,mt6363 */
	int provider_available;	/* pai status != "disabled" */
	int has_unaudited_props; /* forma DT fora da allowlist do binding */
	int limits_validated;	/* limites de carga provados em HW */
};

/* Retorna 0 somente se tudo validado; caso contrario errno negativo. */
static inline int mt6363_charger_gate(const struct mt6363_charger_gate_in *in)
{
	if (!in || !in->node_available)
		return -MT6363_ENODEV;
	if (in->has_unaudited_props)
		return -MT6363_ENODEV;
	if (!in->has_provider)
		return -MT6363_ENODEV;
	if (!in->provider_compatible_ok)
		return -MT6363_ENODEV;
	if (!in->provider_available)
		return -MT6363_ENODEV;
	if (!in->limits_validated)
		return -MT6363_EOPNOTSUPP;
	return 0;
}

#endif /* MT6363_CHARGER_GATE_H */
