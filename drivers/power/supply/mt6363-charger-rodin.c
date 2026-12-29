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
		/*
		 * Binding nao define reg/interrupts/supplies/limites:
		 * qualquer um presente e nao auditado. Cobrir tambem os
		 * aliases padrao (interrupts-extended, vbat/vsys-supply)
		 * e TODA a lista canonica de limites/policy de
		 * FORBIDDEN_CHARGE_PROPS (check-rodin-charger-doc.py:
		 * monitored-battery, precharge/charge-term/trickle,
		 * design-*, restart/system-minimum), senao um no com
		 * esses nomes passava com has_unaudited_props=0 mesmo
		 * sem passar pelo dtbs_check do binding.
		 */
		.has_unaudited_props = dev->of_node &&
			(of_property_present(dev->of_node, "reg") ||
			 of_property_present(dev->of_node, "interrupts") ||
			 of_property_present(dev->of_node,
					     "interrupts-extended") ||
			 of_property_present(dev->of_node, "vin-supply") ||
			 of_property_present(dev->of_node, "vbus-supply") ||
			 of_property_present(dev->of_node, "vbat-supply") ||
			 of_property_present(dev->of_node, "vsys-supply") ||
			 of_property_present(dev->of_node,
					     "constant-charge-current-max-microamp") ||
			 of_property_present(dev->of_node,
					     "constant-charge-voltage-max-microvolt") ||
			 of_property_present(dev->of_node,
					     "input-current-limit-microamp") ||
			 of_property_present(dev->of_node,
					     "monitored-battery") ||
			 of_property_present(dev->of_node,
					     "precharge-current-microamp") ||
			 of_property_present(dev->of_node,
					     "charge-term-current-microamp") ||
			 of_property_present(dev->of_node,
					     "voltage-min-design-microvolt") ||
			 of_property_present(dev->of_node,
					     "voltage-max-design-microvolt") ||
			 of_property_present(dev->of_node,
					     "charge-full-design-microamp-hours") ||
			 of_property_present(dev->of_node,
					     "energy-full-design-microwatt-hours") ||
			 of_property_present(dev->of_node,
					     "trickle-charge-current-microamp") ||
			 of_property_present(dev->of_node,
					     "charge-restart-voltage-microvolt") ||
			 of_property_present(dev->of_node,
					     "system-minimum-voltage-microvolt")),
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
