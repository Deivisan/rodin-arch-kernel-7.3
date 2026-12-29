// SPDX-License-Identifier: GPL-2.0-only
/*
 * MediaTek MT6899 apmixedsys PLL driver - Linux 7.3 rodin.
 *
 * NAO-FLASHABLE, HW=0: the DTS node (mt6899-clocks.dtsi,
 * clock-controller@1000c000) ships status="disabled", so this
 * driver never probes on the rodin until the node is flipped
 * with measured PLL rates and Deivison OK. Table imported
 * from the stage16 series (0012 PLL_SETCLR + 0059 HW-voter),
 * itself vendor-verbatim from clk-mt6899.c in the reference
 * corpus (oppo-mt6899-kdm).
 *
 * Register offsets, set/clr enable bits and pcw layout are from the
 * vendor clk-mt6899.c in the reference corpus (oppo-mt6899-kdm).
 * PLL_SETCLR entries use the plain set/clr enable path.
 * mainpll, univpll, mmpll, imgpll and tvdpll are vendor
 * PLL_HWV_SETCLR entries: stage 10 registers them with
 * HW-voter ops that vote through hw_ccf CG_9 (set 0x48,
 * clr 0x4c, done 0x1c24) and poll the done bit, never
 * through the plain set/clr path. Fail-closed: without a
 * mediatek,hardware-voter phandle they stay unregistered
 * holes; a deferred hw_ccf regmap defers the whole probe.
 * rstb bits (main 1, univ 2, img 3) are not touched: the
 * vendor voter semantics for them are not in the corpus.
 */
#include <dt-bindings/clock/mt6899-clk.h>

#include <linux/clk-provider.h>
#include <linux/delay.h>
#include <linux/io.h>
#include <linux/iopoll.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/of_address.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <linux/slab.h>

#include "clk-mtk.h"
#include "clk-pll.h"

#define AP_PLL_CON3		0x00c
#define APLL1_TUNER_CON0	0x040
#define APLL2_TUNER_CON0	0x044
#define APLL1_CON0		0x328
#define APLL1_CON1		0x32c
#define APLL1_CON2		0x330
#define APLL2_CON0		0x33c
#define APLL2_CON1		0x340
#define APLL2_CON2		0x344
#define MSDCPLL_CON0		0x360
#define MSDCPLL_CON1		0x364
#define EMIPLL_CON0		0x3b0
#define EMIPLL_CON1		0x3b4
#define EMIPLL2_CON0		0x3c0
#define EMIPLL2_CON1		0x3c4
#define ADSPPLL_CON0		0x380
#define ADSPPLL_CON1		0x384
#define TVDPLL_CON0		0x248
#define TVDPLL_CON1		0x24c
#define UNIVPLL_CON0		0x308
#define UNIVPLL_CON1		0x30c
#define MAINPLL_CON0		0x350
#define MAINPLL_CON1		0x354
#define IMGPLL_CON0		0x370
#define IMGPLL_CON1		0x374
#define MMPLL_CON0		0x3a0
#define MMPLL_CON1		0x3a4

/* hw_ccf HW-voter group 9 (vendor HWV_CG_9_*) */
#define HWV_CG_9_SET		0x0048
#define HWV_CG_9_CLR		0x004c
#define HWV_CG_9_DONE		0x1c24

/* vendor setclr_data: en 0x914, set 0x918, clr 0x91c */
#define PLL_EN		0x914
#define PLL_EN_SET	0x918
#define PLL_EN_CLR	0x91c

#define MT6899_PLL_FMAX		(3800UL * MHZ)
#define MT6899_PLL_FMIN		(1500UL * MHZ)
#define MT6899_INTEGER_BITS	8

static int mt6899_pll_is_prepared(struct clk_hw *hw)
{
	struct mtk_clk_pll *pll = to_mtk_clk_pll(hw);

	return !!(readl(pll->base_addr + PLL_EN) &
		  BIT(pll->data->pll_en_bit));
}

