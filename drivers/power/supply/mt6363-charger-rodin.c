// SPDX-License-Identifier: GPL-2.0
/*
 * Esqueleto charger MT6363 (rodin/MT6899) — power_supply fail-closed.
 *
 * Distinto de regulator MT6363 (lane 2155/04) e SPMI/reg (2142/04):
 * aqui e so o driver charger/power-supply, sem refazer regulator.
 *
 * Travas desta lane:
 *  - DTS status = "disabled" (nodo nao probeia em producao);
 *  - probe sem provider (parent MFD/drvdata) retorna -ENODEV;
 *  - provider so conta com pai compatible "mediatek,mt6363"
 *    (const do binding mfd/mediatek,mt6363.yaml) E pai disponivel:
 *    o main-pmic@4 de mt6899-mt6363.dtsi segue status="disabled"
 *    (binding pina status const disabled), logo hoje o probe
 *    recusa mesmo se algum drvdata aparecer no pai; drvdata de
 *    outro PMIC (ex. MT6375) nao destrava nada;
 *  - forma DT exata do binding (allowlist, nao denylist): so
 *    compatible unico "mediatek,mt6363-charger" + status
 *    "disabled" (+ phandle automatico), sem filho; qualquer
 *    prop inventada/fora do pin (rodin,charge-enable, gpios,
 *    pinctrl-0, clocks, charge-current-max-*, flip p/ okay)
 *    recusa -ENODEV no probe, mesmo sem passar dtbs_check;
 *  - mesmo com provider, limites de carga nao validados em HW
 *    => -EOPNOTSUPP, sem registrar power_supply;
 *  - NENHUMA escrita em registrador, nenhum limite de carga
 *    (sem set_property, sem regmap/i2c/spmi write);
 *  - get_property nao inventa valor: -ENODATA.
 * HW=0, NAO-FLASHABLE. Sem credito de celula ate prova em HW.
 */
#include <linux/err.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/power_supply.h>
#include <linux/string.h>

#include "mt6363-charger-gate.h"

struct mt6363_charger {
	struct device *dev;
	/* psy so existira apos validacao de limites em HW. */
	struct power_supply *psy;
};

static enum power_supply_property mt6363_charger_props[] = {
	POWER_SUPPLY_PROP_ONLINE,
	POWER_SUPPLY_PROP_STATUS,
	POWER_SUPPLY_PROP_CHARGE_TYPE,
};

static int mt6363_charger_get_property(struct power_supply *psy,
				       enum power_supply_property psp,
				       union power_supply_propval *val)
{
	(void)psy;
	(void)psp;
	(void)val;
	/* Nao fabricar online/status sem leitura validada do HW. */
	return -ENODATA;
}

/* Sem set_property de proposito: nada de limite de carga por sysfs. */
static const struct power_supply_desc mt6363_charger_desc __maybe_unused = {
	.name = "mt6363-charger",
	.type = POWER_SUPPLY_TYPE_USB,
	.properties = mt6363_charger_props,
	.num_properties = ARRAY_SIZE(mt6363_charger_props),
	.get_property = mt6363_charger_get_property,
	/* .set_property ausente: fail-closed. */
};

/*
 * Forma DT exata do binding mediatek,mt6363-charger.yaml:
 * properties = {compatible, status}, required os dois,
 * compatible const unico, status const "disabled",
 * unevaluatedProperties: false, sem filhos. Allowlist em vez
 * da antiga denylist: prop inventada com nome fora da lista
 * (rodin,charge-enable, charge-current-max-microamp, gpios,
 * pinctrl-0, clocks, power-domains...) passava com
 * has_unaudited_props=0. phandle/linux,phandle sao automaticos
 * do dtc e nao atuam nada; todo o resto recusa. Status fora
 * de "disabled" (flip p/ okay, ausente) tambem recusa: e
 * forma fora do pin, nao um enable valido nesta lane.
 */
static bool mt6363_charger_dt_shape_ok(struct device_node *np)
{
	struct property *prop;
	struct device_node *child;
	const char *compat = NULL;
	const char *status = NULL;
	bool seen_compatible = false;
	bool seen_status = false;

	if (!np)
		return false;
	for_each_child_of_node(np, child) {
		of_node_put(child);
		return false;
	}
	for_each_property_of_node(np, prop) {
		if (!strcmp(prop->name, "compatible")) {
			if (seen_compatible)
				return false;
			seen_compatible = true;
		} else if (!strcmp(prop->name, "status")) {
			if (seen_status)
				return false;
			seen_status = true;
		} else if (!strcmp(prop->name, "phandle") ||
			   !strcmp(prop->name, "linux,phandle")) {
			continue;
		} else {
			return false;
		}
	}
	if (!seen_compatible || !seen_status)
		return false;
	if (of_property_count_strings(np, "compatible") != 1 ||
	    of_property_read_string_index(np, "compatible", 0, &compat) ||
	    strcmp(compat, "mediatek,mt6363-charger"))
		return false;
	if (of_property_read_string(np, "status", &status) ||
	    strcmp(status, "disabled"))
		return false;
	return true;
}

static int mt6363_charger_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct device *parent = dev->parent;
	struct mt6363_charger_gate_in in = {
		.node_available = of_device_is_available(dev->of_node),
		.has_provider = parent && dev_get_drvdata(parent),
		.provider_compatible_ok = parent && parent->of_node &&
			of_device_is_compatible(parent->of_node,
						"mediatek,mt6363"),
		.provider_available = parent && parent->of_node &&
			of_device_is_available(parent->of_node),
		/* Allowlist exata do binding: ver dt_shape_ok acima. */
		.has_unaudited_props =
			!mt6363_charger_dt_shape_ok(dev->of_node),
		/* So vira 1 com limites provados em HW + OK nomeado. */
		.limits_validated = 0,
	};
	int ret = mt6363_charger_gate(&in);

	if (ret) {
		dev_info(dev, "charger MT6363 fail-closed ret=%d prov=%d compat=%d pai=%d\n",
			 ret, in.has_provider, in.provider_compatible_ok,
			 in.provider_available);
		return ret; /* -ENODEV sem provider / -EOPNOTSUPP sem limites */
	}

	/*
	 * Inalcancavel nesta lane (limits_validated=0). Registro do
	 * power_supply e qualquer acesso a registrador ficam para
	 * lane futura com provider real, datasheet e prova em HW.
	 */
	return -EOPNOTSUPP;
}

static const struct of_device_id mt6363_charger_of_match[] = {
	{ .compatible = "mediatek,mt6363-charger" },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, mt6363_charger_of_match);

static struct platform_driver mt6363_charger_driver = {
	.probe = mt6363_charger_probe,
	.driver = {
		.name = "mt6363-charger-rodin",
		.of_match_table = mt6363_charger_of_match,
	},
};
module_platform_driver(mt6363_charger_driver);

MODULE_DESCRIPTION("MT6363 charger skeleton (rodin, fail-closed, disabled)");
MODULE_LICENSE("GPL");
