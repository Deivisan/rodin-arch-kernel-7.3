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
 * Probe first validates the exact vendor DT shape (single
 * compatible string -- a fallback could bind a real SMI/IOMMU
 * driver with another SoC's data and bypass this refusal --
 * one aligned 4K reg window, per-class property whitelist, id
 * and cell counts, no child node) and refuses drift with
 * -EINVAL; a shape-exact node still refuses with -ENODEV via
 * the gate.  Validation reads DT properties only.  It also
 * refuses -EINVAL when any other node already arms this
 * provider as a consumer reference (iommus, mediatek,larb(s)
 * or mediatek,smi-supply): no stream/port ID is proven, so a
 * consumer pointing here would claim translation this
 * skeleton cannot provide, and an unparseable reference list
 * cannot prove that no consumer does.
 *
 * Removing the -ENODEV refusal needs, together: proven
 * clock/power/smi-supply providers, larb port census, MT6899
 * register/IRQ data measured against vendor, a real iommu ops
 * port, and Deivison's explicit OK for any hardware step.
 */

#include <asm/byteorder.h>
#include <linux/array_size.h>
#include <linux/build_bug.h>
#include <linux/err.h>
#include <linux/ioport.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/sizes.h>
#include <linux/string.h>

#include "mtk-iommu-smi-mt6899.h"

/*
 * Exact vendor shape per compatible class, mirroring the 42
 * disabled nodes in mt6899-iommu-smi.dtsi.  Anything outside
 * it -- a fallback compatible, a second reg window, clocks /
 * power-domains / smi-supply / consumer ports appearing before
 * their providers are proven, a drifted id or cell count, a
 * nested child -- is not the description this skeleton claims
 * to refuse, so probe refuses it earlier with -EINVAL instead
 * of letting it pass as validated.  Property reads only: no
 * resource is requested and no window is mapped.
 */
/*
 * Node class from the of_match entry that bound this device
 * (match data, so compatible literals live only in the table
 * below and cannot drift from it).  Zero is no match: refuse.
 */
enum mtk_iommu_smi_mt6899_class {
	MT6899_SMI_COMMON = 1,
	MT6899_SMI_LARB,
	MT6899_IOMMU,
};

static bool
mtk_iommu_smi_mt6899_prop_allowed(const char *name,
				  const char *const *allowed,
				  unsigned int nallowed)
{
	unsigned int i;

	for (i = 0; i < nallowed; i++)
		if (!strcmp(name, allowed[i]))
			return true;
	return false;
}

/*
 * One consumer reference list (iommus / mediatek,larb(s) /
 * mediatek,smi-supply) on one node, checked against this
 * provider.  Each entry is a phandle plus the provider's
 * declared argument cells (#iommu-cells /
 * #mediatek,larb-cells, exactly <1> on every MT6899 node
 * here; smi-supply takes none).  Returns false when the list
 * references this provider -- a DMA consumer armed against
 * unproven translation -- or when it cannot be parsed
 * exactly (empty, truncated, dangling phandle, provider
 * without a single-cell declaration, argument cells running
 * past the list): an unparseable list cannot prove that no
 * consumer references this provider, so it refuses too
 * instead of being skipped.  Property reads only.
 */
static bool
mtk_iommu_smi_mt6899_ref_list_ok(struct device_node *np,
				 struct device_node *consumer,
				 const char *name,
				 const char *cells_name)
{
	struct property *prop;
	const __be32 *cells;
	unsigned int ncells, i = 0;

	prop = of_find_property(consumer, name, NULL);
	if (!prop)
		return true;
	if (!prop->value || prop->length <= 0 ||
	    prop->length % (int)sizeof(__be32))
		return false;
	cells = prop->value;
	ncells = prop->length / sizeof(__be32);

	while (i < ncells) {
		struct device_node *provider;
		u32 arg_cells = 0;

		provider = of_find_node_by_phandle(be32_to_cpup(&cells[i]));
		if (!provider)
			return false;
		if (cells_name &&
		    (of_property_count_u32_elems(provider,
						 cells_name) != 1 ||
		     of_property_read_u32(provider, cells_name,
					  &arg_cells))) {
			of_node_put(provider);
			return false;
		}
		/* This provider, or a specifier wider than the list. */
		if (provider == np || arg_cells > ncells - i - 1) {
			of_node_put(provider);
			return false;
		}
		of_node_put(provider);
		i += 1 + arg_cells;
	}
	return true;
}

static bool mtk_iommu_smi_mt6899_no_consumer(struct device_node *np)
{
	struct device_node *node;
	bool ok = true;

	for_each_of_allnodes(node) {
		if (node == np)
			continue;
		if (!mtk_iommu_smi_mt6899_ref_list_ok(np, node, "iommus",
						      "#iommu-cells") ||
		    !mtk_iommu_smi_mt6899_ref_list_ok(np, node,
						      "mediatek,larb",
						      "#mediatek,larb-cells") ||
		    !mtk_iommu_smi_mt6899_ref_list_ok(np, node,
						      "mediatek,larbs",
						      "#mediatek,larb-cells") ||
		    !mtk_iommu_smi_mt6899_ref_list_ok(np, node,
						      "mediatek,smi-supply",
						      NULL)) {
			ok = false;
			break;
		}
	}
	of_node_put(node);
	return ok;
}

