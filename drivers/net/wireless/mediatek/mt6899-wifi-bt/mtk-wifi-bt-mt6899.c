// SPDX-License-Identifier: GPL-2.0
/*
 * MT6899 Wi-Fi/BT child-node skeleton -- Linux 7.3 rodin.
 *
 * Fail-closed by construction: probe() validates the DT description
 * against the vendor tables below, then refuses to bind with
 * -EOPNOTSUPP.  It never maps registers, enables clocks/regulators,
 * requests IRQs/GPIOs or loads firmware: the connsys power/clock
 * path (scpsys CONN, conn_infra, ANTSEL, mt6685-consys) is not
 * ported, so a bound wifi/bt device would be half-powered.
 * Flip only with that path ported+measured and explicit OK from
 * Deivison for any hardware step.  NAO-FLASHABLE, HW 0%.
 */

#include <linux/err.h>
#include <linux/irq.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_irq.h>
#include <linux/platform_device.h>
#include <linux/string.h>
#include <linux/types.h>

#include "mtk-wifi-bt-mt6899.h"

static const struct mtk_wifi_bt_reg mt6899_wifi_regs[] = {
	{ "wifi", 0x18000000, 0x700000 },
};

static const struct mtk_wifi_bt_reg mt6899_bt_regs[] = {
	{ "bgfsys", 0x18800000, 0x1000 },
	{ "conn_infra_rgu", 0x18000000, 0x1000 },
	{ "conn_infra_cfg", 0x18001000, 0x1000 },
	{ "sys_ram", 0x18051000, 0x1000 },
	{ "conn_host_csr_top", 0x18060000, 0x1000 },
	{ "bgfsys_hw_info", 0x18812000, 0x1000 },
	{ "coninfra_cfg_ao", 0x10001000, 0x1000 },
};

const struct mtk_wifi_bt_data mtk_wifi_mt6899_data = {
	.kind = "wifi",
	.regs = mt6899_wifi_regs,
	.num_regs = ARRAY_SIZE(mt6899_wifi_regs),
	.irqs = { 437, 430 },
	.emi_size = 0x1400000,
	.emi_alignment = 0x1000000,
	.emi_max_addr = 0xc0000000,
};
EXPORT_SYMBOL_GPL(mtk_wifi_mt6899_data);

const struct mtk_wifi_bt_data mtk_bt_mt6899_data = {
	.kind = "bt",
	.regs = mt6899_bt_regs,
	.num_regs = ARRAY_SIZE(mt6899_bt_regs),
	.irqs = { 431, 441 },
	.emi_size = 0,
	.emi_alignment = 0,
	.emi_max_addr = 0,
};
EXPORT_SYMBOL_GPL(mtk_bt_mt6899_data);

bool mtk_wifi_bt_mt6899_data_valid(const struct mtk_wifi_bt_data *data)
{
	unsigned int i, j;

	if (!data || !data->kind || !data->regs || !data->num_regs)
		return false;
	/* Both children carry exactly two distinct, non-zero SPIs. */
	if (!data->irqs[0] || !data->irqs[1] ||
	    data->irqs[0] == data->irqs[1])
		return false;
	for (i = 0; i < data->num_regs; i++) {
		const struct mtk_wifi_bt_reg *r = &data->regs[i];

		if (!r->name || !r->base || !r->size)
			return false;
		if (r->base + r->size < r->base)	/* overflow */
			return false;
		/* No duplicate window inside one child.  Overlap with
		 * the sibling/consys base is vendor-inherent (bt maps
		 * conn_infra inside the wifi aperture) and allowed.
		 */
		for (j = i + 1; j < data->num_regs; j++)
			if (data->regs[j].base == r->base &&
			    data->regs[j].size == r->size)
				return false;
	}
	/* Wi-Fi EMI: alignment power of two, window fits max addr. */
	if (data->emi_size) {
		if (!data->emi_alignment ||
		    (data->emi_alignment & (data->emi_alignment - 1)))
			return false;
		/* vendor: emi 0x1400000, align 0x1000000 -- size is NOT
		 * a multiple of alignment; do not invent that invariant.
		 */
		if (data->emi_max_addr < data->emi_size)
			return false;
	} else if (data->emi_alignment || data->emi_max_addr) {
		return false;	/* bt must not claim an EMI window */
	}
	return true;
}
EXPORT_SYMBOL_GPL(mtk_wifi_bt_mt6899_data_valid);

