// SPDX-License-Identifier: GPL-2.0
/*
 * Copyright (c) 2020 MediaTek Inc.
 */

#include <linux/bitfield.h>
#include <linux/cpufreq.h>
#include <linux/energy_model.h>
#include <linux/init.h>
#include <linux/iopoll.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_platform.h>
#include <linux/platform_device.h>
#include <linux/regulator/consumer.h>
#include <linux/slab.h>

#define LUT_MAX_ENTRIES			32U
#define LUT_FREQ			GENMASK(11, 0)
#define LUT_ROW_SIZE			0x4
#define CPUFREQ_HW_STATUS		BIT(0)
#define SVS_HW_STATUS			BIT(1)
#define POLL_USEC			1000
#define TIMEOUT_USEC			300000

#define FDVFS_FDIV_HZ (26 * 1000)

enum {
	REG_FREQ_LUT_TABLE,
	REG_FREQ_ENABLE,
	REG_FREQ_PERF_STATE,
	REG_FREQ_HW_STATE,
	REG_EM_POWER_TBL,
	REG_FREQ_LATENCY,

	REG_ARRAY_SIZE,
};

struct mtk_cpufreq_priv {
	struct device *dev;
	const struct mtk_cpufreq_variant *variant;
	void __iomem *fdvfs;
};

struct mtk_cpufreq_domain {
	struct mtk_cpufreq_priv *parent;
	struct cpufreq_frequency_table *table;
	void __iomem *reg_bases[REG_ARRAY_SIZE];
	struct resource *res;
	void __iomem *base;
	int nr_opp;
};

struct mtk_cpufreq_variant {
	int (*init)(struct mtk_cpufreq_priv *priv);
	const u16 reg_offsets[REG_ARRAY_SIZE];
	const bool is_hybrid_dvfs;
	/*
	 * PERF_STATE carries the target frequency in kHz instead of a
	 * LUT index, and reads back either an index or a frequency.
	 * This is the MT6899 firmware behaviour when its freq-scaling
	 * flag in CSRAM is set (vendor mediatek-cpufreq-hw_main.c);
	 * writing a bare index there would request a nonsense rate.
	 */
	const bool perf_state_is_freq;
	/*
	 * CPU rails are described as proc*-supply on the separate
	 * cpuhvfs node, not as cpu-supply on the cpu nodes, so the
	 * probe-time cpu regulator gate can never pass.  The firmware
	 * engine owns the rails; skip the gate for such SoCs.
	 */
	const bool no_cpu_supply;
	/*
	 * No proven cooling-device/trip/cooling-map exists for this
	 * SoC (vendor ships cooling-maps = 0, LVTS sensor disabled,
	 * HW unmeasured).  CPUFREQ_IS_COOLING_DEV would let the
	 * cpufreq core register a cooling device the moment a
	 * policy exists and CPU_THERMAL is on, and register_em
	 * would publish an unmeasured EM power model for the
	 * power-allocator governor.  Both are actuation claims
	 * without proof: gate them off per-variant, fail-closed,
	 * until cooler+trip are measured on hardware.
	 */
	const bool no_cooling_dev;
	/*
	 * System suspend is unproven for this SoC: no SPM/SCP
	 * sequencing, no wakeup source and no resume path has been
	 * measured (CONFIG_SUSPEND/CPU_IDLE off, suspend skeleton
	 * probe refuses, performance node disabled).  If suspend is
	 * ever switched on before that proof, the cpufreq suspend
	 * callback must refuse instead of letting the core freeze
	 * policies around a firmware DVFS engine whose state across
	 * suspend/resume is unknown.  Fail-closed per-variant so
	 * proven SoCs keep the generic no-op behaviour.
	 */
	const bool suspend_unproven;
	/*
	 * Number of performance domains the compatible describes, or
	 * 0 when the count is SoC-dependent (base/mt8196).  A
	 * performance-domains index outside this range is a DT bug:
	 * platform_get_resource() alone would happily map a fourth
	 * window (e.g. cpuhvfs) as a domain if the DTS grew one.
	 */
	const unsigned int nr_domains;
	/*
	 * No DT operating-points table exists for this SoC: the
	 * vendor CPU nodes carry no operating-points(-v2) and no
	 * opp-hz/opp-microvolt (frequency/voltage belong to the
	 * cpufreq-hw firmware LUT).  A DT OPP table appearing on a
	 * CPU or on this node is therefore invented/unproven, and
	 * PM_OPP/cpufreq-dt could arm scaling from guessed Hz/uV
	 * pairs while this driver ignores the table.  Refuse probe
	 * instead of half-arming DVFS, fail-closed per-variant so
	 * SoCs with a proven DT OPP table keep probing.
	 */
	const bool no_dt_opp;
};