static bool mtk_iommu_smi_mt6899_dt_shape_ok(struct platform_device *pdev)
{
	static const char *const common_props[] = {
		"compatible", "reg", "mediatek,common-id", "status",
		"phandle", "linux,phandle", "name",
	};
	static const char *const larb_props[] = {
		"compatible", "reg", "#mediatek,larb-cells",
		"mediatek,larb-id", "status",
		"phandle", "linux,phandle", "name",
	};
	static const char *const iommu_props[] = {
		"compatible", "reg", "interrupts", "#iommu-cells",
		"status", "phandle", "linux,phandle", "name",
	};
	struct device_node *np = pdev->dev.of_node;
	const char *const *allowed;
	unsigned int nallowed;
	struct device_node *child;
	struct property *prop;
	struct resource *res;
	unsigned long class;
	u32 val;

	class = (unsigned long)device_get_match_data(&pdev->dev);

	if (!np || of_property_count_strings(np, "compatible") != 1)
		return false;

	child = of_get_next_child(np, NULL);
	if (child) {
		of_node_put(child);
		return false;
	}

	/* One aligned 4K window, exactly as every vendor node. */
	res = platform_get_resource(pdev, IORESOURCE_MEM, 0);
	if (!res || platform_get_resource(pdev, IORESOURCE_MEM, 1) ||
	    !res->start || (res->start & (SZ_4K - 1)) ||
	    resource_size(res) != SZ_4K)
		return false;

	if (class == MT6899_SMI_COMMON) {
		allowed = common_props;
		nallowed = ARRAY_SIZE(common_props);
		/* Vendor census: disp/mdp/sysram common-id 0..2. */
		if (of_property_count_u32_elems(np,
						"mediatek,common-id") != 1 ||
		    of_property_read_u32(np, "mediatek,common-id", &val) ||
		    val > 2)
			return false;
	} else if (class == MT6899_SMI_LARB) {
		allowed = larb_props;
		nallowed = ARRAY_SIZE(larb_props);
		/*
		 * Vendor larb-id space is sparse, bounded by 38, and
		 * ids 6, 10, 24 and 31 are not described (binding
		 * enum): a node claiming one is census drift, not a
		 * described larb, so refuse it like any other drift
		 * instead of validating it by the bound alone.
		 */
		if (of_property_count_u32_elems(np,
						"mediatek,larb-id") != 1 ||
		    of_property_read_u32(np, "mediatek,larb-id", &val) ||
		    val > 38 || val == 6 || val == 10 || val == 24 ||
		    val == 31 ||
		    of_property_count_u32_elems(np,
						"#mediatek,larb-cells") != 1 ||
		    of_property_read_u32(np, "#mediatek,larb-cells",
					 &val) ||
		    val != 1)
			return false;
	} else if (class == MT6899_IOMMU) {
		u32 irq[3];

		allowed = iommu_props;
		nallowed = ARRAY_SIZE(iommu_props);
		/* Vendor form: <0 spi 4>, one iommu cell. */
		if (of_property_count_u32_elems(np, "interrupts") != 3 ||
		    of_property_read_u32_array(np, "interrupts", irq,
					       ARRAY_SIZE(irq)) ||
		    irq[0] || !irq[1] || irq[2] != 4 ||
		    of_property_count_u32_elems(np, "#iommu-cells") != 1 ||
		    of_property_read_u32(np, "#iommu-cells", &val) ||
		    val != 1)
			return false;
	} else {
		return false;
	}

	for_each_property_of_node(np, prop) {
		if (!mtk_iommu_smi_mt6899_prop_allowed(prop->name, allowed,
						       nallowed))
			return false;
	}
	return mtk_iommu_smi_mt6899_no_consumer(np);
}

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

	if (!mtk_iommu_smi_mt6899_dt_shape_ok(pdev)) {
		dev_err(&pdev->dev,
			"MT6899 IOMMU/SMI DT shape drifted from vendor census, refusing\n");
		return -EINVAL;
	}

	dev_err(&pdev->dev,
		"MT6899 IOMMU/SMI skeleton: no proven provider, refusing bind\n");
	return mtk_iommu_smi_mt6899_probe_gate(&deps);
}

static const struct of_device_id mtk_iommu_smi_mt6899_of_match[] = {
	{ .compatible = "mediatek,mt6899-smi-common",
	  .data = (void *)MT6899_SMI_COMMON },
	{ .compatible = "mediatek,mt6991-smi-common",
	  .data = (void *)MT6899_SMI_COMMON },
	{ .compatible = "mediatek,mt6899-smi-larb",
	  .data = (void *)MT6899_SMI_LARB },
	{ .compatible = "mediatek,mt6899-disp-iommu",
	  .data = (void *)MT6899_IOMMU },
	{ .compatible = "mediatek,mt6899-mdp-iommu",
	  .data = (void *)MT6899_IOMMU },
	{ .compatible = "mediatek,mt6899-apu-iommu0",
	  .data = (void *)MT6899_IOMMU },
	{ .compatible = "mediatek,mt6899-apu-iommu1",
	  .data = (void *)MT6899_IOMMU },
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
