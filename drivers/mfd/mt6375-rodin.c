// SPDX-License-Identifier: GPL-2.0-or-later
/*
 * MediaTek MT6375 charger PMIC (I2C 0x34, i2c5) -- rodin/MT6899.
 *
 * NAO-FLASHABLE, HW=0, zero atuacao.  O no mt6375 e os filhos
 * charger/gauge nascem status="disabled" em
 * mt6899-charger-battery.dtsi; este driver e a segunda trava caso
 * alguem vire o DTS para "okay" sem provider: valida o contrato
 * contra o binding mediatek,mt6375.yaml e recusa o probe com
 * -ENODEV terminal ANTES de qualquer transferencia I2C.
 *
 * Deliberadamente ausente (nao e esquecimento): mapa de
 * registradores, leitura de chip-id, criacao de filhos, registro
 * de fonte de energia/regulador/IRQ/atributo e qualquer escrita
 * de corrente/CV/OTG/PD.  O vendor escreve via
 * charger/TCPC ao acordar; sem mapa de registradores provado e sem
 * i2c5/IRQ/supplies medidos em HW, bind seria atuacao as cegas.
 * Filho charger/gauge instanciado solto (platform) recusa igual:
 * defesa em profundidade, nenhum caminho liga o charger.
 */
#include <linux/err.h>
#include <linux/i2c.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/property.h>

#include "mt6375-rodin.h"

/* Propriedades que o binding atual nao permite (fail-closed). */
static const char * const mt6375_forbidden_props[] = {
	"interrupts",
	"interrupt-parent",
	"monitored-battery",
	"pinctrl-0",
	"pinctrl-names",
	"vin-supply",
	"vbus-supply",
	"vbat-supply",
	"vsys-supply",
};

/* Binding: unevaluatedProperties false -- so isto pode existir. */
static bool mt6375_extra_property(struct device *dev)
{
	static const char * const allowed[] = {
		"compatible", "reg", "status", "name",
		"phandle", "linux,phandle",
	};
	struct property *prop;
	size_t i;

	for_each_property_of_node(dev->of_node, prop) {
		for (i = 0; i < ARRAY_SIZE(allowed); i++)
			if (!strcmp(prop->name, allowed[i]))
				break;
		if (i == ARRAY_SIZE(allowed))
			return true;
	}
	return false;
}

/*
 * Contrato dos filhos, nao so presenca: exatamente um charger e
 * um gauge, compatible unico e exato (sem fallback p/ outro
 * driver), status = "disabled" explicito e nenhuma propriedade
 * alem de compatible/status (binding dos filhos,
 * unevaluatedProperties: false).  Terceiro filho, duplicado,
 * filho "okay" ou com supply/IRQ/monitored-battery e violacao:
 * antes nada disso gerava flag e o validate retornava 0.
 * So leitura de DT: nenhum filho e instanciado nem tocado.
 */
static void mt6375_children_contract(struct device *dev,
				     struct mt6375_rodin_contract *contract)
{
	static const char * const allowed[] = {
		"compatible", "status", "name",
		"phandle", "linux,phandle",
	};
	struct device_node *child;
	unsigned int n_chg = 0, n_gauge = 0;

	for_each_child_of_node(dev->of_node, child) {
		const char *compat = NULL, *status = NULL;
		struct property *prop;
		size_t i;

		if (of_property_count_strings(child, "compatible") != 1 ||
		    of_property_read_string_index(child, "compatible", 0,
						  &compat) ||
		    !compat)
			contract->has_child_violation = true;
		else if (!strcmp(compat, "mediatek,mt6375-chg"))
			n_chg++;
		else if (!strcmp(compat, "mediatek,mt6375-gauge"))
			n_gauge++;
		else
			contract->has_child_violation = true;

		if (of_property_read_string(child, "status", &status) ||
		    !status || strcmp(status, "disabled"))
			contract->has_child_violation = true;

		for_each_property_of_node(child, prop) {
			for (i = 0; i < ARRAY_SIZE(allowed); i++)
				if (!strcmp(prop->name, allowed[i]))
					break;
			if (i == ARRAY_SIZE(allowed))
				contract->has_child_violation = true;
		}
	}
	if (n_chg > 1 || n_gauge > 1)
		contract->has_child_violation = true;
	contract->has_charger_child = n_chg == 1;
	contract->has_gauge_child = n_gauge == 1;
}