static const struct mtk_cpufreq_variant cpufreq_mtk_base_variant = {
	.reg_offsets = {
		[REG_FREQ_LUT_TABLE]	= 0x0,
		[REG_FREQ_ENABLE]	= 0x84,
		[REG_FREQ_PERF_STATE]	= 0x88,
		[REG_FREQ_HW_STATE]	= 0x8c,
		[REG_EM_POWER_TBL]	= 0x90,
		[REG_FREQ_LATENCY]	= 0x110,
	},
};

/*
 * MT6899 (rodin): three performance domains of 0x120, register
 * offsets identical to the base variant except REG_FREQ_LATENCY,
 * which sits at 0x114 as on MT8196 (vendor driver data, verified
 * against kernel_device_modules-6.6 mediatek-cpufreq-hw_main.c).
 * FDVFS is a separate mediatek,fdvfs node on this SoC, not the
 * first reg of this node, so is_hybrid_dvfs stays false and the
 * PERF_STATE frequency path below is used instead.
 */
static const struct mtk_cpufreq_variant cpufreq_mtk_mt6899_variant = {
	.reg_offsets = {
		[REG_FREQ_LUT_TABLE]	= 0x0,
		[REG_FREQ_ENABLE]	= 0x84,
		[REG_FREQ_PERF_STATE]	= 0x88,
		[REG_FREQ_HW_STATE]	= 0x8c,
		[REG_EM_POWER_TBL]	= 0x90,
		[REG_FREQ_LATENCY]	= 0x114,
	},
	.perf_state_is_freq = true,
	.no_cpu_supply = true,
	.no_cooling_dev = true,
	.suspend_unproven = true,
	.nr_domains = 3,
	.no_dt_opp = true,
};

static int mtk_cpufreq_hw_mt8196_init(struct mtk_cpufreq_priv *priv)
{
	priv->fdvfs = devm_of_iomap(priv->dev, priv->dev->of_node, 0, NULL);
	if (IS_ERR(priv->fdvfs))
		return dev_err_probe(priv->dev, PTR_ERR(priv->fdvfs),
				     "failed to get fdvfs iomem\n");

	return 0;
}

static const struct mtk_cpufreq_variant cpufreq_mtk_mt8196_variant = {
	.init = mtk_cpufreq_hw_mt8196_init,
	.reg_offsets = {
		[REG_FREQ_LUT_TABLE]	= 0x0,
		[REG_FREQ_ENABLE]	= 0x84,
		[REG_FREQ_PERF_STATE]	= 0x88,
		[REG_FREQ_HW_STATE]	= 0x8c,
		[REG_EM_POWER_TBL]	= 0x90,
		[REG_FREQ_LATENCY]	= 0x114,
	},
	.is_hybrid_dvfs = true,
};

static int __maybe_unused
mtk_cpufreq_get_cpu_power(struct device *cpu_dev, unsigned long *uW,
			  unsigned long *KHz)
{
	struct mtk_cpufreq_domain *data;
	struct cpufreq_policy *policy;
	int i;

	policy = cpufreq_cpu_get_raw(cpu_dev->id);
	if (!policy)
		return -EINVAL;

	data = policy->driver_data;

	if (data->nr_opp <= 0)
		return -EINVAL;

	for (i = 0; i < data->nr_opp; i++) {
		if (data->table[i].frequency < *KHz)
			break;
	}
	/* *KHz acima do topo: i==0 e i-- lia table[-1]/EM[-4]. */
	if (i > 0)
		i--;

	*KHz = data->table[i].frequency;
	/* Provide micro-Watts value to the Energy Model */
	*uW = readl_relaxed(data->reg_bases[REG_EM_POWER_TBL] +
			    i * LUT_ROW_SIZE);

	return 0;
}

