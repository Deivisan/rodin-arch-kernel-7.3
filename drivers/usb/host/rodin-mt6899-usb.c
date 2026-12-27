// SPDX-License-Identifier: GPL-2.0
/*
 * Esqueleto USB rodin/MT6899 - fail-closed (lane 09, 7.3).
 *
 * Sem clk, sem phy e sem acesso a hardware: probe sempre retorna
 * -ENODEV, nenhum host e registrado e nada e enumerado. O no DTS
 * nasce status = "disabled". HW=0, NAO-FLASHABLE, sem credito.
 */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include <rodin/failclosed_probe.h>
#include <rodin/usb_role_gate.h>

static int rodin_usb_probe(struct platform_device *pdev)
{
	bool enabled = of_device_is_available(pdev->dev.of_node);
	/* Clk/phy nao implementados nesta lane: gates fechados. */
	int ret = rodin_usb_probe_decide(enabled, false, false);

	/* Sem provider de clk/phy/VBUS/role/power: gate fechado
	 * antes de MMIO/IRQ/DMA/VBUS/role/gadget (lane 24).
	 */
	ret = rodin_usb_role_decide(enabled, false, false, false,
				    false, false);

	dev_info(&pdev->dev,
		 "usb fail-closed: enabled=%d clk=0 phy=0 vbus=0 role=0 ret=%d\n",
		 enabled, ret);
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
