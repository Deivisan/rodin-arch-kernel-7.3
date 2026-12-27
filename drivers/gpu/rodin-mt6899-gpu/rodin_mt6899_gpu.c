// SPDX-License-Identifier: GPL-2.0
/*
 * Rodin (POCO X7 Pro) / MT6899 Mali GPU driver skeleton.
 *
 * Status: disabled by default (CONFIG_RODIN_MT6899_GPU defaults to n)
 * and fail-closed at probe time.  This file intentionally performs:
 *   - no MMIO mapping or register access of any kind;
 *   - no clock or regulator enable;
 *   - no power-domain / provider registration;
 *   - no firmware loading.
 *
 * Probe only reports whether the expected provider/clock/regulator
 * handles exist and then refuses to bind (-ENODEV when a dependency
 * is missing, -EOPNOTSUPP when all are present but the real Mali
 * bring-up is still unimplemented).  Hardware state is therefore
 * untouched; this skeleton is not flashable evidence for the GPU.
 */
#include <linux/errno.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include "rodin_mt6899_gpu.h"

/*
 * Dependency handles are plain presence flags in the skeleton.  A
 * future real driver replaces them with actual provider/clk/regulator
 * lookups; until then nothing is acquired, so nothing can leak and
 * no hardware can be powered by accident.
 */
struct rodin_mt6899_gpu {
	struct rodin_mt6899_gpu_deps deps;
};

static int rodin_mt6899_gpu_probe(struct platform_device *pdev)
{
	struct rodin_mt6899_gpu gpu = { { 0, 0, 0 } };

	/*
	 * No provider/clk/regulator lookup is wired yet, so every
	 * flag stays 0 and the gate returns -ENODEV.  Do not fake
	 * presence here: claiming a dependency we did not acquire
	 * would break the fail-closed invariant.
	 */
	(void)pdev;
	return rodin_mt6899_gpu_probe_gate(&gpu.deps);
}

static const struct of_device_id rodin_mt6899_gpu_of_match[] = {
	{ .compatible = "mediatek,mt6899-mali-gpu-skeleton" },
	{ }
};
MODULE_DEVICE_TABLE(of, rodin_mt6899_gpu_of_match);

static struct platform_driver rodin_mt6899_gpu_driver = {
	.probe = rodin_mt6899_gpu_probe,
	.driver = {
		.name = "rodin-mt6899-gpu",
		.of_match_table = rodin_mt6899_gpu_of_match,
	},
};
module_platform_driver(rodin_mt6899_gpu_driver);

MODULE_DESCRIPTION("Rodin MT6899 Mali GPU skeleton (fail-closed, no MMIO)");
MODULE_LICENSE("GPL");
