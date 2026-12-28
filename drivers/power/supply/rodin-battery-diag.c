// SPDX-License-Identifier: GPL-2.0
/*
 * Bateria/fuel-gauge + ET7480 (rodin/MT6899) -- esqueleto
 * fail-closed, NAO-FLASHABLE, HW=0 nesta arvore.
 *
 * Diagnostico HW real (.166): "can't find et7480 charger" e
 * fuel gauge sem battery power_supply.  Este driver nao
 * conserta isso as cegas: o probe chama o gate com o estado
 * medido (ET7480 ausente, psy ausente, limites nao validados)
 * e recusa com -ENODEV antes de qualquer transferencia de
 * barramento, registro de power_supply ou escrita.
 *
 * Compatible: reusa apenas o ja existente no DTS/binding
 * "mediatek,mt6375-gauge" (filho disabled do MT6375 em
 * mt6899-charger-battery.dtsi).  Nenhum compatible ET7480 e
 * conhecido (no repo, ET7480 e USB switch) e nenhum e
 * inventado; o fuel gauge ti,bq28z610 segue com o upstream
 * bq27xxx, nao com este esqueleto.
 *
 * Ausente de proposito: mapa de registradores, I2C/regmap,
 * set_property, escrita de corrente/tensao/charge-enable
 * (gate devolve -EPERM por construcao), monitored-battery,
 * limites de design e qualquer algoritmo de carga.  SOC so
 * via rodin_battery_soc_diag(), diagnostico com sanidade.
 */
#include <linux/err.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include "rodin-battery-gate.h"

static int rodin_battery_probe(struct platform_device *pdev)
{
	/*
	 * Estado medido em HW (.166), nao suposicao otimista:
	 * ET7480 nao encontrado e sem battery psy.  Virar
	 * qualquer campo exige prova em HW + OK nomeado.
	 */
	const struct rodin_battery_gate_in in = {
		.node_available = of_device_is_available(pdev->dev.of_node),
		.et7480_present = 0,
		.fuel_gauge_psy_present = 0,
		.limits_validated = 0,
	};
	int ret = rodin_battery_gate(&in);

	if (ret) {
		dev_err(&pdev->dev,
			"fail-closed: et7480/fuel-gauge nao provados (%d)\n",
			ret);
		return ret;
	}

	/* Inalcancavel hoje: gate so passa com HW provado. */
	return -EOPNOTSUPP;
}

static const struct of_device_id rodin_battery_of_match[] = {
	{ .compatible = "mediatek,mt6375-gauge" },
	{ }
};
MODULE_DEVICE_TABLE(of, rodin_battery_of_match);

static struct platform_driver rodin_battery_driver = {
	.probe = rodin_battery_probe,
	.driver = {
		.name = "rodin-battery-diag",
		.of_match_table = rodin_battery_of_match,
	},
};
module_platform_driver(rodin_battery_driver);

MODULE_DESCRIPTION("rodin battery/fuel-gauge diag (fail-closed)");
MODULE_LICENSE("GPL");
