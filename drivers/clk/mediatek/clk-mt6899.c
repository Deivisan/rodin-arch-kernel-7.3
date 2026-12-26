// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 topckgen clock driver - Linux 7.3 rodin.
 *
 * NAO-FLASHABLE, HW=0: the DTS node ships status="disabled" and
 * probe defers fail-closed (see below), so nothing here probes
 * on the rodin. Mux offsets/fields/parent lists are
 * vendor-verbatim from kernel_device_modules-6.6
 * drivers/clk/mediatek/clk-mt6899.c (topckgen @ 0x10000000,
 * compatible "mediatek,mt6899-topckgen"), as already carried by
 * the consolidado skeleton this staging advances.
 *
 * Parents: 14 of the 17 unique mux parents are now described
 * as fixed-factor dividers. The (name, parent, mult, div)
 * tuples are the vendor top_divs[] entries transcribed in
 * patches/rodin/0026 (tck_26m_mx9_ck) and 0057 (mainpll_*,
 * univpll_*) of the consolidado repo, whose commit messages
 * cite the vendor clk-mt6899.c (oppo-mt6899-kdm corpus); no
 * factor or rate is derived from a clock name here. Roots:
 * clk26m is the fixed-clock in mt6899.dtsi; mainpll/univpll
 * are the HW-voter PLLs of clk-mt6899-apmixedsys.c, which
 * register only with a mediatek,hardware-voter phandle.
 * Factor ids are derived (113 + top_divs[] index, patch 0026),
 * anchored by the measured CLK_TOP_MAINPLL_D4=115,
 * CLK_TOP_MAINPLL_D4_D2=116 and CLK_TOP_UNIVPLL_D6=140; they
 * are marked derived in mt6899-clk.h, not vendor-verbatim.
 *
 * Still missing, deliberately not registered:
 *  - osc_d4, osc_d8, osc_d20: vendor top_divs[] parents them
 *    on "ulposc", but no ulposc fixed-clock node or frequency
 *    exists in this tree (patch 0057's comment claims a
 *    520 MHz vendor-DTS clock; that node is not in hand, so
 *    the rate is not invented here). Registering the osc_*
 *    factors now would publish orphans reporting rate 0.
 *  - spi0_b_sel (CLK_TOP_SPI0_BCLK_SEL=27): vendor
 *    MUX_MULT_HWV gate (hw_ccf CG_3, patches 0026/0057), not
 *    a plain mux. The skeleton described it as a plain mux;
 *    exposing it ungated would be fail-open, so id 27 stays
 *    a hole until the HW-voter mux ops are wired with a
 *    mediatek,hardware-voter phandle on this node. Its
 *    vendor parents, for that lane: tck_26m_mx9_ck,
 *    univpll_d6_d4, univpll_d5_d4, mainpll_d4_d4,
 *    univpll_d4_d4, mainpll_d6_d2, univpll_192m_ck,
 *    univpll_d6_d2 (CLK_CFG_6 shift 24 width 3, update
 *    shift 27).
 *
 * Probe therefore still defers: axi_sel/peri_faxi_sel keep
 * osc_* parents, so registering the muxes today would
 * publish selectable orphan parents. Flip checklist for the
 * lane that removes the guard, all measured, none guessed:
 *  1. ulposc fixed-clock node with vendor-verbatim frequency
 *     plus the three osc_* FACTOR entries (ids 182/185/187,
 *     derived as above);
 *  2. apmixedsys + hw_ccf nodes enabled together so the
 *     mainpll/univpll roots actually register;
 *  3. spi0_b_sel either HW-voter-gated or left as a hole;
 *  4. this node flipped from disabled only with Deivison OK.
 */
#include <linux/clk-provider.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/spinlock.h>

#include <dt-bindings/clock/mt6899-clk.h>

#include "clk-mtk.h"
#include "clk-mux.h"

