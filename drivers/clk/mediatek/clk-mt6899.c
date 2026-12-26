// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 topckgen clock driver - Linux 7.3 rodin skeleton.
 *
 * NAO-FLASHABLE, HW=0: the DTS node ships status="disabled", so this
 * driver never probes on the rodin until the apmixedsys PLLs that feed
 * these muxes are ported and measured. Register offsets, mux fields,
 * update shifts and parent lists below are vendor-verbatim from
 * kernel_device_modules-6.6/drivers/clk/mediatek/clk-mt6899.c
 * (topckgen @ 0x10000000, compatible "mediatek,mt6899-topckgen").
 * Only muxes whose parent tables were read from that source are
 * described; the remaining CLK_TOP_* ids stay unregistered
 * (fail-closed) instead of being guessed.
 */
#include <linux/clk-provider.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>

#include <dt-bindings/clock/mt6899-clk.h>

#include "clk-mtk.h"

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
#define TOP_MUX_SPI0_BCLK_SHIFT	27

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

static const char * const spi0_b_parents[] = {
	"tck_26m_mx9_ck",
	"univpll_d6_d4",
	"univpll_d5_d4",
	"mainpll_d4_d4",
	"univpll_d4_d4",
	"mainpll_d6_d2",
	"univpll_192m_ck",
	"univpll_d6_d2",
};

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
	MUX_CLR_SET_UPD(CLK_TOP_SPI0_BCLK_SEL, "spi0_b_sel", spi0_b_parents,
			CLK_CFG_6, CLK_CFG_6_SET, CLK_CFG_6_CLR,
			24, 3, CLK_CFG_UPDATE, TOP_MUX_SPI0_BCLK_SHIFT),
};

static int clk_mt6899_top_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct clk_hw_onecell_data *clk_data;
	void __iomem *base;
	int r;

	base = devm_platform_ioremap_resource(pdev, 0);
	if (IS_ERR(base))
		return PTR_ERR(base);

	clk_data = mtk_alloc_clk_data(CLK_TOP_NR_CLK);
	if (!clk_data)
		return -ENOMEM;

	r = mtk_clk_register_muxes(dev, top_muxes, ARRAY_SIZE(top_muxes),
				   base, &mtk_clk_mux_ops, clk_data);
	if (r)
		goto unregister_muxes;

	r = of_clk_add_hw_provider(dev->of_node, of_clk_hw_onecell_get,
				   clk_data);
	if (r)
		goto unregister_muxes;

	platform_set_drvdata(pdev, clk_data);

	return 0;

unregister_muxes:
	mtk_clk_unregister_muxes(top_muxes, ARRAY_SIZE(top_muxes), clk_data);
	mtk_free_clk_data(clk_data);

	return r;
}

static void clk_mt6899_top_remove(struct platform_device *pdev)
{
	struct clk_hw_onecell_data *clk_data = platform_get_drvdata(pdev);

	of_clk_del_provider(pdev->dev.of_node);
	mtk_clk_unregister_muxes(top_muxes, ARRAY_SIZE(top_muxes), clk_data);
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
