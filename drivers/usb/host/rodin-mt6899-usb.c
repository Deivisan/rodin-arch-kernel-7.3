// SPDX-License-Identifier: GPL-2.0
/*
 * Esqueleto USB rodin/MT6899 - fail-closed (lane 09, 7.3).
 *
 * Sem clk, sem phy e sem acesso a hardware: probe sempre retorna
 * -ENODEV, nenhum host e registrado e nada e enumerado. O no DTS
 * nasce status = "disabled". HW=0, NAO-FLASHABLE, sem credito.
 *
 * Este esqueleto NAO e o driver do controller e nao reivindica
 * os compatibles do MTU3/mtk-xhci (segundo driver proibido):
 * quem sondaria os nos reais sao os drivers upstream, barrados
 * pelo DTS disabled + binding okay-exige-providers. Aqui a
 * ordem xsphy -> mtu3 -> xhci -> impl (usb_mtu3_gate.h) e
 * avaliada com as props reais do no e logada; os bits xsphy/
 * xhci moram em nos irmaos/filho e nunca sao assumidos, logo a
 * cadeia para em WAIT_XSPHY mesmo com props do MTU3 presentes.
 */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include <rodin/failclosed_probe.h>
#include <rodin/usb_mtu3_gate.h>
#include <rodin/usb_role_gate.h>

/* Anti-DWC3 em tempo de compilacao: rodin e MTU3/mtk-xhci/xsphy. */
#if defined(CONFIG_USB_DWC3) || defined(CONFIG_USB_DWC3_MODULE)
#error "rodin MT6899 USB is MTU3 + mtk-xhci + xsphy, not DWC3"
#endif

static int rodin_usb_probe(struct platform_device *pdev)
{
	struct device_node *np = pdev->dev.of_node;
	bool enabled = of_device_is_available(np);
	u32 present = 0;
	int stage_ret;
	int ret;

	/* Providers reais descritos no no (presenca, nao uso):
	 * nenhum clk/phy/regulator e obtido ou ligado aqui.
	 */
	if (of_property_present(np, "clocks") &&
	    of_property_present(np, "clock-names"))
		present |= RODIN_USB_DEP_MTU3_CLOCKS;
	if (of_property_present(np, "phys") &&
	    of_property_present(np, "phy-names"))
		present |= RODIN_USB_DEP_MTU3_PHYS;
	if (of_property_present(np, "power-domains"))
		present |= RODIN_USB_DEP_MTU3_POWER;
	if (of_property_present(np, "vbus-supply"))
		present |= RODIN_USB_DEP_MTU3_VBUS;
	if (of_property_present(np, "usb-role-switch"))
		present |= RODIN_USB_DEP_MTU3_ROLE;
	stage_ret = rodin_usb_mtu3_decide(enabled, false, present);

	/* Clk/phy nao implementados nesta lane: gates fechados. */
	ret = rodin_usb_probe_decide(enabled, false, false);

	/* Sem provider de clk/phy/VBUS/role/power: gate fechado
	 * antes de MMIO/IRQ/DMA/VBUS/role/gadget (lane 24).
	 */
	ret = rodin_usb_role_decide(enabled, false, false, false,
				    false, false);

	dev_info(&pdev->dev,
		 "usb fail-closed: enabled=%d stage=%d missing=0x%x "
		 "stage_ret=%d clk=0 phy=0 vbus=0 role=0 ret=%d\n",
		 enabled, rodin_usb_stage_of(enabled, false, present),
		 rodin_usb_missing_of(enabled, false, present),
		 stage_ret, ret);
	return ret;
}

static const struct of_device_id rodin_usb_of_match[] = {
	{ .compatible = "mediatek,mt6899-rodin-usb" },
	{ }
};
MODULE_DEVICE_TABLE(of, rodin_usb_of_match);

static struct platform_driver rodin_usb_driver = {
	.probe = rodin_usb_probe,
	.driver = {
		.name = "rodin-mt6899-usb",
		.of_match_table = rodin_usb_of_match,
	},
};
module_platform_driver(rodin_usb_driver);

MODULE_DESCRIPTION("Rodin MT6899 USB skeleton (fail-closed, disabled)");
MODULE_LICENSE("GPL");