#define CLK_CFG_UPDATE		0x0004
#define CLK_CFG_0		0x0010
#define CLK_CFG_0_SET		0x0014
#define CLK_CFG_0_CLR		0x0018
#define CLK_CFG_6		0x0070
#define CLK_CFG_6_SET		0x0074
#define CLK_CFG_6_CLR		0x0078

#define TOP_MUX_AXI_SHIFT	0
#define TOP_MUX_PERI_FAXI_SHIFT	1
#define TOP_MUX_UART_SHIFT	26

static DEFINE_SPINLOCK(mt6899_top_lock);

/*
 * Vendor top_divs[] subset covering every mux parent whose
 * root is described in this tree. osc_d4/d8/d20 are absent
 * on purpose: their ulposc root has no verified frequency
 * here (see file header), so they stay unregistered holes
 * and probe defers instead of publishing rate-0 orphans.
 */
static const struct mtk_fixed_factor top_divs[] = {
	FACTOR(CLK_TOP_TCK_26M_MX9, "tck_26m_mx9_ck", "clk26m", 1, 1),
	FACTOR(CLK_TOP_MAINPLL_D4_D4, "mainpll_d4_d4", "mainpll", 1, 16),
	FACTOR(CLK_TOP_MAINPLL_D5_D4, "mainpll_d5_d4", "mainpll", 1, 20),
	FACTOR(CLK_TOP_MAINPLL_D5_D8, "mainpll_d5_d8", "mainpll", 1, 40),
	FACTOR(CLK_TOP_MAINPLL_D6_D2, "mainpll_d6_d2", "mainpll", 1, 12),
	FACTOR(CLK_TOP_MAINPLL_D7_D2, "mainpll_d7_d2", "mainpll", 1, 14),
	FACTOR(CLK_TOP_MAINPLL_D7_D4, "mainpll_d7_d4", "mainpll", 1, 28),
	FACTOR(CLK_TOP_MAINPLL_D7_D8, "mainpll_d7_d8", "mainpll", 1, 56),
	FACTOR(CLK_TOP_UNIVPLL_D4_D4, "univpll_d4_d4", "univpll", 1, 16),
	FACTOR(CLK_TOP_UNIVPLL_D5_D4, "univpll_d5_d4", "univpll", 1, 20),
	FACTOR(CLK_TOP_UNIVPLL_D6_D2, "univpll_d6_d2", "univpll", 1, 12),
	FACTOR(CLK_TOP_UNIVPLL_D6_D4, "univpll_d6_d4", "univpll", 1, 24),
	FACTOR(CLK_TOP_UNIVPLL_D6_D8, "univpll_d6_d8", "univpll", 1, 48),
	FACTOR(CLK_TOP_UNIVPLL_192M, "univpll_192m_ck", "univpll", 1, 13),
};

static const char * const axi_parents[] = {
	"tck_26m_mx9_ck",
	"osc_d20",
	"osc_d8",
	"osc_d4",
	"mainpll_d4_d4",
	"mainpll_d7_d2",
};

static const char * const peri_faxi_parents[] = {
	"tck_26m_mx9_ck",
	"mainpll_d7_d8",
	"mainpll_d5_d8",
	"osc_d8",
	"mainpll_d7_d4",
	"mainpll_d5_d4",
	"mainpll_d4_d4",
	"mainpll_d7_d2",
};

static const char * const uart_parents[] = {
	"tck_26m_mx9_ck",
	"univpll_d6_d8",
	"univpll_d6_d4",
	"univpll_d6_d2",
};

/*
 * spi0_b_sel (id 27) is absent on purpose: it is a vendor
 * HW-voter mux gate, not a plain mux (see file header).
 */
