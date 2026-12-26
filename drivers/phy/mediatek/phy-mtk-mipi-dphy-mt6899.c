// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 MIPI TX D-PHY skeleton -- rodin Linux 7.3.
 *
 * NAO-FLASHABLE, fail-closed by design:
 *  - both DTS instances stay status="disabled", so probe
 *    normally never runs;
 *  - if flipped to "okay" early, probe validates the vendor
 *    contract (known base, 0x1000 reg block, clk26m parent,
 *    dispsys-sel-offset pair) and then still refuses with
 *    -ENODEV: the MT6989-family PLL prepare sequence, the N4
 *    data-rate/SSC programming and the dispsys select path
 *    (blocked series 0121) are not ported yet.  Powering a
 *    D-PHY PLL from guessed register writes is exactly how a
 *    panel gets hurt, so no register is ever written here,
 *    no clock is enabled and no phy/clk provider is registered.
 *
 * The phy_ops below exist so the real port has the upstream
 * shape ready (init/power_on/configure validate, then refuse);
 * they are unreachable while probe refuses.
 */

#include <linux/clk.h>
#include <linux/err.h>
#include <linux/ioport.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/phy/phy.h>
#include <linux/platform_device.h>

#include "phy-mtk-mipi-dphy-mt6899.h"
#include "phy-mtk-mipi-tx-pll-mt6899.h"

const struct mt6899_mipi_tx_data mt6899_mipi_tx_data = {
	.phy_type = MT6899_MIPI_TX_DPHY,
	.reg_size = MT6899_MIPI_TX_REG_SIZE,
	.data_lanes = MT6899_MIPI_TX_DATA_LANES,
	.dispsys_sel_offset = {
		MT6899_MIPI_TX_DISPSYS_SEL0,
		MT6899_MIPI_TX_DISPSYS_SEL1,
	},
	.pll_mt6989_family = true,
	.data_rate_n4 = true,
	.ssc_state = MT6899_MIPI_SSC_NOT_PORTED_OFF,
	.impedance_state = MT6899_MIPI_IMPEDANCE_NOT_PORTED,
	.impedance_refill_required = true,
	.cphy = false,
};
EXPORT_SYMBOL_GPL(mt6899_mipi_tx_data);

struct mt6899_mipi_tx {
	struct device *dev;
	const struct mt6899_mipi_tx_data *data;
	struct clk *ref_clk;	/* vendor clocks = <&clk26m> */
	phys_addr_t base;
};

static int mt6899_mipi_tx_validate_base(struct device *dev,
					phys_addr_t base)
{
	if (base == MT6899_MIPI_TX0_BASE || base == MT6899_MIPI_TX1_BASE)
		return 0;

	dev_err(dev, "unknown mipi-tx base %pa, refusing\n", &base);
	return -EINVAL;
}

static int mt6899_mipi_tx_validate_sel_offset(struct device *dev,
					      const struct mt6899_mipi_tx_data *data)
{
	u32 sel[2];
	int ret;

	ret = of_property_read_u32_array(dev->of_node,
					 "dispsys-sel-offset", sel, 2);
	if (ret) {
		dev_err(dev, "missing dispsys-sel-offset: %d\n", ret);
		return ret;
	}
	if (sel[0] != data->dispsys_sel_offset[0] ||
	    sel[1] != data->dispsys_sel_offset[1]) {
		dev_err(dev, "dispsys-sel-offset <%#x %#x> != vendor <%#x %#x>\n",
			sel[0], sel[1], data->dispsys_sel_offset[0],
			data->dispsys_sel_offset[1]);
		return -EINVAL;
	}
	return 0;
}

/*
 * Fail-closed policy gate: unknown SSC/impedance state, or a
 * data table claiming refill is not required while the MT6897
 * sequence is unported, refuses.  Known state still ends in
 * -ENODEV below; this only stops silent drift.
 */
static int mt6899_mipi_tx_validate_policy(struct device *dev,
					  const struct mt6899_mipi_tx_data *data)
{
	if (data->ssc_state != MT6899_MIPI_SSC_NOT_PORTED_OFF) {
		dev_err(dev, "SSC state %d not ported/known, refusing\n",
			data->ssc_state);
		return -ENODEV;
	}
	if (data->impedance_state != MT6899_MIPI_IMPEDANCE_NOT_PORTED ||
	    !data->impedance_refill_required) {
		dev_err(dev, "impedance state %d/refill %d inconsistent, refusing\n",
			data->impedance_state,
			data->impedance_refill_required);
		return -ENODEV;
	}
	return 0;
}