static int mt6899_pll_prepare(struct clk_hw *hw)
{
	struct mtk_clk_pll *pll = to_mtk_clk_pll(hw);
	u32 val;
	int ret;

	writel(BIT(pll->data->pll_en_bit), pll->base_addr + PLL_EN_SET);
	usleep_range(20, 40);

	/*
	 * Fail-closed: do not report prepared until the same PLL_EN
	 * bit is_prepared() reads is actually set (poll window mirrors
	 * the HW-voter done poll below). On timeout withdraw the
	 * enable request: clk core does not call unprepare() after a
	 * failed prepare(), so leaving it asserted would be fail-open.
	 */
	ret = readl_poll_timeout(pll->base_addr + PLL_EN, val,
				 val & BIT(pll->data->pll_en_bit),
				 10, 10000);
	if (ret)
		writel(BIT(pll->data->pll_en_bit),
		       pll->base_addr + PLL_EN_CLR);

	return ret;
}

static void mt6899_pll_unprepare(struct clk_hw *hw)
{
	struct mtk_clk_pll *pll = to_mtk_clk_pll(hw);

	writel(BIT(pll->data->pll_en_bit), pll->base_addr + PLL_EN_CLR);
}

static const struct clk_ops mt6899_pll_ops = {
	.is_prepared = mt6899_pll_is_prepared,
	.prepare = mt6899_pll_prepare,
	.unprepare = mt6899_pll_unprepare,
	.recalc_rate = mtk_pll_recalc_rate,
	.determine_rate = mtk_pll_determine_rate,
	.set_rate = mtk_pll_set_rate,
};

struct mt6899_hwv_pll {
	struct mtk_clk_pll pll;
	struct regmap *hwv_regmap;
};

static struct mt6899_hwv_pll *to_mt6899_hwv_pll(struct clk_hw *hw)
{
	return container_of(to_mtk_clk_pll(hw), struct mt6899_hwv_pll, pll);
}

/*
 * Withdraw this PLL's CG_9 vote. unprepare() cannot return an
 * error, so a failed CLR write must not be silent: the clk core
 * refcount drops to zero while the hardware vote stays asserted
 * (PLL voted on, is_prepared() still true), and no later
 * unprepare() will ever retry it. Retry once, then warn so the
 * leaked vote is visible instead of masquerading as off. Only
 * the write is checked here: DONE is the aggregated vote status
 * and may legitimately stay set for another voter (firmware),
 * so a DONE poll timeout alone is not a leak.
 */
static void mt6899_hwv_vote_clr(struct mt6899_hwv_pll *hwv)
{
	int ret;

	ret = regmap_write(hwv->hwv_regmap, HWV_CG_9_CLR,
			   BIT(hwv->pll.data->pll_en_bit));
	if (ret)
		ret = regmap_write(hwv->hwv_regmap, HWV_CG_9_CLR,
				   BIT(hwv->pll.data->pll_en_bit));
	if (ret)
		dev_warn(hwv->pll.dev,
			 "%s: CG_9 vote CLR failed (%d), vote may leak\n",
			 hwv->pll.data->name, ret);
}

static int mt6899_hwv_pll_is_prepared(struct clk_hw *hw)
{
	struct mt6899_hwv_pll *hwv = to_mt6899_hwv_pll(hw);
	unsigned int val;

	if (regmap_read(hwv->hwv_regmap, HWV_CG_9_DONE, &val))
		return 0;

	return !!(val & BIT(hwv->pll.data->pll_en_bit));
}

static int mt6899_hwv_pll_prepare(struct clk_hw *hw)
{
	struct mt6899_hwv_pll *hwv = to_mt6899_hwv_pll(hw);
	unsigned int val;
	int ret;

	ret = regmap_write(hwv->hwv_regmap, HWV_CG_9_SET,
			   BIT(hwv->pll.data->pll_en_bit));
	if (ret)
		return ret;

	ret = regmap_read_poll_timeout(hwv->hwv_regmap, HWV_CG_9_DONE,
				       val,
				       val & BIT(hwv->pll.data->pll_en_bit),
				       10, 10000);
	if (ret) {
		/*
		 * Fail-closed: withdraw the vote on timeout/error.
		 * clk core does not call unprepare() after a failed
		 * prepare(), so a leftover SET vote would keep the
		 * PLL voted on while the framework thinks it is off.
		 */
		mt6899_hwv_vote_clr(hwv);
	}

	return ret;
}