static void mtk_cpufreq_hw_fdvfs_switch(unsigned int target_freq,
					struct cpufreq_policy *policy)
{
	struct mtk_cpufreq_domain *data = policy->driver_data;
	struct mtk_cpufreq_priv *priv = data->parent;
	unsigned int cpu;

	target_freq = DIV_ROUND_UP(target_freq, FDVFS_FDIV_HZ);
	for_each_cpu(cpu, policy->real_cpus) {
		writel_relaxed(target_freq, priv->fdvfs + cpu * 4);
	}
}

static int mtk_cpufreq_hw_target_index(struct cpufreq_policy *policy,
				       unsigned int index)
{
	struct mtk_cpufreq_domain *data = policy->driver_data;
	unsigned int target_freq;

	if (index >= (unsigned int)data->nr_opp)
		return -EINVAL;

	if (data->parent->fdvfs) {
		target_freq = policy->freq_table[index].frequency;
		mtk_cpufreq_hw_fdvfs_switch(target_freq, policy);
	} else if (data->parent->variant->perf_state_is_freq) {
		target_freq = policy->freq_table[index].frequency;
		writel_relaxed(target_freq,
			       data->reg_bases[REG_FREQ_PERF_STATE]);
	} else {
		writel_relaxed(index, data->reg_bases[REG_FREQ_PERF_STATE]);
	}

	return 0;
}

static unsigned int mtk_cpufreq_hw_get(unsigned int cpu)
{
	struct mtk_cpufreq_domain *data;
	struct cpufreq_policy *policy;
	unsigned int index;

	policy = cpufreq_cpu_get_raw(cpu);
	if (!policy)
		return 0;

	data = policy->driver_data;

	index = readl_relaxed(data->reg_bases[REG_FREQ_PERF_STATE]);

	/*
	 * MT6899 firmware may report the current frequency in kHz
	 * here instead of a LUT index.  Accept it only inside the
	 * table range (descending, as populated from the LUT);
	 * anything else is not a rate we can trust.
	 */
	if (data->parent->variant->perf_state_is_freq &&
	    index >= LUT_MAX_ENTRIES) {
		if (data->nr_opp > 0 &&
		    index <= data->table[0].frequency &&
		    index >= data->table[data->nr_opp - 1].frequency)
			return index;
		return 0;
	}

	/* Indice alem da LUT lida: table[] tem END/zeros, nao uma freq. */
	if (index >= (unsigned int)data->nr_opp)
		return 0;

	return data->table[index].frequency;
}

static unsigned int mtk_cpufreq_hw_fast_switch(struct cpufreq_policy *policy,
					       unsigned int target_freq)
{
	struct mtk_cpufreq_domain *data = policy->driver_data;
	unsigned int index;

	index = cpufreq_table_find_index_dl(policy, target_freq, false);
	/* END/zero padding is not an OPP: clamp to the lowest entry. */
	if (index >= (unsigned int)data->nr_opp)
		index = data->nr_opp - 1;

	if (data->parent->fdvfs)
		mtk_cpufreq_hw_fdvfs_switch(target_freq, policy);
	else if (data->parent->variant->perf_state_is_freq)
		writel_relaxed(policy->freq_table[index].frequency,
			       data->reg_bases[REG_FREQ_PERF_STATE]);
	else
		writel_relaxed(index, data->reg_bases[REG_FREQ_PERF_STATE]);

	return policy->freq_table[index].frequency;
}

