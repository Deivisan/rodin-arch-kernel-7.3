// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 connsys driver-data skeleton -- Linux 7.3 rodin.
 *
 * NAO-FLASHABLE, fail-closed by construction: probe() validates the
 * device-tree description against the vendor data tables below and
 * then refuses to bind with -EOPNOTSUPP.  It never ioremaps a combo
 * register, enables a clock, powers the scpsys CONN domain, requests
 * an IRQ or loads firmware, because none of those providers/paths are
 * ported to 7.3 yet.  Flip this only together with: mt6899 scpsys CONN
 * domain, conn_infra clocks/resets, ANTSEL pinctrl, mt6685-consys and
 * a measured firmware/WMT bring-up -- plus explicit OK from Deivison
 * for any hardware step.
 *
 * Data provenance: see mtk-connsys-mt6899.h.  Tables are cross-checked
 * against mt6899-connsys.dtsi by tests/test_connsys_mt6899.py.
 */

#include <linux/err.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/of.h>
#include <linux/platform_device.h>
#include <linux/types.h>

#include "mtk-connsys-mt6899.h"

static const struct mtk_connsys_reg_window mt6899_connsys_regs[] = {
	[MT6899_CONNSYS_CONN_INFRA_RGU_ON] = { "conn_infra_rgu_on", 0x18000000, 0x480 },
	[MT6899_CONNSYS_INFRACFG_AO] = { "infracfg_ao", 0x10001000, 0xf64 },
	[MT6899_CONNSYS_GPIO] = { "gpio", 0x10005000, 0xa7c },
	[MT6899_CONNSYS_IOCFG_RT] = { "iocfg_rt", 0x11b50000, 0xa04 },
	[MT6899_CONNSYS_CONN_INFRA_CFG_ON] = { "conn_infra_cfg_on", 0x18001000, 0x658 },
	[MT6899_CONNSYS_CONN_WT_SLP_CTL] = { "conn_wt_slp_ctl_reg", 0x18003000, 0x204 },
	[MT6899_CONNSYS_CONN_INFRA_BUS_CR_ON] = { "conn_infra_bus_cr_on", 0x1800e000, 0x124 },
	[MT6899_CONNSYS_CONN_INFRA_CFG] = { "conn_infra_cfg", 0x18011000, 0x138 },
	[MT6899_CONNSYS_CONN_INFRA_CLKGEN_TOP] = { "conn_infra_clkgen_top", 0x18012000, 0x98 },
	[MT6899_CONNSYS_CONN_VON_BUS_BCRM] = { "conn_von_bus_bcrm", 0x18020000, 0x4c },
	[MT6899_CONNSYS_CONN_DBG_CTL] = { "conn_dbg_ctl", 0x18023000, 0x1000 },
	[MT6899_CONNSYS_CONN_INFRA_ON_BUS_BCRM] = { "conn_infra_on_bus_bcrm", 0x1803b000, 0x18 },
	[MT6899_CONNSYS_CONN_THERM_CTL] = { "conn_therm_ctl", 0x18040000, 0x2c },
	[MT6899_CONNSYS_CONN_AFE_CTL] = { "conn_afe_ctl", 0x18041000, 0x164 },
	[MT6899_CONNSYS_CONN_RF_SPI_MST] = { "conn_rf_spi_mst_reg", 0x18042000, 0x324 },
	[MT6899_CONNSYS_CONN_INFRA_BUS_CR] = { "conn_infra_bus_cr", 0x1804b000, 0x414 },
	[MT6899_CONNSYS_CONN_INFRA_OFF_DEBUG_CTRL_AO] = {
		"conn_infra_off_debug_ctrl_ao", 0x1804d000, 0x41c },
	[MT6899_CONNSYS_CONN_INFRA_OFF_BUS_BCRM] = { "conn_infra_off_bus_bcrm", 0x1804f000, 0x148 },
	[MT6899_CONNSYS_CONN_INFRA_SYSRAM_SW_CR] = {
		"conn_infra_sysram_sw_cr", 0x18053800, 0x1000 },
	[MT6899_CONNSYS_CONN_HOST_CSR_TOP] = { "conn_host_csr_top", 0x18060000, 0xbf8 },
	[MT6899_CONNSYS_CONN_SEMAPHORE] = { "conn_semaphore", 0x18070000, 0x8004 },
	[MT6899_CONNSYS_SPM] = { "spm", 0x1c001000, 0xfb0 },
	[MT6899_CONNSYS_TOP_RGU] = { "top_rgu", 0x1c00a000, 0x51c },
	[MT6899_CONNSYS_CCIF_WF2AP_SWIRQ] = { "ccif_wf2ap_swirq", 0x1803c000, 0x34 },
	[MT6899_CONNSYS_CCIF_BGF2AP_SWIRQ] = { "ccif_bgf2ap_swirq", 0x1803e000, 0x34 },
};

