// SPDX-License-Identifier: GPL-2.0-or-later
/*
 * MediaTek MT6363 main PMIC (SPMI USID 4) -- rodin/MT6899.
 *
 * NAO-FLASHABLE, HW=0, zero atuacao.  O no main-pmic@4 e o filho
 * regulators@30 nascem status="disabled" em mt6899-mt6363.dtsi e
 * CONFIG_SPMI/MFD_MT6363/REGULATOR_MT6363 ficam off; este driver
 * e a segunda trava caso alguem vire o DTS para "okay" ou ligue o
 * simbolo sem provider: valida o contrato contra o binding
 * mediatek,mt6363.yaml e recusa o probe com -ENODEV terminal
 * ANTES de qualquer transferencia SPMI.
 *
 * Deliberadamente ausente (nao e esquecimento): regmap, leitura
 * de chip-id, IRQ domain, criacao de filhos, registro de
 * regulador e qualquer escrita de rail.  Os 36 rails incluem
 * vemc/vio18 (UFS/MMC) e vbuck2/vsram_apu (APU): sem mapa de
 * registradores provado e sem SPMI/IRQ medidos em HW, bind seria
 * atuar as cegas no PMIC principal.  O gate de faixa por rail
 * vive em mt6363-rodin.h p/ o futuro driver regulator.
 */
#include <linux/err.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/property.h>
#include <linux/spmi.h>
#include <linux/string.h>

#include "mt6363-rodin.h"

/* str_has_suffix nao existe na pinada 7.3 (so str_has_prefix). */
static bool mt6363_is_supply_prop(const char *name)
{
	size_t len = strlen(name);

	return len >= 7 && !strcmp(name + len - 7, "-supply");
}

/* So leitura de DT: zero SPMI, zero registrador. */
static void mt6363_scan_subtree(struct device_node *node,
				struct mt6363_rodin_contract *contract)
{
	struct device_node *child;
	struct property *prop;

	for_each_property_of_node(node, prop) {
		if (!strcmp(prop->name, "regulator-always-on"))
			contract->has_always_on = true;
		else if (!strcmp(prop->name, "regulator-boot-on"))
			contract->has_boot_on = true;
		else if (mt6363_is_supply_prop(prop->name))
			contract->has_supply_wired = true;
	}
	for_each_child_of_node(node, child)
		mt6363_scan_subtree(child, contract);
}

static int mt6363_probe(struct spmi_device *sdev)
{
	struct device *dev = &sdev->dev;
	struct mt6363_rodin_contract contract = { };
	struct device_node *child;
	u32 cells[3];
	int ret;

	if (!dev->of_node)
		return dev_err_probe(dev, -ENODEV,
				     "MT6363 sem DT nao e o contrato rodin, recusando\n");

	contract.reg_cells =
		of_property_count_u32_elems(dev->of_node, "reg");
	contract.irq_cells =
		of_property_count_u32_elems(dev->of_node, "interrupts");
	if (!of_property_read_u32_array(dev->of_node, "reg", cells, 2)) {
		contract.usid = cells[0];
		contract.reg_second_cell = cells[1];
	}
	if (!of_property_read_u32_array(dev->of_node, "interrupts",
					cells, 3)) {
		contract.irq_usid = cells[0];
		contract.irq_peripheral = cells[1];
		contract.irq_flags = cells[2];
	}

	for_each_child_of_node(dev->of_node, child) {
		struct device_node *rail;

		contract.child_count++;
		if (!of_device_is_compatible(child,
					     "mediatek,mt6363-regulator"))
			continue;
		contract.has_regulators_child = true;
		contract.regulators_child_count++;
		contract.regulators_reg_cells =
			of_property_count_u32_elems(child, "reg");
		if (!of_property_read_u32(child, "reg", cells))
			contract.regulators_reg = cells[0];
		for_each_child_of_node(child, rail)
			contract.rail_count++;
	}
	mt6363_scan_subtree(dev->of_node, &contract);

	ret = mt6363_rodin_validate(&contract);
	if (ret)
		return dev_err_probe(dev, ret,
				     "MT6363 contrato usid=%u rails=%u always=%d boot=%d supply=%d\n",
				     contract.usid, contract.rail_count,
				     contract.has_always_on,
				     contract.has_boot_on,
				     contract.has_supply_wired);

	/* Contrato perfeito tambem recusa: sem provider provado. */
	return dev_err_probe(dev, mt6363_rodin_probe_gate(),
			     "MT6363 SPMI/regulator sem provider provado em HW (HW=0), recusando\n");
}

static const struct of_device_id mt6363_of_match[] = {
	{ .compatible = "mediatek,mt6363" },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6363_of_match);

static struct spmi_driver mt6363_driver = {
	.driver = {
		.name = "mt6363-rodin",
		.of_match_table = mt6363_of_match,
	},
	.probe = mt6363_probe,
};
module_spmi_driver(mt6363_driver);

MODULE_DESCRIPTION("MediaTek MT6363 main PMIC (rodin, fail-closed)");
MODULE_LICENSE("GPL");
