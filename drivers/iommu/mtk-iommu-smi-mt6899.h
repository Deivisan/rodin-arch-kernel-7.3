/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MT6899 (rodin) IOMMU/SMI fail-closed skeleton gate.
 * NAO-FLASHABLE, HW=0: no register map, clock, power domain,
 * smi-supply or larb port data is proven for MT6899 in 7.3,
 * so the only permitted behaviour is refusing probe.
 */
#ifndef _MTK_IOMMU_SMI_MT6899_H
#define _MTK_IOMMU_SMI_MT6899_H

/* 42 DTS nodes (3 smi-common + 35 larb + 4 iommu), all disabled. */
#define MT6899_IOMMU_SMI_NODE_COUNT	42
/* Compatible census claimed by the refusal, nothing else. */
#define MT6899_IOMMU_SMI_COMPAT_COUNT	7

#define MT6899_IOMMU_SMI_ENODEV		19
#define MT6899_IOMMU_SMI_EINVAL		22
#define MT6899_IOMMU_SMI_EOPNOTSUPP	95
#define MT6899_IOMMU_SMI_EPROBE_DEFER	517

/*
 * Pure decision logic of the skeleton: claims only, no MMIO,
 * clock, power or registration.  Every field is an exact
 * {0,1} claim and nothing in this tree proves any of them:
 * clocks, power-domains and smi-supply providers are not
 * ported, the larb port census is not proven, and no
 * MT6899 register/IRQ data has been measured.  The probe
 * therefore passes an all-zero record.  Setting a field
 * without primary evidence would be inventing hardware
 * behaviour, and even every claim set still refuses:
 * there is no iommu ops port to succeed into yet.
 *
 * Return contract:
 *   -ENODEV       no record, or node not available;
 *   -EINVAL       any flag outside {0,1} (corrupted
 *                 record, never "present" by truthiness);
 *   -EPROBE_DEFER clock, power-domain or smi-supply
 *                 provider missing;
 *   -EOPNOTSUPP   larb ports or register/IRQ data unproven,
 *                 and also with every claim set (no ops).
 * The gate therefore never returns success in this skeleton.
 */
struct mtk_iommu_smi_mt6899_deps {
	int node_available;
	int clk_present;
	int power_domain_present;
	int smi_supply_present;
	int larb_ports_proven;
	int reg_irq_data_proven;
};

static inline int
mtk_iommu_smi_mt6899_probe_gate(const struct mtk_iommu_smi_mt6899_deps *deps)
{
	if (!deps)
		return -MT6899_IOMMU_SMI_ENODEV;
	if ((deps->node_available & ~1) ||
	    (deps->clk_present & ~1) ||
	    (deps->power_domain_present & ~1) ||
	    (deps->smi_supply_present & ~1) ||
	    (deps->larb_ports_proven & ~1) ||
	    (deps->reg_irq_data_proven & ~1))
		return -MT6899_IOMMU_SMI_EINVAL;
	if (!deps->node_available)
		return -MT6899_IOMMU_SMI_ENODEV;
	if (!deps->clk_present)
		return -MT6899_IOMMU_SMI_EPROBE_DEFER;
	if (!deps->power_domain_present)
		return -MT6899_IOMMU_SMI_EPROBE_DEFER;
	if (!deps->smi_supply_present)
		return -MT6899_IOMMU_SMI_EPROBE_DEFER;
	if (!deps->larb_ports_proven)
		return -MT6899_IOMMU_SMI_EOPNOTSUPP;
	if (!deps->reg_irq_data_proven)
		return -MT6899_IOMMU_SMI_EOPNOTSUPP;

	/* All claimed, but no iommu ops port yet: stay closed. */
	return -MT6899_IOMMU_SMI_EOPNOTSUPP;
}

#endif /* _MTK_IOMMU_SMI_MT6899_H */
