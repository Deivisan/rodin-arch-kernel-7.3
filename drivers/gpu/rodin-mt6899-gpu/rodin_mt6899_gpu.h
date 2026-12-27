/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Rodin (POCO X7 Pro) / MT6899 GPU skeleton gate.
 *
 * Fail-closed by design: this header contains the only decision logic
 * of the skeleton and it never authorises hardware access.  There is
 * no MMIO, no clock/regulator enable and no power sequencing here.
 *
 * Provider guard (Panthor path, Mali-G720 CSF): the binding
 * mediatek,mt6899-mali requires power-domains, clocks,
 * operating-points-v2 and iommus before status "okay", and none of
 * those providers is ported yet.  The probe must therefore refuse
 * before any DRM registration, MMIO mapping or clock enable when
 * any of the four providers is unresolved, instead of registering
 * a DRM device that would hang or fault on real hardware.
 *
 * Return contract of rodin_mt6899_gpu_probe_gate():
 *   -EPROBE_DEFER (-517) if power-domain, clock, OPP table or
 *                         IOMMU/SMMU provider is missing;
 *   -ENODEV       (-19)  if there is no dependency record at all;
 *   -EOPNOTSUPP   (-95)  even if all four are present, because the
 *                         real Panthor bring-up is not implemented
 *                         in this skeleton yet.
 * The gate therefore never returns success in this skeleton.
 */
#ifndef RODIN_MT6899_GPU_H
#define RODIN_MT6899_GPU_H

#define RODIN_GPU_ENODEV	19
#define RODIN_GPU_EOPNOTSUPP	95
#define RODIN_GPU_EPROBE_DEFER	517

struct rodin_mt6899_gpu_deps {
	int power_domain_present;
	int clk_present;
	int opp_table_present;
	int iommu_present;
};

static inline int
rodin_mt6899_gpu_probe_gate(const struct rodin_mt6899_gpu_deps *deps)
{
	if (!deps)
		return -RODIN_GPU_ENODEV;
	if (!deps->power_domain_present)
		return -RODIN_GPU_EPROBE_DEFER;
	if (!deps->clk_present)
		return -RODIN_GPU_EPROBE_DEFER;
	if (!deps->opp_table_present)
		return -RODIN_GPU_EPROBE_DEFER;
	if (!deps->iommu_present)
		return -RODIN_GPU_EPROBE_DEFER;

	/* All providers present, but no real driver yet: stay closed. */
	return -RODIN_GPU_EOPNOTSUPP;
}

#endif /* RODIN_MT6899_GPU_H */
