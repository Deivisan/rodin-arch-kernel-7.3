/* SPDX-License-Identifier: GPL-2.0 */
/*
 * Rodin (POCO X7 Pro) / MT6899 GPU skeleton gate.
 *
 * Fail-closed by design: this header contains the only decision logic
 * of the skeleton and it never authorises hardware access.  There is
 * no MMIO, no clock/regulator enable and no power sequencing here.
 *
 * Return contract of rodin_mt6899_gpu_probe_gate():
 *   -ENODEV      (-19) if provider, clock or regulator is missing;
 *   -EOPNOTSUPP  (-95) even if all three are present, because the
 *                      real Mali bring-up is not implemented yet.
 * The gate therefore never returns 0 in this skeleton.
 */
#ifndef RODIN_MT6899_GPU_H
#define RODIN_MT6899_GPU_H

#define RODIN_GPU_ENODEV	19
#define RODIN_GPU_EOPNOTSUPP	95

struct rodin_mt6899_gpu_deps {
	int provider_present;
	int clk_present;
	int regulator_present;
};

static inline int
rodin_mt6899_gpu_probe_gate(const struct rodin_mt6899_gpu_deps *deps)
{
	if (!deps)
		return -RODIN_GPU_ENODEV;
	if (!deps->provider_present)
		return -RODIN_GPU_ENODEV;
	if (!deps->clk_present)
		return -RODIN_GPU_ENODEV;
	if (!deps->regulator_present)
		return -RODIN_GPU_ENODEV;

	/* All deps present, but no real driver yet: stay closed. */
	return -RODIN_GPU_EOPNOTSUPP;
}

#endif /* RODIN_MT6899_GPU_H */