static void mt6899_hwv_pll_unprepare(struct clk_hw *hw)
{
	struct mt6899_hwv_pll *hwv = to_mt6899_hwv_pll(hw);
	unsigned int val;

	mt6899_hwv_vote_clr(hwv);
	regmap_read_poll_timeout(hwv->hwv_regmap, HWV_CG_9_DONE, val,
				 !(val & BIT(hwv->pll.data->pll_en_bit)),
				 10, 10000);
}

static const struct clk_ops mt6899_hwv_pll_ops = {
	.is_prepared = mt6899_hwv_pll_is_prepared,
	.prepare = mt6899_hwv_pll_prepare,
	.unprepare = mt6899_hwv_pll_unprepare,
	.recalc_rate = mtk_pll_recalc_rate,
	/* no determine/set_rate: CG_9 PLLs are shared with
	 * other masters; the voter arbitrates on/off only,
	 * a direct PCW write would change the rate under
	 * them (same rule as upstream mtk_pll_hwv_ops).
	 */
};

/* pll_en_bit is the CG_9 HW-voter bit from vendor PLL_HWV_SETCLR */
static const struct mtk_pll_data apmixed_hwv_plls[] = {
	{
		.id = CLK_APMIXED_MAINPLL,
		.name = "mainpll",
		.reg = MAINPLL_CON0,
		.flags = PLL_AO,
		.fmax = MT6899_PLL_FMAX,
		.fmin = MT6899_PLL_FMIN,
		.pd_reg = MAINPLL_CON1,
		.pd_shift = 24,
		.pcw_reg = MAINPLL_CON1,
		.pcw_shift = 0,
		.pcwbits = 22,
		.pcwibits = MT6899_INTEGER_BITS,
		.pll_en_bit = 8,
		.ops = &mt6899_hwv_pll_ops,
	},
	{
		.id = CLK_APMIXED_UNIVPLL,
		.name = "univpll",
		.reg = UNIVPLL_CON0,
		.flags = 0,
		.fmax = MT6899_PLL_FMAX,
		.fmin = MT6899_PLL_FMIN,
		.pd_reg = UNIVPLL_CON1,
		.pd_shift = 24,
		.pcw_reg = UNIVPLL_CON1,
		.pcw_shift = 0,
		.pcwbits = 22,
		.pcwibits = MT6899_INTEGER_BITS,
		.pll_en_bit = 3,
		.ops = &mt6899_hwv_pll_ops,
	},
	{
		.id = CLK_APMIXED_MMPLL,
		.name = "mmpll",
		.reg = MMPLL_CON0,
		.flags = 0,
		.fmax = MT6899_PLL_FMAX,
		.fmin = MT6899_PLL_FMIN,
		.pd_reg = MMPLL_CON1,
		.pd_shift = 24,
		.pcw_reg = MMPLL_CON1,
		.pcw_shift = 0,
		.pcwbits = 22,
		.pcwibits = MT6899_INTEGER_BITS,
		.pll_en_bit = 7,
		.ops = &mt6899_hwv_pll_ops,
	},
	{
		.id = CLK_APMIXED_IMGPLL,
		.name = "imgpll",
		.reg = IMGPLL_CON0,
		.flags = 0,
		.fmax = MT6899_PLL_FMAX,
		.fmin = MT6899_PLL_FMIN,
		.pd_reg = IMGPLL_CON1,
		.pd_shift = 24,
		.pcw_reg = IMGPLL_CON1,
		.pcw_shift = 0,
		.pcwbits = 22,
		.pcwibits = MT6899_INTEGER_BITS,
		.pll_en_bit = 10,
		.ops = &mt6899_hwv_pll_ops,
	},
	{
		.id = CLK_APMIXED_TVDPLL,
		.name = "tvdpll",
		.reg = TVDPLL_CON0,
		.flags = 0,
		.fmax = MT6899_PLL_FMAX,
		.fmin = MT6899_PLL_FMIN,
		.pd_reg = TVDPLL_CON1,
		.pd_shift = 24,
		.pcw_reg = TVDPLL_CON1,
		.pcw_shift = 0,
		.pcwbits = 22,
		.pcwibits = MT6899_INTEGER_BITS,
		.pll_en_bit = 4,
		.ops = &mt6899_hwv_pll_ops,
	},
};

