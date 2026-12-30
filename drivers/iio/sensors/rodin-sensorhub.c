// SPDX-License-Identifier: GPL-2.0
/*
 * Camada sensorhub rodin/MT6899 - fail-closed (lane 04-sensores
 * rodada2, kernel 7.3). HW=0, NAO-FLASHABLE.
 *
 * Liga no compatible ja existente mediatek,mt6899-sensorhub
 * (binding Documentation/devicetree/bindings/iio/
 * mediatek,mt6899-sensorhub.yaml, no reg-less disabled em
 * mt6899-scp-sensorhub.dtsi): nenhum compatible novo e inventado
 * e o esqueleto orfao rodin-mt6899-sensors.c nao e tocado.
 *
 * As pecas (LSM6DSVQ accel/gyro, QMC6308 mag, TSL2522 ALS) vivem
 * atras do SCP; nao ha no I2C no AP, transporte tinysys-IPI nem
 * contrato hf_manager portados. Logo o probe confere a forma DT
 * exata do binding (no "sensorhub", compatible unico, disabled,
 * so compatible+status, zero filho; desvio = -EINVAL), passa
 * pelo gate de canais/tipos e recusa com -ENODEV, ativacao
 * recusa -EPERM e leitura -EOPNOTSUPP (rodin-sensorhub-gate.h). Nada aqui acessa
 * registrador, barramento, firmware ou IPI. Simbolo
 * RODIN_MT6899_SENSORHUB nasce default n e pinado off: compilar
 * o objeto (compile-only no CI) nao habilita nada.
 */
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include <rodin/failclosed_probe.h>

#include "rodin-sensorhub-gate.h"

/*
 * Superficie de ativacao/leitura da camada: existe para o
 * chamador futuro (IIO/hf) ja nascer atras do gate, e recusa
 * hoje. Nao exportada: sem consumidor revisado, sem exportar simbolo.
 */
int rodin_sensorhub_activate(enum rodin_sensorhub_type type,
			     unsigned int rate_hz)
{
	return rodin_sensorhub_gate_activate(type, rate_hz);
}

int rodin_sensorhub_read(enum rodin_sensorhub_type type,
			 struct rodin_sensorhub_sample *out)
{
	return rodin_sensorhub_gate_read(type, out);
}

static const struct of_device_id rodin_sensorhub_of_match[] = {
	{ .compatible = "mediatek,mt6899-sensorhub" },
	{ }
};
MODULE_DEVICE_TABLE(of, rodin_sensorhub_of_match);

static int rodin_sensorhub_probe(struct platform_device *pdev)
{
	struct device_node *np = pdev->dev.of_node;
	bool enabled = of_device_is_available(np);
	/* Forma fora do pin do binding = estrangeiro, sem credito. */
	bool shape_ok = rodin_dt_shape_scan(np,
				    rodin_sensorhub_of_match[0].compatible,
				    "sensorhub");
	bool foreign = !shape_ok;
	/*
	 * Canais descritos pela topologia auditada (accel/gyro/mag/
	 * ALS). Provider SCP e transporte IPI nao existem nesta
	 * arvore: has_scp/has_ipi sao false declarados, nunca
	 * presumidos de phandle que o binding fechado nem permite.
	 */
	u32 mask = RODIN_SENSORHUB_CHAN_VALID;
	int ret = rodin_sensorhub_gate_probe(enabled, foreign, false,
					     false, mask);

	dev_info(&pdev->dev,
		 "sensorhub fail-closed: en=%d shape=%d scp=0 ipi=0 mask=0x%x ret=%d\n",
		 enabled, shape_ok, mask, ret);
	return ret;
}

static struct platform_driver rodin_sensorhub_driver = {
	.probe = rodin_sensorhub_probe,
	.driver = {
		.name = "rodin-mt6899-sensorhub",
		.of_match_table = rodin_sensorhub_of_match,
	},
};
module_platform_driver(rodin_sensorhub_driver);

MODULE_DESCRIPTION("Rodin MT6899 sensorhub layer (fail-closed, disabled)");
MODULE_LICENSE("GPL");