static const struct mtk_connsys_fem_id mt6899_connsys_fem_ids[] = {
	{ "nofem", 0, 0 },
	{ "wlan7207h", 2, 4 },
	{ "wlan7207c", 2, 7 },
	{ "qm42195", 3, 1 },
	{ "qm45197", 3, 2 },
	{ "vc536411", 5, 1 },
};

const struct mtk_connsys_soc_data mtk_connsys_mt6899_data = {
	.combo_name = "MT6899(BT/WIFI/GPS combo)",
	.regs = mt6899_connsys_regs,
	.num_regs = ARRAY_SIZE(mt6899_connsys_regs),
	.emi = {
		.emi_size = 0x0c00000,
		.ro_bt_size = 0x2e0000,
		.ro_gps_size = 0x0a0000,
		.ro_wifi_size = 0x300000,
		.ro_size = 0x680000,
		.rw_size = 0x480000,
		.alignment = 0x100000,
		.max_addr = 0x90000000,
		.ppb_offset = 0x0089fff0,
	},
	.wifi_irqs = { 437, 430 },
	.bt_irqs = { 431, 441 },
	.fem_ids = mt6899_connsys_fem_ids,
	.num_fem_ids = ARRAY_SIZE(mt6899_connsys_fem_ids),
};
EXPORT_SYMBOL_GPL(mtk_connsys_mt6899_data);

bool mtk_connsys_mt6899_emi_valid(const struct mtk_connsys_emi_layout *emi)
{
	u64 ro_parts, total;

	if (!emi || !emi->emi_size || !emi->alignment)
		return false;
	/*
	 * Every slice must exist: a zero ro_gps_size used to pass
	 * as long as bt+wifi still summed to ro_size, describing a
	 * combo with no GPS EMI at all.  Same for ro/rw totals.
	 */
	if (!emi->ro_gps_size || !emi->ro_size || !emi->rw_size)
		return false;
	if (emi->emi_size < emi->ro_gps_size)
		return false;
	if (emi->alignment & (emi->alignment - 1))
		return false;
	if (emi->emi_size % emi->alignment)
		return false;
	if (emi->max_addr < emi->emi_size)
		return false;
	if (emi->ppb_offset >= emi->emi_size)
		return false;

	ro_parts = (u64)emi->ro_bt_size + emi->ro_gps_size +
		   emi->ro_wifi_size;
	if (ro_parts != emi->ro_size)
		return false;

	total = (u64)emi->ro_size + emi->rw_size + emi->alignment;
	return total == emi->emi_size;
}
EXPORT_SYMBOL_GPL(mtk_connsys_mt6899_emi_valid);

/* DT property -> driver-data EMI field, all of them. */
struct mtk_connsys_emi_prop {
	const char *prop;
	size_t offset;
};

static const struct mtk_connsys_emi_prop mt6899_emi_props[] = {
	{ "emi-size", offsetof(struct mtk_connsys_emi_layout,
			       emi_size) },
	{ "ro-bt-emi-size", offsetof(struct mtk_connsys_emi_layout,
				     ro_bt_size) },
	{ "ro-gps-emi-size", offsetof(struct mtk_connsys_emi_layout,
				      ro_gps_size) },
	{ "ro-wifi-emi-size", offsetof(struct mtk_connsys_emi_layout,
				       ro_wifi_size) },
	{ "ro-emi-size", offsetof(struct mtk_connsys_emi_layout,
				  ro_size) },
	{ "rw-emi-size", offsetof(struct mtk_connsys_emi_layout,
				  rw_size) },
	{ "emi-alignment", offsetof(struct mtk_connsys_emi_layout,
				    alignment) },
	{ "emi-max-addr", offsetof(struct mtk_connsys_emi_layout,
				   max_addr) },
	{ "ppb-emi-offset", offsetof(struct mtk_connsys_emi_layout,
				     ppb_offset) },
};

