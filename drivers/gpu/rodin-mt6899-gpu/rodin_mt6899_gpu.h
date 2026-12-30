/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Rodin (POCO X7 Pro) / MT6899 GPU skeleton gate.
 *
 * Fail-closed by design: this header contains the only decision logic
 * of the skeleton and it never authorises hardware access.  There is
 * no MMIO, no clock/regulator enable and no power sequencing here.
 *
 * Identity gate (issue #17): the exact Mali model is UNCONFIRMED --
 * reports diverge between G615 and G720 and no GPU ID register has
 * been read on hardware in the 7.3 tree (HW=0, NAO-FLASHABLE).
 * Neither model may be claimed by compatible, title, config or code
 * until primary evidence (authorised read-only ID collection or a
 * primary vendor source) settles it.  What is settled is only the
 * family/path: Mali Valhall CSF is driven by Panthor, never by the
 * JM-generation driver.  identity_confirmed therefore has no setter
 * in this skeleton: no DT property can flip it, and confirming the
 * identity is a code change carrying the evidence, not a DT flip.
 *
 * Provider guard (Panthor path): the binding mediatek,mt6899-mali
 * requires power-domains, clocks, operating-points-v2, iommus and
 * mali-supply before status "okay", and none of those providers is
 * ported yet.  The probe must therefore refuse before any DRM
 * registration, MMIO mapping or clock enable when identity is
 * unconfirmed, when reg/interrupts do not match the binding, or
 * when any provider is unresolved, instead of registering a DRM
 * device that would hang or fault on real hardware.
 *
 * Return contract of rodin_mt6899_gpu_probe_gate():
 *   -ENODEV       (-19)  if there is no dependency record at all;
 *   -EOPNOTSUPP   (-95)  if the GPU identity is unconfirmed (the
 *                         G615 x G720 question, issue #17), and
 *                         also even if identity and every provider
 *                         were present, because the real Panthor
 *                         bring-up is not implemented here yet;
 *   -EINVAL       (-22)  if the node itself (exact compatible,
 *                         status, l2-hash-values, system-coherency
 *                         and interrupt-names when present), reg or
 *                         the interrupt set does not match the
 *                         binding (wrong node described), or
 *                         if any flag is outside the exact {0,1}
 *                         domain (corrupted record: an errno or
 *                         counter stored in a flag field is
 *                         never "confirmed"/"present");
 *   -EPROBE_DEFER (-517) if power-domain, clock, OPP table,
 *                         IOMMU/SMMU or mali-supply is missing.
 * The gate therefore never returns success in this skeleton.
 */
#ifndef RODIN_MT6899_GPU_H
#define RODIN_MT6899_GPU_H

#define RODIN_GPU_ENODEV	19
#define RODIN_GPU_EINVAL	22
#define RODIN_GPU_EOPNOTSUPP	95
#define RODIN_GPU_EPROBE_DEFER	517

struct rodin_mt6899_gpu_deps {
	int identity_confirmed;
	int node_valid;
	int reg_valid;
	int irq_valid;
	int power_domain_present;
	int clk_present;
	int opp_table_present;
	int iommu_present;
	int supply_present;
};

static inline int
rodin_mt6899_gpu_probe_gate(const struct rodin_mt6899_gpu_deps *deps)
{
	if (!deps)
		return -RODIN_GPU_ENODEV;
	/*
	 * Exact {0,1} domain first: junk in any flag (e.g. an
	 * errno stored in the field) must neither mask the
	 * unconfirmed identity (G615 x G720, #17) nor swallow
	 * a provider deferral by counting as present.
	 */
	if ((deps->identity_confirmed & ~1) ||
	    (deps->node_valid & ~1) ||
	    (deps->reg_valid & ~1) ||
	    (deps->irq_valid & ~1) ||
	    (deps->power_domain_present & ~1) ||
	    (deps->clk_present & ~1) ||
	    (deps->opp_table_present & ~1) ||
	    (deps->iommu_present & ~1) ||
	    (deps->supply_present & ~1))
		return -RODIN_GPU_EINVAL;
	/* Identity first: deferring cannot fix an unproven model. */
	if (!deps->identity_confirmed)
		return -RODIN_GPU_EOPNOTSUPP;
	if (!deps->node_valid)
		return -RODIN_GPU_EINVAL;
	if (!deps->reg_valid)
		return -RODIN_GPU_EINVAL;
	if (!deps->irq_valid)
		return -RODIN_GPU_EINVAL;
	if (!deps->power_domain_present)
		return -RODIN_GPU_EPROBE_DEFER;
	if (!deps->clk_present)
		return -RODIN_GPU_EPROBE_DEFER;
	if (!deps->opp_table_present)
		return -RODIN_GPU_EPROBE_DEFER;
	if (!deps->iommu_present)
		return -RODIN_GPU_EPROBE_DEFER;
	if (!deps->supply_present)
		return -RODIN_GPU_EPROBE_DEFER;

	/* All present, but no real driver yet: stay closed. */
	return -RODIN_GPU_EOPNOTSUPP;
}

#endif /* RODIN_MT6899_GPU_H */
