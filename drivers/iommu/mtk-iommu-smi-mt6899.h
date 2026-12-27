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

#endif /* _MTK_IOMMU_SMI_MT6899_H */