static int mt6375_probe(struct i2c_client *client)
{
	struct device *dev = &client->dev;
	struct mt6375_rodin_contract contract = { };
	size_t i;
	int ret;

	if (!dev->of_node)
		return dev_err_probe(dev, -ENODEV,
			"MT6375 sem DT nao e o contrato rodin, recusando\n");

	/* So leitura de DT/endereco: zero I2C, zero registrador. */
	contract.addr = client->addr;
	contract.has_extra_property = mt6375_extra_property(dev);
	mt6375_children_contract(dev, &contract);
	for (i = 0; i < ARRAY_SIZE(mt6375_forbidden_props); i++) {
		const char *prop = mt6375_forbidden_props[i];

		if (!device_property_present(dev, prop))
			continue;
		if (!strcmp(prop, "interrupts") ||
		    !strcmp(prop, "interrupt-parent"))
			contract.has_interrupts = true;
		else if (!strcmp(prop, "monitored-battery"))
			contract.has_monitored_battery = true;
		else if (!strncmp(prop, "pinctrl", 7))
			contract.has_pinctrl = true;
		else
			contract.has_supply = true;
	}

	ret = mt6375_rodin_validate(&contract);
	if (ret)
		return dev_err_probe(dev, ret,
			"MT6375 binding addr=0x%02x chg=%d gauge=%d irq=%d sup=%d batt=%d pin=%d child=%d\n",
			contract.addr, contract.has_charger_child,
			contract.has_gauge_child, contract.has_interrupts,
			contract.has_supply, contract.has_monitored_battery,
			contract.has_pinctrl,
			contract.has_child_violation);

	return dev_err_probe(dev, mt6375_rodin_probe_gate(),
		"MT6375 fail-closed: sem i2c5/IRQ/supplies/mapa provados em HW (NAO-FLASHABLE)\n");
}

static const struct of_device_id mt6375_of_match[] = {
	{ .compatible = "mediatek,mt6375" },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6375_of_match);

static struct i2c_driver mt6375_driver = {
	.driver = {
		.name = "mt6375-rodin",
		.of_match_table = mt6375_of_match,
	},
	.probe = mt6375_probe,
};

/* Filhos soltos: mesmo gate, sem parent nao ha charger/gauge. */
static int mt6375_child_probe(struct platform_device *pdev)
{
	return dev_err_probe(&pdev->dev, mt6375_rodin_probe_gate(),
		"filho MT6375 sem parent/provider provado, recusando (NAO-FLASHABLE)\n");
}

static const struct of_device_id mt6375_child_of_match[] = {
	{ .compatible = "mediatek,mt6375-chg" },
	{ .compatible = "mediatek,mt6375-gauge" },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6375_child_of_match);

static struct platform_driver mt6375_child_driver = {
	.driver = {
		.name = "mt6375-rodin-child",
		.of_match_table = mt6375_child_of_match,
	},
	.probe = mt6375_child_probe,
};

static int __init mt6375_rodin_init(void)
{
	int ret;

	ret = i2c_add_driver(&mt6375_driver);
	if (ret)
		return ret;
	ret = platform_driver_register(&mt6375_child_driver);
	if (ret)
		i2c_del_driver(&mt6375_driver);
	return ret;
}
module_init(mt6375_rodin_init);

static void __exit mt6375_rodin_exit(void)
{
	platform_driver_unregister(&mt6375_child_driver);
	i2c_del_driver(&mt6375_driver);
}
module_exit(mt6375_rodin_exit);

MODULE_DESCRIPTION("MediaTek MT6375 charger PMIC rodin fail-closed (probe recusado, zero atuacao)");
MODULE_LICENSE("GPL");
