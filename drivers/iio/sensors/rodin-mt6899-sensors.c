// SPDX-License-Identifier: GPL-2.0
/*
 * Esqueleto IIO sensores rodin/MT6899 - fail-closed (lane 09, 7.3).
 *
 * Sem provider de sensor hub, sem clk e sem acesso a hardware:
 * nada e registrado. Nao ha no DTS nem binding p/ este
 * compatible orfao (sensores atras do SCP,
 * mt6899-scp-sensorhub.dtsi disabled): se um no aparecer, so a
 * forma exata (compatible unico, disabled, so
 * compatible+status, zero filho) recusa -ENODEV; qualquer
 * prop/filho inventado e estrangeiro e recusa -EINVAL, sem
 * credito de provider/clk. HW=0, NAO-FLASHABLE.
 */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include <rodin/failclosed_probe.h>

static const struct of_device_id rodin_sensors_of_match[] = {
	{ .compatible = "mediatek,mt6899-rodin-sensors" },
	{ }
};
MODULE_DEVICE_TABLE(of, rodin_sensors_of_match);

static int rodin_sensors_probe(struct platform_device *pdev)
{
	struct device_node *np = pdev->dev.of_node;
	bool enabled = of_device_is_available(np);
	/* Sem no/binding canonico: nome nao e pinado, forma e. */
	bool shape_ok = rodin_dt_shape_scan(np,
				    rodin_sensors_of_match[0].compatible,
				    NULL);
	bool foreign = !shape_ok;
	/* Provider/clk nao implementados nesta lane: gates fechados. */
	int ret = rodin_sensors_probe_decide(enabled, foreign, false, false);

	dev_info(&pdev->dev,
		 "sensores fail-closed: en=%d shape=%d provider=0 clk=0 ret=%d\n",
		 enabled, shape_ok, ret);
	return ret;
}

static struct platform_driver rodin_sensors_driver = {
	.probe = rodin_sensors_probe,
	.driver = {
		.name = "rodin-mt6899-sensors",
		.of_match_table = rodin_sensors_of_match,
	},
};
module_platform_driver(rodin_sensors_driver);

MODULE_DESCRIPTION("Rodin MT6899 sensors skeleton (fail-closed, disabled)");
MODULE_LICENSE("GPL");