static int mtk_wifi_bt_mt6899_probe(struct platform_device *pdev)
{
	const struct mtk_wifi_bt_data *data;
	struct device_node *np;
	struct device_node *consys;
	const char *fw = NULL;
	unsigned int i;
	u32 val;

	data = of_device_get_match_data(&pdev->dev);
	if (!data || !mtk_wifi_bt_mt6899_data_valid(data))
		return -EINVAL;
	np = pdev->dev.of_node;
	if (!np)
		return -ENODEV;
	/*
	 * Fail-closed firmware/WMT guard: name exactly what is
	 * missing instead of assuming connsys power sequencing
	 * or a firmware blob this tree does not carry.  Runs
	 * before any registration or firmware load (none exist).
	 */
	if (!of_device_is_available(np)) {
		dev_err(&pdev->dev, "%s: node disabled, refusing\n",
			data->kind);
		return -ENODEV;
	}
	consys = of_find_compatible_node(NULL, NULL,
					 "mediatek,mt6899-consys");
	if (!consys || !of_device_is_available(consys)) {
		dev_err(&pdev->dev,
			"%s: WMT/conninfra provider "
			"mediatek,mt6899-consys absent/disabled\n",
			data->kind);
		of_node_put(consys);
		return -EPROBE_DEFER;
	}
	of_node_put(consys);
	if (of_property_read_string(np, "firmware-name", &fw) ||
	    !fw || !*fw) {
		dev_err(&pdev->dev,
			"%s: firmware-name absent, no firmware "
			"blob declared, deferring\n", data->kind);
		return -EPROBE_DEFER;
	}

	for (i = 0; i < data->num_regs; i++) {
		struct resource *res = platform_get_resource(pdev,
						IORESOURCE_MEM, i);

		if (!res || !res->name ||
		    strcmp(res->name, data->regs[i].name) ||
		    res->start != data->regs[i].base ||
		    resource_size(res) != data->regs[i].size)
			return -EINVAL;
	}
	if (platform_get_resource(pdev, IORESOURCE_MEM, data->num_regs))
		return -EINVAL;	/* extra window: description drifted */

	/*
	 * The DTB at boot can drift from the source dtsi (overlay or
	 * bootloader patch), so the SPI numbers in the table must be
	 * checked against the live description, not only offline.
	 * GIC hwirq is SPI + 32.  Mapping is disposed right away: this
	 * skeleton never requests the IRQ.  A not-yet-ready interrupt
	 * controller defers instead of failing or, worse, passing.
	 */
	if (of_irq_count(np) != ARRAY_SIZE(data->irqs))
		return -EINVAL;
	for (i = 0; i < ARRAY_SIZE(data->irqs); i++) {
		struct irq_data *irq_data;
		int virq = of_irq_get(np, i);

		if (virq == -EPROBE_DEFER)
			return -EPROBE_DEFER;
		if (virq < 0)
			return -EINVAL;
		irq_data = irq_get_irq_data(virq);
		if (!irq_data ||
		    irqd_to_hwirq(irq_data) != data->irqs[i] + 32) {
			irq_dispose_mapping(virq);
			return -EINVAL;
		}
		irq_dispose_mapping(virq);
	}

	/*
	 * EMI: wifi must describe exactly the table window and keep
	 * emi-addr at the vendor placeholder 0 (nonzero means someone
	 * wired a carveout this skeleton cannot validate, same guard
	 * as the consys parent); bt must claim no EMI property at all.
	 */
	if (data->emi_size) {
		if (of_property_read_u32(np, "emi-addr", &val) || val)
			return -EINVAL;
		if (of_property_read_u32(np, "emi-size", &val) ||
		    val != data->emi_size)
			return -EINVAL;
		if (of_property_read_u32(np, "emi-alignment", &val) ||
		    val != data->emi_alignment)
			return -EINVAL;
		if (of_property_read_u32(np, "emi-max-addr", &val) ||
		    val != data->emi_max_addr)
			return -EINVAL;
	} else if (of_property_present(np, "emi-addr") ||
		   of_property_present(np, "emi-size") ||
		   of_property_present(np, "emi-alignment") ||
		   of_property_present(np, "emi-max-addr")) {
		return -EINVAL;
	}

	dev_err(&pdev->dev,
		"%s: DT validated (%u reg windows, SPI %u/%u), connsys power/clock/firmware not ported, refusing to bind\n",
		data->kind, data->num_regs, data->irqs[0], data->irqs[1]);
	return -EOPNOTSUPP;
}

static const struct of_device_id mtk_wifi_bt_mt6899_of_match[] = {
	{ .compatible = "mediatek,wifi", .data = &mtk_wifi_mt6899_data },
	{ .compatible = "mediatek,bt", .data = &mtk_bt_mt6899_data },
	{ }
};
MODULE_DEVICE_TABLE(of, mtk_wifi_bt_mt6899_of_match);

static struct platform_driver mtk_wifi_bt_mt6899_driver = {
	.probe = mtk_wifi_bt_mt6899_probe,
	.driver = {
		.name = "mtk-wifi-bt-mt6899",
		.of_match_table = mtk_wifi_bt_mt6899_of_match,
	},
};
module_platform_driver(mtk_wifi_bt_mt6899_driver);

MODULE_DESCRIPTION("MediaTek MT6899 Wi-Fi/BT child skeleton (fail-closed)");
MODULE_LICENSE("GPL");
