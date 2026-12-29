// SPDX-License-Identifier: GPL-2.0
/*
 * MT6899 (rodin) IOMMU/SMI skeleton -- Linux 7.3, NAO-FLASHABLE.
 *
 * Fail-closed by construction: probe() passes an all-zero
 * claim record to the pure gate in the header, which refuses
 * every bind with -ENODEV and never succeeds.  It maps no
 * MMIO, requests no clock, reset, power
 * domain, regulator or IRQ, enables no SMI larb, registers no
 * iommu_device/domain and arms no DMA consumer, so there is no
 * translation, bypass or fault path here at all.
 *
 * Why refuse: the 42 nodes in mt6899-iommu-smi.dtsi (3 SMI
 * common, 35 larb, disp/mdp/apu0/apu1 IOMMU) are all
 * status = "disabled" with clocks, power-domains, smi-supply
 * and larb ports omitted because no provider is proven in 7.3
 * and upstream MTK_IOMMU/MTK_SMI carry no MT6899 driver data.
 * Claiming these compatibles with another SoC's data, or
 * registering an IOMMU in front of display/APU DMA, would be
 * inventing hardware behaviour.  CONFIG_MTK_IOMMU,
 * CONFIG_MTK_SMI and CONFIG_IOMMU_SUPPORT stay off and this
 * skeleton's own symbol stays off too: it is compile-only in
 * the mini-build (explicit .o target, never linked, no .ko).
 *
 * Removing the -ENODEV refusal needs, together: proven
 * clock/power/smi-supply providers, larb port census, MT6899
 * register/IRQ data measured against vendor, a real iommu ops
 * port, and Deivison's explicit OK for any hardware step.
 */

#include <linux/build_bug.h>
#include <linux/err.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include "mtk-iommu-smi-mt6899.h"

static int mtk_iommu_smi_mt6899_probe(struct platform_device *pdev)
{
	/*
	 * Refusal before touching any resource: with no proven
	 * provider or register data there is no safe first
	 * access, not even a version read, so every claim stays
	 * 0 and the pure gate refuses.  Claiming a provider
	 * here without evidence would break the fail-closed
	 * invariant, and the gate never succeeds even with
	 * every claim set, because no iommu ops port exists.
	 */
	struct mtk_iommu_smi_mt6899_deps deps = { 0 };

	dev_err(&pdev->dev,
		"MT6899 IOMMU/SMI skeleton: no proven provider, refusing bind\n");
	return mtk_iommu_smi_mt6899_probe_gate(&deps);
}

static const struct of_device_id mtk_iommu_smi_mt6899_of_match[] = {
	{ .compatible = "mediatek,mt6899-smi-common" },
	{ .compatible = "mediatek,mt6991-smi-common" },
	{ .compatible = "mediatek,mt6899-smi-larb" },
	{ .compatible = "mediatek,mt6899-disp-iommu" },
	{ .compatible = "mediatek,mt6899-mdp-iommu" },
	{ .compatible = "mediatek,mt6899-apu-iommu0" },
	{ .compatible = "mediatek,mt6899-apu-iommu1" },
	{ }
};
MODULE_DEVICE_TABLE(of, mtk_iommu_smi_mt6899_of_match);

/*
 * Compile-time census gate: the header counts were documentation
 * only, so the table could drift from them silently (checker
 * pinned the strings, nothing pinned the object).  Tie the
 * object to the header: adding/removing a compatible without
 * updating MT6899_IOMMU_SMI_COMPAT_COUNT now fails the
 * compile-only build, and the node census must stay larger
 * than the compatible census it is claimed through.
 */
static_assert(sizeof(mtk_iommu_smi_mt6899_of_match) /
	      sizeof(mtk_iommu_smi_mt6899_of_match[0]) - 1 ==
	      MT6899_IOMMU_SMI_COMPAT_COUNT,
	      "MT6899 IOMMU/SMI compatible census drift");
static_assert(MT6899_IOMMU_SMI_NODE_COUNT >
	      MT6899_IOMMU_SMI_COMPAT_COUNT,
	      "MT6899 IOMMU/SMI node census drift");

static struct platform_driver mtk_iommu_smi_mt6899_driver = {
	.probe = mtk_iommu_smi_mt6899_probe,
	.driver = {
		.name = "mtk-iommu-smi-mt6899",
		.of_match_table = mtk_iommu_smi_mt6899_of_match,
	},
};
module_platform_driver(mtk_iommu_smi_mt6899_driver);

MODULE_DESCRIPTION("MT6899 IOMMU/SMI fail-closed skeleton (probe refuses)");
MODULE_LICENSE("GPL");