static int mtk_connsys_mt6899_validate_dt(struct platform_device *pdev,
					  const struct mtk_connsys_soc_data *data)
{
	struct device *dev = &pdev->dev;
	struct device_node *np = dev->of_node;
	unsigned int i;
	int ret;

	if (!np)
		return -ENODEV;
	if (data->num_regs != MT6899_CONNSYS_REG_COUNT)
		return -EINVAL;
	if (!mtk_connsys_mt6899_emi_valid(&data->emi))
		return -EINVAL;

	/* Every vendor reg window must be described, in order. */
	for (i = 0; i < data->num_regs; i++) {
		struct resource *res = platform_get_resource(pdev,
							    IORESOURCE_MEM, i);

		if (!res)
			return -EINVAL;
		if (res->start != data->regs[i].base ||
		    resource_size(res) != data->regs[i].size) {
			dev_err(dev, "reg %u (%s) mismatch: DT %#llx+%#llx data %#llx+%#llx\n",
				i, data->regs[i].name,
				(unsigned long long)res->start,
				(unsigned long long)resource_size(res),
				(unsigned long long)data->regs[i].base,
				(unsigned long long)data->regs[i].size);
			return -EINVAL;
		}
	}

	/* A 26th window is not vendor data; refuse to guess at it. */
	if (platform_get_resource(pdev, IORESOURCE_MEM, data->num_regs))
		return -EINVAL;

	for (i = 0; i < ARRAY_SIZE(mt6899_emi_props); i++) {
		u32 val, expect;

		expect = *(const u32 *)((const char *)&data->emi +
					mt6899_emi_props[i].offset);
		ret = of_property_read_u32(np, mt6899_emi_props[i].prop, &val);
		if (ret || val != expect) {
			dev_err(dev, "%s mismatch: DT %#x data %#x\n",
				mt6899_emi_props[i].prop, ret ? 0 : val, expect);
			return -EINVAL;
		}
	}

	/*
	 * emi-addr is the vendor placeholder the bootloader/driver
	 * patches with the real carveout.  A nonzero value here means
	 * someone wired an EMI region this skeleton cannot validate;
	 * fail closed instead of silently ignoring it.
	 */
	{
		u32 emi_addr;

		ret = of_property_read_u32(np, "emi-addr", &emi_addr);
		if (ret || emi_addr)
			return -EINVAL;
	}

	return 0;
}

static int mtk_connsys_mt6899_probe(struct platform_device *pdev)
{
	const struct mtk_connsys_soc_data *data;
	int ret;

	data = of_device_get_match_data(&pdev->dev);
	if (!data)
		return -ENODEV;

	ret = mtk_connsys_mt6899_validate_dt(pdev, data);
	if (ret)
		return ret;

	/*
	 * Fail closed: description is consistent, but scpsys CONN power,
	 * conn_infra clocks/resets, ANTSEL pinctrl and firmware loading
	 * are not ported.  Binding here would invite a half-powered
	 * combo; refuse until that path exists and is measured.
	 */
	dev_err(&pdev->dev,
		"%s: DT validated (%u reg windows, EMI %u KiB), power/clock/firmware not ported, refusing to bind\n",
		data->combo_name, data->num_regs, data->emi.emi_size / 1024);
	return -EOPNOTSUPP;
}

static const struct of_device_id mtk_connsys_mt6899_of_match[] = {
	{ .compatible = "mediatek,mt6899-consys",
	  .data = &mtk_connsys_mt6899_data },
	{ }
};
MODULE_DEVICE_TABLE(of, mtk_connsys_mt6899_of_match);

static struct platform_driver mtk_connsys_mt6899_driver = {
	.probe = mtk_connsys_mt6899_probe,
	.driver = {
		.name = "mtk-connsys-mt6899",
		.of_match_table = mtk_connsys_mt6899_of_match,
	},
};
module_platform_driver(mtk_connsys_mt6899_driver);

MODULE_DESCRIPTION("MediaTek MT6899 connsys driver-data skeleton (fail-closed)");
MODULE_LICENSE("GPL");