static int mtk_cpu_create_freq_table(struct platform_device *pdev,
				     struct mtk_cpufreq_domain *data)
{
	struct device *dev = &pdev->dev;
	u32 temp, i, freq, prev_freq = 0;
	void __iomem *base_table;

	data->table = devm_kcalloc(dev, LUT_MAX_ENTRIES + 1,
				   sizeof(*data->table), GFP_KERNEL);
	if (!data->table)
		return -ENOMEM;

	base_table = data->reg_bases[REG_FREQ_LUT_TABLE];

	for (i = 0; i < LUT_MAX_ENTRIES; i++) {
		temp = readl_relaxed(base_table + (i * LUT_ROW_SIZE));
		freq = FIELD_GET(LUT_FREQ, temp) * 1000;

		/* Zero e padding/fim, nunca OPP de 0 kHz na tabela. */
		if (!freq || freq == prev_freq)
			break;

		/* get/power assumem LUT estritamente descendente. */
		if (prev_freq && freq > prev_freq)
			return -EINVAL;

		data->table[i].frequency = freq;

		dev_dbg(dev, "index=%d freq=%d\n", i, data->table[i].frequency);

		prev_freq = freq;
	}

	data->table[i].frequency = CPUFREQ_TABLE_END;
	data->nr_opp = i;

	/* Firmware/LUT vazia: nao habilitar HW sem freq valida. */
	if (!i)
		return -ENODEV;

	return 0;
}

static int mtk_cpu_resources_init(struct platform_device *pdev,
				  struct cpufreq_policy *policy,
				  struct mtk_cpufreq_priv *priv)
{
	struct mtk_cpufreq_domain *data;
	struct device *dev = &pdev->dev;
	struct resource *res;
	struct of_phandle_args args;
	void __iomem *base;
	int ret, i;
	int index;

	data = devm_kzalloc(dev, sizeof(*data), GFP_KERNEL);
	if (!data)
		return -ENOMEM;

	ret = of_perf_domain_get_sharing_cpumask(policy->cpu, "performance-domains",
						 "#performance-domain-cells",
						 policy->cpus, &args);
	if (ret < 0)
		return ret;

	/*
	 * args[0] is only a domain index if the phandle actually
	 * carries exactly one cell (#performance-domain-cells = 1)
	 * and points at THIS provider: with 0 cells args[0] is
	 * uninitialised stack, and a performance-domains phandle
	 * to some other provider would silently map this node's
	 * reg[index] bank for a domain it does not own.
	 */
	if (args.args_count != 1 || args.np != dev->of_node) {
		of_node_put(args.np);
		return -EINVAL;
	}

	index = args.args[0];
	of_node_put(args.np);

	if (priv->variant->nr_domains &&
	    (unsigned int)index >= priv->variant->nr_domains)
		return -EINVAL;

	/*
	 * In a cpufreq with hybrid DVFS, such as the MT8196, the first declared
	 * register range is for FDVFS, followed by the frequency domain MMIOs.
	 */
	if (priv->variant->is_hybrid_dvfs)
		index++;

	data->parent = priv;

	res = platform_get_resource(pdev, IORESOURCE_MEM, index);
	if (!res) {
		dev_err(dev, "failed to get mem resource %d\n", index);
		return -ENODEV;
	}

	/*
	 * Every reg_bases[] offset plus the LUT/EM tables must lie
	 * inside the mapped window; a truncated reg in DT would
	 * otherwise turn readl_relaxed() into an out-of-mapping
	 * fault instead of a clean probe failure.  MT6899: latency
	 * at 0x114 needs >= 0x118, vendor window is 0x120.
	 */
	for (i = REG_FREQ_LUT_TABLE; i < REG_ARRAY_SIZE; i++) {
		if (resource_size(res) <
		    priv->variant->reg_offsets[i] + LUT_ROW_SIZE)
			return -EINVAL;
	}
	if (resource_size(res) <
	    priv->variant->reg_offsets[REG_FREQ_LUT_TABLE] +
		    LUT_MAX_ENTRIES * LUT_ROW_SIZE ||
	    resource_size(res) <
	    priv->variant->reg_offsets[REG_EM_POWER_TBL] +
		    LUT_MAX_ENTRIES * LUT_ROW_SIZE)
		return -EINVAL;