#define PLL_SETCLR_MT6899(_id, _name, _reg, _en_bit, _flags, _pd_reg,	\
			  _tuner_reg, _tuner_en_reg, _tuner_en_bit, _pcw_reg, _pcwbits) { \
	.id = _id,							\
	.name = _name,							\
	.reg = _reg,							\
	.flags = _flags,						\
	.fmax = MT6899_PLL_FMAX,					\
	.fmin = MT6899_PLL_FMIN,					\
	.pd_reg = _pd_reg,						\
	.pd_shift = 24,							\
	.tuner_reg = _tuner_reg,					\
	.tuner_en_reg = _tuner_en_reg,			\
	.tuner_en_bit = _tuner_en_bit,					\
	.pcw_reg = _pcw_reg,						\
	.pcw_shift = 0,							\
	.pcwbits = _pcwbits,						\
	.pcwibits = MT6899_INTEGER_BITS,				\
	.en_reg = PLL_EN,						\
	.en_set_reg = PLL_EN_SET,					\
	.en_clr_reg = PLL_EN_CLR,					\
	.pll_en_bit = _en_bit,						\
	.ops = &mt6899_pll_ops,						\
}

/* en_bit/pcw from vendor apmixed_plls[] PLL_SETCLR entries */
static const struct mtk_pll_data apmixed_plls[] = {
	PLL_SETCLR_MT6899(CLK_APMIXED_APLL2, "apll2", APLL2_CON0, 0, 0,
			  APLL2_CON1, APLL2_TUNER_CON0, AP_PLL_CON3, 5, APLL2_CON2, 32),
	PLL_SETCLR_MT6899(CLK_APMIXED_APLL1, "apll1", APLL1_CON0, 1, 0,
			  APLL1_CON1, APLL1_TUNER_CON0, AP_PLL_CON3, 0, APLL1_CON2, 32),
	PLL_SETCLR_MT6899(CLK_APMIXED_EMIPLL2, "emipll2", EMIPLL2_CON0, 2,
			  PLL_AO, EMIPLL2_CON1, 0, 0, 0, EMIPLL2_CON1, 22),
	PLL_SETCLR_MT6899(CLK_APMIXED_MSDCPLL, "msdcpll", MSDCPLL_CON0, 5,
			  0, MSDCPLL_CON1, 0, 0, 0, MSDCPLL_CON1, 22),
	PLL_SETCLR_MT6899(CLK_APMIXED_EMIPLL, "emipll", EMIPLL_CON0, 9,
			  PLL_AO, EMIPLL_CON1, 0, 0, 0, EMIPLL_CON1, 22),
	PLL_SETCLR_MT6899(CLK_APMIXED_ADSPPLL, "adsppll", ADSPPLL_CON0, 14,
			  0, ADSPPLL_CON1, 0, 0, 0, ADSPPLL_CON1, 22),
};

struct mt6899_apmixed_data {
	struct clk_hw_onecell_data *clk_data;
	void __iomem *hwv_base;
	struct mt6899_hwv_pll *hwv_plls[ARRAY_SIZE(apmixed_hwv_plls)];
};

static void mt6899_unregister_hwv_plls(struct mt6899_apmixed_data *data)
{
	int i;

	for (i = ARRAY_SIZE(apmixed_hwv_plls) - 1; i >= 0; i--) {
		if (!data->hwv_plls[i])
			continue;
		clk_hw_unregister(&data->hwv_plls[i]->pll.hw);
		data->clk_data->hws[apmixed_hwv_plls[i].id] =
			ERR_PTR(-ENOENT);
		kfree(data->hwv_plls[i]);
		data->hwv_plls[i] = NULL;
	}
	/*
	 * The HWV mapping is separate from the one
	 * mtk_clk_register_plls() makes (and unmaps in
	 * mtk_clk_unregister_plls()/its error path), so it
	 * must be released here, after every HWV clock is
	 * unregistered: otherwise each failed/deferred
	 * probe retry and each remove leaks one iomap.
	 * NULL it so a second call cannot double-iounmap.
	 */
	if (data->hwv_base) {
		iounmap(data->hwv_base);
		data->hwv_base = NULL;
	}
}

static int mt6899_register_hwv_plls(struct platform_device *pdev,
				    struct mt6899_apmixed_data *data,
				    struct regmap *hwv_regmap)
{
	struct clk_hw *hw;
	int i, r;

	data->hwv_base = of_iomap(pdev->dev.of_node, 0);
	if (!data->hwv_base)
		return -EINVAL;

