// SPDX-License-Identifier: GPL-2.0
/*
 * Rodin (POCO X7 Pro) / MT6899 Mali GPU driver skeleton.
 *
 * Status: disabled by default (CONFIG_RODIN_MT6899_GPU defaults to n)
 * and fail-closed at probe time.  This file intentionally performs:
 *   - no MMIO mapping or register access of any kind;
 *   - no clock or regulator enable;
 *   - no power-domain / provider registration;
 *   - no firmware loading;
 *   - no DRM device allocation or registration.
 *
 * The real Mali-G720 (CSF) driver is Panthor, matched on the
 * mediatek,mt6899-mali / arm,mali-valhall-csf node, which stays
 * disabled and carries none of its providers yet.  This skeleton
 * deliberately does not bind that compatible: it exists so the
 * provider guard below is exercised and checked offline, and it is
 * the skeleton -- not Panthor -- that refuses when a provider is
 * missing.  Probe only checks whether the four provider phandles
 * required by the binding (power-domains, clocks,
 * operating-points-v2, iommus) resolve, names every missing one
 * with dev_err and defers (-EPROBE_DEFER) before any registration
 * could happen.  Hardware state is therefore untouched; this
 * skeleton is not flashable evidence for the GPU.
 */
#include <linux/errno.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include "rodin_mt6899_gpu.h"

/*
 * Dependency handles are plain presence flags in the skeleton.  A
 * future real driver replaces them with actual provider/clk/OPP/
 * IOMMU lookups; until then nothing is acquired, so nothing can
 * leak and no hardware can be powered by accident.  Resolving a
 * phandle here only proves the provider node exists in the tree;
 * it does not power, clock or map anything.
 */
struct rodin_mt6899_gpu {
	struct rodin_mt6899_gpu_deps deps;
};

static bool rodin_mt6899_gpu_provider_resolves(struct device_node *np,
					       const char *prop)
{
	struct device_node *provider;

	provider = of_parse_phandle(np, prop, 0);
	if (!provider)
		return false;
	of_node_put(provider);
	return true;
}

static int rodin_mt6899_gpu_probe(struct platform_device *pdev)
{
	struct device_node *np = pdev->dev.of_node;
	struct rodin_mt6899_gpu gpu = { { 0, 0, 0, 0 } };

	/* A disabled node registers nothing, not even a deferral. */
	if (!np || !of_device_is_available(np))
		return -ENODEV;

	gpu.deps.power_domain_present =
		rodin_mt6899_gpu_provider_resolves(np, "power-domains");
	gpu.deps.clk_present =
		rodin_mt6899_gpu_provider_resolves(np, "clocks");
	gpu.deps.opp_table_present =
		rodin_mt6899_gpu_provider_resolves(np,
						  "operating-points-v2");
	gpu.deps.iommu_present =
		rodin_mt6899_gpu_provider_resolves(np, "iommus");

	if (!gpu.deps.power_domain_present)
		dev_err(&pdev->dev,
			"missing provider: power-domains, deferring\n");
	if (!gpu.deps.clk_present)
		dev_err(&pdev->dev,
			"missing provider: clocks, deferring\n");
	if (!gpu.deps.opp_table_present)
		dev_err(&pdev->dev,
			"missing provider: operating-points-v2, deferring\n");
	if (!gpu.deps.iommu_present)
		dev_err(&pdev->dev,
			"missing provider: iommus, deferring\n");

	/*
	 * Guard first, registration never (yet): the gate runs before
	 * any DRM allocation/registration, MMIO mapping or clock
	 * enable could be added below it, and it never succeeds in
	 * this skeleton.  Do not fake presence above: claiming a
	 * provider we did not resolve would break the fail-closed
	 * invariant.
	 */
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