	if (!request_mem_region(res->start, resource_size(res), res->name)) {
		dev_err(dev, "failed to request resource %pR\n", res);
		return -EBUSY;
	}

	base = ioremap(res->start, resource_size(res));
	if (!base) {
		dev_err(dev, "failed to map resource %pR\n", res);
		ret = -ENOMEM;
		goto release_region;
	}

	data->base = base;
	data->res = res;

	for (i = REG_FREQ_LUT_TABLE; i < REG_ARRAY_SIZE; i++)
		data->reg_bases[i] = base + priv->variant->reg_offsets[i];

	ret = mtk_cpu_create_freq_table(pdev, data);
	if (ret) {
		dev_info(dev, "Domain-%d failed to create freq table\n", index);
		iounmap(base);
		goto release_region;
	}

	policy->freq_table = data->table;
	policy->driver_data = data;

	return 0;
release_region:
	release_mem_region(res->start, resource_size(res));
	return ret;
}

static int mtk_cpufreq_hw_cpu_init(struct cpufreq_policy *policy)
{
	struct platform_device *pdev = cpufreq_get_driver_data();
	int sig, pwr_hw = CPUFREQ_HW_STATUS | SVS_HW_STATUS;
	struct mtk_cpufreq_domain *data;
	unsigned int latency;
	int ret;

	/* Get the bases of cpufreq for domains */
	ret = mtk_cpu_resources_init(pdev, policy, platform_get_drvdata(pdev));
	if (ret) {
		dev_info(&pdev->dev, "CPUFreq resource init failed\n");
		return ret;
	}

	data = policy->driver_data;

	latency = readl_relaxed(data->reg_bases[REG_FREQ_LATENCY]) * 1000;
	if (!latency)
		latency = CPUFREQ_DEFAULT_TRANSITION_LATENCY_NS;

	policy->cpuinfo.transition_latency = latency;
	policy->fast_switch_possible = true;

	/* HW should be in enabled state to proceed now */
	writel_relaxed(0x1, data->reg_bases[REG_FREQ_ENABLE]);
	if (readl_poll_timeout(data->reg_bases[REG_FREQ_HW_STATE], sig,
			       (sig & pwr_hw) == pwr_hw, POLL_USEC,
			       TIMEOUT_USEC)) {
		if (!(sig & CPUFREQ_HW_STATUS)) {
			pr_info("cpufreq hardware of CPU%d is not enabled\n",
				policy->cpu);
			/* init falhou: core nao chama exit; nao vazar
			 * regiao/mapa nem deixar HW habilitado.
			 */
			writel_relaxed(0x0, data->reg_bases[REG_FREQ_ENABLE]);
			iounmap(data->base);
			release_mem_region(data->res->start,
					   resource_size(data->res));
			policy->driver_data = NULL;
			return -ENODEV;
		}

		pr_info("SVS of CPU%d is not enabled\n", policy->cpu);
	}

	return 0;
}

static void mtk_cpufreq_hw_cpu_exit(struct cpufreq_policy *policy)
{
	struct mtk_cpufreq_domain *data = policy->driver_data;
	struct resource *res = data->res;
	void __iomem *base = data->base;

	/* HW should be in paused state now */
	writel_relaxed(0x0, data->reg_bases[REG_FREQ_ENABLE]);
	iounmap(base);
	release_mem_region(res->start, resource_size(res));
}

static void mtk_cpufreq_register_em(struct cpufreq_policy *policy)
{
	struct em_data_callback em_cb = EM_DATA_CB(mtk_cpufreq_get_cpu_power);
	struct mtk_cpufreq_domain *data = policy->driver_data;

	em_dev_register_perf_domain(get_cpu_device(policy->cpu), data->nr_opp,
				    &em_cb, policy->cpus, true);
}

