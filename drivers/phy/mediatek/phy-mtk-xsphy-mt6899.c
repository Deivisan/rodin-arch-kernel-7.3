// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 xsphy/tphy USB PHY -- rodin (POCO X7 Pro), 7.3.
 * NAO-FLASHABLE, HW=0/190. Teto parcial: sem credito novo.
 *
 * Binding (Documentation/devicetree/bindings/phy/
 * mediatek,mt6899-xsphy.yaml): status="okay" exige clocks,
 * clock-names, power-domains e vusb33-supply; status="disabled"
 * proibe os quatro. E a etapa 1 da cadeia USB (xsphy -> mtu3
 * -> mtk-xhci -> impl, include/rodin/usb_mtu3_gate.h): sem ela
 * provada, controller nenhum sonda.
 * DTS (arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi): u3phy
 * mediatek,mt6899-xsphy disabled, sem provider, filhos u2port0/u3port0
 * disabled. Controller MTU3/xHCI e lane 24; Type-C e lane 26.
 *
 * Fail-closed: probe valida disponibilidade e providers ANTES de
 * qualquer ioremap/MMIO -- e, sem sequencia de tuning com fonte
 * no repo, recusa mesmo com providers. Nenhum valor de tuning,
 * nenhum writel/regmap: inventar registrador de outro SoC e FAIL.
 * phy_init/power_on/power_off retornam erro explicito, nunca
 * sucesso fake. TODO fail-closed: portar tuning somente com
 * fonte citada (path+linha) + provider clock/regulator/reset
 * provados + OK nomeado para hardware.
 */
#include <linux/err.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/phy/phy.h>
#include <linux/platform_device.h>

/*
 * Decide puro, sem efeito colateral: -ENODEV se disabled ou sem
 * tuning provado; -EPROBE_DEFER se okay mas sem provider do
 * binding (clock de referencia tem que se chamar "ref").
 * Nunca 0 nesta lane.
 */
static int mt6899_xsphy_probe_decide(bool available, bool has_clocks,
				     bool has_ref_clock,
				     bool has_power_domains,
				     bool has_vusb33)
{
	if (!available)
		return -ENODEV;
	if (!has_clocks || !has_ref_clock || !has_power_domains ||
	    !has_vusb33)
		return -EPROBE_DEFER;
	/* Providers presentes nao bastam: sem tuning com fonte. */
	return -ENODEV;
}

static int mt6899_xsphy_init(struct phy *phy)
{
	(void)phy;
	return -ENODEV;
}

static int mt6899_xsphy_power_on(struct phy *phy)
{
	(void)phy;
	return -ENODEV;
}

static int mt6899_xsphy_power_off(struct phy *phy)
{
	(void)phy;
	return -ENODEV;
}

static const struct phy_ops mt6899_xsphy_ops = {
	.init = mt6899_xsphy_init,
	.power_on = mt6899_xsphy_power_on,
	.power_off = mt6899_xsphy_power_off,
	.owner = THIS_MODULE,
};

static int mt6899_xsphy_probe(struct platform_device *pdev)
{
	struct device_node *np = pdev->dev.of_node;
	int ret;

	(void)mt6899_xsphy_ops;
	ret = mt6899_xsphy_probe_decide(of_device_is_available(np),
					of_property_present(np, "clocks"),
					of_property_match_string(np,
						"clock-names", "ref") >= 0,
					of_property_present(np,
							    "power-domains"),
				of_property_present(np, "vusb33-supply"));
	dev_info(&pdev->dev,
		 "xsphy fail-closed NAO-FLASHABLE HW=0: ret=%d\n", ret);
	return ret;
}

static const struct of_device_id mt6899_xsphy_of_match[] = {
	/* So o especifico: o fallback mediatek,xsphy e do driver
	 * upstream (PHY_MTK_XSPHY=y); dois drivers no mesmo
	 * fallback ligariam por ordem de registro, nao por prova.
	 */
	{ .compatible = "mediatek,mt6899-xsphy" },
	{ }
};
MODULE_DEVICE_TABLE(of, mt6899_xsphy_of_match);

static struct platform_driver mt6899_xsphy_driver = {
	.probe = mt6899_xsphy_probe,
	.driver = {
		.name = "phy-mtk-xsphy-mt6899",
		.of_match_table = mt6899_xsphy_of_match,
	},
};
module_platform_driver(mt6899_xsphy_driver);

MODULE_DESCRIPTION("MediaTek MT6899 xsphy USB PHY (rodin, fail-closed)");
MODULE_LICENSE("GPL");