/* Unreachable while probe refuses; kept fail-closed for the port. */
static int mt6899_mipi_tx_phy_init(struct phy *phy)
{
	dev_err(&phy->dev,
		"MT6899 D-PHY skeleton: PLL sequence not ported (NAO-FLASHABLE)\n");
	return -ENODEV;
}

static int mt6899_mipi_tx_phy_power_on(struct phy *phy)
{
	return mt6899_mipi_tx_phy_init(phy);
}

static int mt6899_mipi_tx_phy_configure(struct phy *phy,
					union phy_configure_opts *opts)
{
	struct phy_configure_opts_mipi_dphy *cfg = &opts->mipi_dphy;
	u32 rate_mbps, txdiv, posdiv;

	if (!cfg->lanes || cfg->lanes > MT6899_MIPI_TX_DATA_LANES)
		return -EINVAL;
	/*
	 * Tie the PLL object to a real caller and reject rates
	 * outside the floor/PCW-encoding ceiling before the
	 * unconditional refusal.  hs_clk_rate is Hz per lane.
	 */
	if (cfg->hs_clk_rate >
	    (unsigned long)MT6899_MIPI_PLL_MAX_RATE_MBPS * 1000000UL)
		return -EINVAL;
	rate_mbps = (u32)(cfg->hs_clk_rate / 1000000UL);
	if (mt6899_mipi_pll_txdiv(rate_mbps, &txdiv, &posdiv))
		return -EINVAL;
	return mt6899_mipi_tx_phy_init(phy);
}

static const struct phy_ops __maybe_unused mt6899_mipi_tx_phy_ops = {
	.init = mt6899_mipi_tx_phy_init,
	.power_on = mt6899_mipi_tx_phy_power_on,
	.configure = mt6899_mipi_tx_phy_configure,
	.owner = THIS_MODULE,
};

static int mt6899_mipi_tx_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct mt6899_mipi_tx *tx;
	struct resource *res;
	int ret;

	tx = devm_kzalloc(dev, sizeof(*tx), GFP_KERNEL);
	if (!tx)
		return -ENOMEM;
	tx->dev = dev;
	tx->data = of_device_get_match_data(dev);
	if (!tx->data || tx->data->cphy ||
	    tx->data->phy_type != MT6899_MIPI_TX_DPHY)
		return -ENODEV;

	res = platform_get_resource(pdev, IORESOURCE_MEM, 0);
	if (!res || resource_size(res) != tx->data->reg_size) {
		dev_err(dev, "reg must be the vendor 0x%x-byte block\n",
			tx->data->reg_size);
		return -EINVAL;
	}
	tx->base = res->start;

	ret = mt6899_mipi_tx_validate_base(dev, tx->base);
	if (ret)
		return ret;

	ret = mt6899_mipi_tx_validate_sel_offset(dev, tx->data);
	if (ret)
		return ret;

	ret = mt6899_mipi_tx_validate_policy(dev, tx->data);
	if (ret)
		return ret;

	/*
	 * Vendor parent is clk26m.  The 7.3 tree has no clk26m
	 * provider for rodin yet, so this lookup deferring/failing
	 * today is the fail-closed behaviour, not a bug to paper
	 * over with an optional clock.
	 */
	tx->ref_clk = devm_clk_get(dev, NULL);
	if (IS_ERR(tx->ref_clk))
		return PTR_ERR(tx->ref_clk);

	/*
	 * Contract checks out, but registering a phy/clk provider
	 * now would let the DSI host attempt modeset against an
	 * unprogrammed PLL.  Refuse until 0121 + the MT6989 PLL
	 * sequence land measured on the deivihome build.
	 */
	dev_err(dev,
		"MT6899 MIPI TX D-PHY skeleton: 0121/PLL not ported, refusing to drive hardware (NAO-FLASHABLE)\n");
	return -ENODEV;
}

static const struct of_device_id mt6899_mipi_tx_of_match[] = {
	{ .compatible = "mediatek,mt6899-mipi-tx",
	  .data = &mt6899_mipi_tx_data },
	{ /* sentinel */ }
};
MODULE_DEVICE_TABLE(of, mt6899_mipi_tx_of_match);

static struct platform_driver mt6899_mipi_tx_driver = {
	.probe = mt6899_mipi_tx_probe,
	.driver = {
		.name = "phy-mtk-mipi-dphy-mt6899",
		.of_match_table = mt6899_mipi_tx_of_match,
	},
};
module_platform_driver(mt6899_mipi_tx_driver);

MODULE_DESCRIPTION("MediaTek MT6899 MIPI TX D-PHY skeleton (rodin, NAO-FLASHABLE)");
MODULE_LICENSE("GPL");