	for (i = 0; i < ARRAY_SIZE(apmixed_hwv_plls); i++) {
		data->hwv_plls[i] = kzalloc_obj(*data->hwv_plls[i]);
		if (!data->hwv_plls[i]) {
			r = -ENOMEM;
			goto err;
		}
		data->hwv_plls[i]->pll.dev = &pdev->dev;
		data->hwv_plls[i]->hwv_regmap = hwv_regmap;

		hw = mtk_clk_register_pll_ops(&data->hwv_plls[i]->pll,
					      &apmixed_hwv_plls[i],
					      data->hwv_base,
					      &mt6899_hwv_pll_ops);
		if (IS_ERR(hw)) {
			r = PTR_ERR(hw);
			kfree(data->hwv_plls[i]);
			data->hwv_plls[i] = NULL;
			goto err;
		}
		data->clk_data->hws[apmixed_hwv_plls[i].id] = hw;
	}

	return 0;

err:
	mt6899_unregister_hwv_plls(data);
	return r;
}

static int clk_mt6899_apmixed_probe(struct platform_device *pdev)
{
	struct mt6899_apmixed_data *data;
	struct regmap *hwv_regmap;
	int r;

	data = kzalloc_obj(*data);
	if (!data)
		return -ENOMEM;

	data->clk_data = mtk_alloc_clk_data(CLK_APMIXED_NR_CLK);
	if (!data->clk_data) {
		r = -ENOMEM;
		goto free_data;
	}

	/*
	 * Resolve the HW voter before registering anything: a deferred
	 * or broken hw_ccf regmap must defer/fail the whole probe with
	 * zero clocks registered, not after the plain PLLs are already
	 * visible in the clk framework by name.
	 */
	hwv_regmap = mtk_clk_get_hwv_regmap(pdev->dev.of_node);
	if (IS_ERR(hwv_regmap)) {
		r = dev_err_probe(&pdev->dev, PTR_ERR(hwv_regmap),
				  "cannot find hardware voter regmap\n");
		goto free_clk_data;
	}

	r = mtk_clk_register_plls(&pdev->dev, apmixed_plls,
				  ARRAY_SIZE(apmixed_plls), data->clk_data);
	if (r)
		goto free_clk_data;
	if (hwv_regmap) {
		r = mt6899_register_hwv_plls(pdev, data, hwv_regmap);
		if (r)
			goto unregister_plls;
	} else {
		dev_warn(&pdev->dev,
			 "no hardware-voter: HW-voter PLLs unregistered\n");
	}

	r = of_clk_add_hw_provider(pdev->dev.of_node,
				   of_clk_hw_onecell_get, data->clk_data);
	if (r)
		goto unregister_hwv;

	platform_set_drvdata(pdev, data);

	return 0;

unregister_hwv:
	mt6899_unregister_hwv_plls(data);
unregister_plls:
	mtk_clk_unregister_plls(apmixed_plls, ARRAY_SIZE(apmixed_plls),
				data->clk_data);
free_clk_data:
	mtk_free_clk_data(data->clk_data);
free_data:
	kfree(data);

	return r;
}

static void clk_mt6899_apmixed_remove(struct platform_device *pdev)
{
	struct mt6899_apmixed_data *data = platform_get_drvdata(pdev);

	of_clk_del_provider(pdev->dev.of_node);
	mt6899_unregister_hwv_plls(data);
	mtk_clk_unregister_plls(apmixed_plls, ARRAY_SIZE(apmixed_plls),
				data->clk_data);
	mtk_free_clk_data(data->clk_data);
	kfree(data);
}

static const struct of_device_id of_match_clk_mt6899_apmixed[] = {
	{ .compatible = "mediatek,mt6899-apmixedsys" },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, of_match_clk_mt6899_apmixed);

static struct platform_driver clk_mt6899_apmixed_drv = {
	.probe = clk_mt6899_apmixed_probe,
	.remove = clk_mt6899_apmixed_remove,
	.driver = {
		.name = "clk-mt6899-apmixedsys",
		.of_match_table = of_match_clk_mt6899_apmixed,
	},
};
module_platform_driver(clk_mt6899_apmixed_drv);

MODULE_DESCRIPTION("MediaTek MT6899 apmixedsys clocks driver");
MODULE_LICENSE("GPL");