/*
 * Suspend gate: a variant whose suspend/resume path is unproven
 * refuses here, so cpufreq_suspend() aborts before policies are
 * frozen around unknown firmware DVFS state.  A missing domain
 * is a corrupt description (-EINVAL), never a silent pass.
 * Resume mirrors it: if suspend was refused there is nothing to
 * resume, and a stray resume on such a variant is refused too
 * instead of pretending the DVFS engine was restored.
 */
static int mtk_cpufreq_hw_suspend(struct cpufreq_policy *policy)
{
	struct mtk_cpufreq_domain *data = policy->driver_data;

	if (!data || !data->parent || !data->parent->variant)
		return -EINVAL;
	if (data->parent->variant->suspend_unproven)
		return -EOPNOTSUPP;
	return 0;
}

static int mtk_cpufreq_hw_resume(struct cpufreq_policy *policy)
{
	struct mtk_cpufreq_domain *data = policy->driver_data;

	if (!data || !data->parent || !data->parent->variant)
		return -EINVAL;
	if (data->parent->variant->suspend_unproven)
		return -EOPNOTSUPP;
	return 0;
}

static struct cpufreq_driver cpufreq_mtk_hw_driver = {
	.flags		= CPUFREQ_NEED_INITIAL_FREQ_CHECK |
			  CPUFREQ_HAVE_GOVERNOR_PER_POLICY |
			  CPUFREQ_IS_COOLING_DEV,
	.verify		= cpufreq_generic_frequency_table_verify,
	.target_index	= mtk_cpufreq_hw_target_index,
	.get		= mtk_cpufreq_hw_get,
	.init		= mtk_cpufreq_hw_cpu_init,
	.exit		= mtk_cpufreq_hw_cpu_exit,
	.suspend	= mtk_cpufreq_hw_suspend,
	.resume		= mtk_cpufreq_hw_resume,
	.register_em	= mtk_cpufreq_register_em,
	.fast_switch	= mtk_cpufreq_hw_fast_switch,
	.name		= "mtk-cpufreq-hw",
};

/*
 * DT OPP gate for variants with no proven operating-points table
 * (see no_dt_opp): any operating-points(-v2)/required-opps/
 * opp-supported-hw on a CPU node, or operating-points(-v2)/
 * opp-table/required-opps on the performance node itself, is an
 * unproven DVFS description.  Refuse before registering the
 * cpufreq driver; a missing CPU device/node also fails closed
 * instead of skipping the scan for that CPU.
 */
static int mtk_cpufreq_hw_reject_dt_opp(struct platform_device *pdev,
					const struct mtk_cpufreq_variant *variant)
{
	static const char * const cpu_props[] = {
		"operating-points", "operating-points-v2",
		"required-opps", "opp-supported-hw",
	};
	static const char * const node_props[] = {
		"operating-points", "operating-points-v2",
		"opp-table", "required-opps",
	};
	struct device *dev = &pdev->dev;
	unsigned int i;
	int cpu;

	if (!variant->no_dt_opp)
		return 0;

	for (i = 0; i < ARRAY_SIZE(node_props); i++) {
		if (of_property_present(dev->of_node, node_props[i]))
			return dev_err_probe(dev, -EINVAL,
					     "unproven DT %s on cpufreq-hw node, no OPP proof\n",
					     node_props[i]);
	}

	for_each_present_cpu(cpu) {
		struct device *cpu_dev = get_cpu_device(cpu);
		struct device_node *cpu_np;

		if (!cpu_dev)
			return dev_err_probe(dev, -EPROBE_DEFER,
					     "Failed to get cpu%d device\n",
					     cpu);
		cpu_np = dev_of_node(cpu_dev);
		if (!cpu_np)
			return dev_err_probe(dev, -EINVAL,
					     "cpu%d has no DT node, cannot prove no OPP table\n",
					     cpu);
		for (i = 0; i < ARRAY_SIZE(cpu_props); i++) {
			if (of_property_present(cpu_np, cpu_props[i]))
				return dev_err_probe(dev, -EINVAL,
						     "unproven DT %s on cpu%d, no OPP proof\n",
						     cpu_props[i], cpu);
		}
	}

	return 0;
}

