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
 * Identity (issue #17) is unconfirmed: reports diverge between G615
 * and G720 and no GPU ID register has been read on hardware in the
 * 7.3 tree (HW=0, NAO-FLASHABLE), so this file claims neither model.
 * Only the family/path is settled: Mali Valhall CSF is driven by
 * Panthor, never by the JM-generation driver.  The real Panthor
 * device node stays disabled and carries none of its providers yet.
 * This skeleton deliberately does not bind that node: it exists so
 * the identity/provider guards below are exercised and checked
 * offline, and it is the skeleton -- not Panthor -- that refuses
 * while identity is unconfirmed or a provider is missing.
 *
 * Probe only validates the described node (exact compatible/status,
 * l2-hash-values, system-coherency, interrupt-names when present,
 * reg cells and the exact interrupt spec against the binding,
 * without mapping anything) and checks
 * whether the provider phandles required by the binding
 * (power-domains, clocks, operating-points-v2, iommus, mali-supply)
 * resolve, naming every problem with dev_err before the gate
 * refuses.  Unwind is trivial and total: the only reference ever
 * taken is the provider node reference inside the resolve helper,
 * released on every path before it returns; nothing is acquired,
 * enabled or held across the gate, so nothing can leak and no
 * hardware can be powered by accident.  This skeleton is not
 * flashable evidence for the GPU.
 */
#include <linux/errno.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_irq.h>
#include <linux/platform_device.h>
#include <linux/string.h>
#include <linux/types.h>

#include "rodin_mt6899_gpu.h"

/* Binding reg: one range, 2 address + 2 size cells (mt6899-gpu.dtsi). */
#define RODIN_GPU_REG_CELLS	4
#define RODIN_GPU_REG_BASE	0x13000000U
#define RODIN_GPU_REG_SIZE	0x480000U
/* Binding interrupts: JOB, MMU, GPU, EVENT, PWR, GPUEB_MBOX1. */
#define RODIN_GPU_IRQ_COUNT	6
/* Each binding interrupt is a 3-cell GIC spec: <GIC_SPI spi level>. */
#define RODIN_GPU_IRQ_CELLS	(RODIN_GPU_IRQ_COUNT * 3)

/*
 * Dependency handles are plain presence flags in the skeleton.  A
 * future real driver replaces them with actual provider/clk/OPP/
 * IOMMU/supply lookups; until then nothing is acquired, so nothing
 * can leak.  Resolving a phandle here only proves the provider node
 * exists in the tree; it does not power, clock or map anything.
 * The node reference is put before returning on both paths: that
 * put is the complete unwind of this skeleton.
 */
struct rodin_mt6899_gpu {
	struct rodin_mt6899_gpu_deps deps;
};

/*
 * Validate EVERY entry of a provider list, fail-closed.
 *
 * clocks/power-domains/iommus entries are phandle+argument
 * specifiers (<&provider arg...>), so they must be walked with
 * of_parse_phandle_with_args() and the provider's own
 * #clock-cells/#power-domain-cells/#iommu-cells count: plain
 * of_parse_phandle() (cell_count=0) would treat each argument
 * cell as a phandle, stopping the walk early (fail-open: later
 * entries never checked) or refusing on a coincidental value.
 * cells_name is NULL only for pure-phandle properties
 * (operating-points-v2, mali-supply), where 0 argument cells is
 * the correct specifier size.
 *
 * Any parse error is a refusal, never end-of-list: a missing
 * property, an empty list, a truncated specifier, a provider
 * without its #*-cells property or a dangling phandle all make
 * of_count_phandle_with_args()/of_parse_phandle_with_args()
 * fail, and that failure must keep the gate closed instead of
 * counting the entries seen so far as present.
 */
static bool rodin_mt6899_gpu_provider_resolves(struct device_node *np,
					       const char *prop,
					       const char *cells_name)
{
	int count;
	int i;

	count = of_count_phandle_with_args(np, prop, cells_name);
	if (count <= 0)
		return false;
	for (i = 0; i < count; i++) {
		struct of_phandle_args args;
		bool present;

		if (of_parse_phandle_with_args(np, prop, cells_name,
					       i, &args))
			return false;
		/*
		 * A phandle to a disabled provider node proves
		 * nothing: that provider cannot serve, so the
		 * deferral must stay instead of counting it as
		 * present.  The reference from the parse is put
		 * on every path before returning.
		 */
		/*
		 * A phandle back to this very node (e.g. an OPP
		 * table or supply pointing at the GPU itself) is
		 * a self-reference, not a provider: it proves no
		 * external clock/power/IOMMU exists.
		 */
		present = args.np != np &&
			of_device_is_available(args.np);
		of_node_put(args.np);
		if (!present)
			return false;
	}
	return true;
}

/*
 * Validate reg against the binding by reading the DT cells only.
 * This is a description check, not a resource claim: no mapping,
 * no request, no register access.  A node describing another range
 * is the wrong node and must refuse, not probe a guessed GPU.
 */
static bool rodin_mt6899_gpu_reg_valid(struct device_node *np)
{
	u32 cells[RODIN_GPU_REG_CELLS];
	int len;

	/*
	 * Exact length first: reading only the first 4 cells
	 * would let a second range appended to reg pass as the
	 * single binding range.
	 */
	if (!of_get_property(np, "reg", &len) ||
	    len != (int)sizeof(cells))
		return false;
	if (of_property_read_u32_array(np, "reg", cells,
				       RODIN_GPU_REG_CELLS))
		return false;
	return !cells[0] && cells[1] == RODIN_GPU_REG_BASE &&
		!cells[2] && cells[3] == RODIN_GPU_REG_SIZE;
}

/*
 * Validate the interrupt spec exactly, not just its count: six
 * interrupts with wrong, duplicated or reordered SPIs (or a
 * different trigger type) describe another wiring and must
 * refuse.  Expected cells are the binding order JOB, MMU, GPU,
 * EVENT, PWR, GPUEB_MBOX1 as <GIC_SPI spi IRQ_TYPE_LEVEL_HIGH>
 * (GIC_SPI is 0, IRQ_TYPE_LEVEL_HIGH is 4); any other parent
 * encoding refuses rather than being guessed at.
 */
static bool rodin_mt6899_gpu_irq_valid(struct device_node *np)
{
	static const u32 expected[RODIN_GPU_IRQ_CELLS] = {
		0, 648, 4, 0, 647, 4, 0, 646, 4,
		0, 649, 4, 0, 650, 4, 0, 654, 4,
	};
	u32 cells[RODIN_GPU_IRQ_CELLS];
	int len;
	int i;

	if (of_irq_count(np) != RODIN_GPU_IRQ_COUNT)
		return false;
	if (!of_get_property(np, "interrupts", &len) ||
	    len != (int)sizeof(cells))
		return false;
	if (of_property_read_u32_array(np, "interrupts", cells,
				       RODIN_GPU_IRQ_CELLS))
		return false;
	for (i = 0; i < RODIN_GPU_IRQ_CELLS; i++) {
		if (cells[i] != expected[i])
			return false;
	}
	return true;
}

/*
 * Validate the node identity itself, exactly, not by any-match.
 *
 * of_device_is_compatible() is an any-match test: a node listing
 * the skeleton compatible next to a real Panthor or JM-generation
 * fallback would still match here, and of_device_is_available()
 * accepts a missing status or "ok".  Either smuggle would let a
 * foreign or hand-edited DTB describe a different device than
 * the binding pins offline, so require: the compatible list is
 * exactly the one skeleton string, status is exactly the string
 * the binding allows for an enabled node, and the vendor consts
 * l2-hash-values/system-coherency match the binding.  The
 * interrupt-names, when present at all, must be the binding
 * order; a swapped name set would mislabel JOB/MMU/GPU/EVENT/
 * PWR/GPUEB_MBOX1 for any future consumer.  Description only:
 * nothing is mapped, enabled or claimed by checking this.
 */
static bool rodin_mt6899_gpu_node_valid(struct device_node *np)
{
	static const char * const irq_names[RODIN_GPU_IRQ_COUNT] = {
		"job", "mmu", "gpu", "event", "pwr", "gpueb-mbox1",
	};
	const char *str;
	u32 cells[3];
	int len;
	int i;

	if (of_property_count_strings(np, "compatible") != 1 ||
	    of_property_read_string_index(np, "compatible", 0, &str) ||
	    strcmp(str, "mediatek,mt6899-mali-gpu-skeleton"))
		return false;
	if (of_property_read_string(np, "status", &str) ||
	    strcmp(str, "okay"))
		return false;
	if (!of_get_property(np, "l2-hash-values", &len) ||
	    len != (int)sizeof(cells) ||
	    of_property_read_u32_array(np, "l2-hash-values", cells, 3) ||
	    cells[0] != 0xb || cells[1] != 0xe || cells[2])
		return false;
	if (!of_get_property(np, "system-coherency", &len) ||
	    len != (int)sizeof(cells[0]) ||
	    of_property_read_u32(np, "system-coherency", &cells[0]) ||
	    cells[0])
		return false;
	if (!of_get_property(np, "interrupt-names", NULL))
		return true;
	if (of_property_count_strings(np, "interrupt-names") !=
	    RODIN_GPU_IRQ_COUNT)
		return false;
	for (i = 0; i < RODIN_GPU_IRQ_COUNT; i++) {
		if (of_property_read_string_index(np, "interrupt-names",
						  i, &str) ||
		    strcmp(str, irq_names[i]))
			return false;
	}
	return true;
}

static int rodin_mt6899_gpu_probe(struct platform_device *pdev)
{
	struct device_node *np = pdev->dev.of_node;
	struct rodin_mt6899_gpu gpu = { { 0 } };

	/*
	 * A disabled node registers nothing, not even a deferral.
	 * The compatible is checked too: a manual bind
	 * (driver_override/bind) must not run this skeleton on
	 * the real Panthor node, which it deliberately never
	 * binds -- only the -skeleton node is ours to refuse.
	 */
	if (!np ||
	    !of_device_is_compatible(np,
				     "mediatek,mt6899-mali-gpu-skeleton") ||
	    !of_device_is_available(np))
		return -ENODEV;

	/*
	 * Identity stays unconfirmed by construction: there is no
	 * DT property, module parameter or code path in this
	 * skeleton that sets it.  Confirming G615 x G720 (issue
	 * #17) requires primary evidence plus a code change; until
	 * then the gate refuses with -EOPNOTSUPP even if every
	 * provider below were present.
	 */
	gpu.deps.identity_confirmed = 0;
	gpu.deps.node_valid = rodin_mt6899_gpu_node_valid(np);
	gpu.deps.reg_valid = rodin_mt6899_gpu_reg_valid(np);
	gpu.deps.irq_valid = rodin_mt6899_gpu_irq_valid(np);
	gpu.deps.power_domain_present =
		rodin_mt6899_gpu_provider_resolves(np, "power-domains",
						   "#power-domain-cells");
	gpu.deps.clk_present =
		rodin_mt6899_gpu_provider_resolves(np, "clocks",
						   "#clock-cells");
	gpu.deps.opp_table_present =
		rodin_mt6899_gpu_provider_resolves(np,
						   "operating-points-v2",
						   NULL);
	gpu.deps.iommu_present =
		rodin_mt6899_gpu_provider_resolves(np, "iommus",
						   "#iommu-cells");
	gpu.deps.supply_present =
		rodin_mt6899_gpu_provider_resolves(np, "mali-supply",
						   NULL);

	if (!gpu.deps.identity_confirmed)
		dev_err(&pdev->dev,
			"identity unconfirmed (G615 x G720, #17), refusing\n");
	if (!gpu.deps.node_valid)
		dev_err(&pdev->dev,
			"node does not match binding identity, refusing\n");
	if (!gpu.deps.reg_valid)
		dev_err(&pdev->dev,
			"reg does not match binding range, refusing\n");
	if (!gpu.deps.irq_valid)
		dev_err(&pdev->dev,
			"interrupt spec does not match binding, refusing\n");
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
	if (!gpu.deps.supply_present)
		dev_err(&pdev->dev,
			"missing provider: mali-supply, deferring\n");

	/*
	 * Guard first, registration never (yet): the gate runs before
	 * any DRM allocation/registration, MMIO mapping or clock
	 * enable could be added below it, and it never succeeds in
	 * this skeleton.  Do not fake presence above: claiming an
	 * identity or a provider we did not prove would break the
	 * fail-closed invariant.  Nothing was acquired above, so
	 * returning the gate verdict is the complete unwind.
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

MODULE_DESCRIPTION("Rodin MT6899 Mali skeleton (fail-closed, no MMIO)");
MODULE_LICENSE("GPL");