static const struct mtk_mux top_muxes[] = {
	/* CLK_CFG_0 */
	MUX_CLR_SET_UPD(CLK_TOP_AXI_SEL, "axi_sel", axi_parents,
			CLK_CFG_0, CLK_CFG_0_SET, CLK_CFG_0_CLR,
			0, 3, CLK_CFG_UPDATE, TOP_MUX_AXI_SHIFT),
	MUX_CLR_SET_UPD(CLK_TOP_P_FAXI_SEL, "peri_faxi_sel", peri_faxi_parents,
			CLK_CFG_0, CLK_CFG_0_SET, CLK_CFG_0_CLR,
			8, 3, CLK_CFG_UPDATE, TOP_MUX_PERI_FAXI_SHIFT),
	/* CLK_CFG_6 */
	MUX_CLR_SET_UPD(CLK_TOP_UART_SEL, "uart_sel", uart_parents,
			CLK_CFG_6, CLK_CFG_6_SET, CLK_CFG_6_CLR,
			16, 2, CLK_CFG_UPDATE, TOP_MUX_UART_SHIFT),
};

/*
 * Flip to true only in the lane that registers the osc_*
 * parents from a verified ulposc root and enables the
 * apmixedsys HW-voter roots, with measured rates. Until
 * then probe defers instead of publishing orphan muxes.
 */
static bool mt6899_top_parents_registered(void)
{
	return false;
}

static int clk_mt6899_top_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct clk_hw_onecell_data *clk_data;
	int r;

	/*
	 * Fail-closed: osc_d4/d8/d20 have no verified ulposc
	 * root in this tree and the mainpll/univpll roots only
	 * register with the apmixedsys hardware voter (see
	 * file header). There is no exported clk lookup by
	 * name to test parents at runtime, and the DTS
	 * status="disabled" alone does not stop a future
	 * status flip from publishing orphan muxes with
	 * rate 0. Defer until the flip checklist in the file
	 * header is done and measured; removing this guard is
	 * part of that lane, together with enabling the node.
	 */
	if (!mt6899_top_parents_registered())
		return dev_err_probe(dev, -EPROBE_DEFER,
				     "topckgen parents unregistered: osc_*/ulposc unverified\n");

	clk_data = mtk_alloc_clk_data(CLK_TOP_NR_CLK);
	if (!clk_data)
		return -ENOMEM;

	r = mtk_clk_register_factors(top_divs, ARRAY_SIZE(top_divs),
				     clk_data);
	if (r)
		goto free_clk_data;

	r = mtk_clk_register_muxes(dev, top_muxes, ARRAY_SIZE(top_muxes),
				   dev->of_node, &mt6899_top_lock,
				   clk_data);
	if (r)
		goto unregister_factors;

	r = of_clk_add_hw_provider(dev->of_node, of_clk_hw_onecell_get,
				   clk_data);
	if (r)
		goto unregister_muxes;

	platform_set_drvdata(pdev, clk_data);

	return 0;

unregister_muxes:
	mtk_clk_unregister_muxes(top_muxes, ARRAY_SIZE(top_muxes), clk_data);
unregister_factors:
	mtk_clk_unregister_factors(top_divs, ARRAY_SIZE(top_divs), clk_data);
free_clk_data:
	mtk_free_clk_data(clk_data);

	return r;
}

static void clk_mt6899_top_remove(struct platform_device *pdev)
{
	struct clk_hw_onecell_data *clk_data = platform_get_drvdata(pdev);

	of_clk_del_provider(pdev->dev.of_node);
	mtk_clk_unregister_muxes(top_muxes, ARRAY_SIZE(top_muxes), clk_data);
	mtk_clk_unregister_factors(top_divs, ARRAY_SIZE(top_divs), clk_data);
	mtk_free_clk_data(clk_data);
}

static const struct of_device_id of_match_clk_mt6899[] = {
	{ .compatible = "mediatek,mt6899-topckgen" },
	{ }
};
MODULE_DEVICE_TABLE(of, of_match_clk_mt6899);

static struct platform_driver clk_mt6899_drv = {
	.probe = clk_mt6899_top_probe,
	.remove = clk_mt6899_top_remove,
	.driver = {
		.name = "clk-mt6899",
		.of_match_table = of_match_clk_mt6899,
	},
};
module_platform_driver(clk_mt6899_drv);

MODULE_DESCRIPTION("MediaTek MT6899 topckgen clock driver");
MODULE_LICENSE("GPL");