static int mtk_cpufreq_hw_driver_probe(struct platform_device *pdev)
{
	struct mtk_cpufreq_priv *priv;
	const void *data;
	int ret, cpu;
	struct device *cpu_dev;
	struct regulator *cpu_reg;

	data = of_device_get_match_data(&pdev->dev);
	if (!data)
		return -EINVAL;

	/*
	 * Make sure that all CPU supplies are available before
	 * proceeding, unless this SoC describes its CPU rails
	 * elsewhere and the firmware engine owns them.
	 */
	if (!((const struct mtk_cpufreq_variant *)data)->no_cpu_supply) {
		for_each_present_cpu(cpu) {
			cpu_dev = get_cpu_device(cpu);
			if (!cpu_dev)
				return dev_err_probe(&pdev->dev, -EPROBE_DEFER,
						     "Failed to get cpu%d device\n", cpu);

			cpu_reg = devm_regulator_get(cpu_dev, "cpu");
			if (IS_ERR(cpu_reg))
				return dev_err_probe(&pdev->dev, PTR_ERR(cpu_reg),
						     "CPU%d regulator get failed\n", cpu);
		}
	}

	priv = devm_kzalloc(&pdev->dev, sizeof(*priv), GFP_KERNEL);
	if (!priv)
		return -ENOMEM;

	priv->variant = data;
	priv->dev = &pdev->dev;

	ret = mtk_cpufreq_hw_reject_dt_opp(pdev, priv->variant);
	if (ret)
		return ret;

	if (priv->variant->init) {
		ret = priv->variant->init(priv);
		if (ret)
			return ret;
	}

	platform_set_drvdata(pdev, priv);
	cpufreq_mtk_hw_driver.driver_data = pdev;
	/*
	 * Deterministic per-variant, both ways: a re-probe of a
	 * cooling-capable SoC restores the flag/callback instead
	 * of inheriting the previous SoC's gate.
	 */
	if (priv->variant->no_cooling_dev) {
		cpufreq_mtk_hw_driver.flags &= ~CPUFREQ_IS_COOLING_DEV;
		cpufreq_mtk_hw_driver.register_em = NULL;
	} else {
		cpufreq_mtk_hw_driver.flags |= CPUFREQ_IS_COOLING_DEV;
		cpufreq_mtk_hw_driver.register_em = mtk_cpufreq_register_em;
	}

	ret = cpufreq_register_driver(&cpufreq_mtk_hw_driver);
	if (ret)
		dev_err(&pdev->dev, "CPUFreq HW driver failed to register\n");

	return ret;
}

static void mtk_cpufreq_hw_driver_remove(struct platform_device *pdev)
{
	cpufreq_unregister_driver(&cpufreq_mtk_hw_driver);
}

static const struct of_device_id mtk_cpufreq_hw_match[] = {
	{ .compatible = "mediatek,cpufreq-hw", .data = &cpufreq_mtk_base_variant },
	{ .compatible = "mediatek,mt8196-cpufreq-hw", .data = &cpufreq_mtk_mt8196_variant },
	{ .compatible = "mediatek,mt6899-cpufreq-hw", .data = &cpufreq_mtk_mt6899_variant },
	{}
};
MODULE_DEVICE_TABLE(of, mtk_cpufreq_hw_match);

static struct platform_driver mtk_cpufreq_hw_driver = {
	.probe = mtk_cpufreq_hw_driver_probe,
	.remove = mtk_cpufreq_hw_driver_remove,
	.driver = {
		.name = "mtk-cpufreq-hw",
		.of_match_table = mtk_cpufreq_hw_match,
	},
};
module_platform_driver(mtk_cpufreq_hw_driver);

MODULE_AUTHOR("Hector Yuan <hector.yuan@mediatek.com>");
MODULE_DESCRIPTION("Mediatek cpufreq-hw driver");
MODULE_LICENSE("GPL v2");
