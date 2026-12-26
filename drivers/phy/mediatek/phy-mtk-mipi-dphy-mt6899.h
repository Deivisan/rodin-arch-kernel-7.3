/* SPDX-License-Identifier: GPL-2.0 */
/*
 * MediaTek MT6899 MIPI TX D-PHY -- rodin (POCO X7 Pro) Linux 7.3.
 *
 * NAO-FLASHABLE skeleton.  Vendor facts below were read on
 * 2026-12-26 from the kleaf-166-v2 vendor tree on the deivihome:
 *  - mt6899.dts: mipi_tx_config0@11e90000 and
 *    mipi_tx_config1@11ea0000 (the second node name repeats
 *    "config0" in vendor, kept verbatim in the DTS fragment),
 *    compatible "mediatek,mt6899-mipi-tx", reg size 0x1000,
 *    clocks = <&clk26m>, #clock-cells = <0>, #phy-cells = <0>,
 *    clock-output-names "mipi_tx0_pll"/"mipi_tx1_pll",
 *    dispsys-sel-offset = <0x170 0x174>; config1 disabled.
 *  - dsi0@1420a000/dsi1@1420b000 consume it twice: clock "hs"
 *    and phys "dphy", both <&mipi_tx_configN>.
 *  - mediatek_v2/mtk_mipi_tx.c mt6899_mipitx_data: .phy =
 *    MIPITX_DPHY (not C-PHY; a separate -cphy compatible/data
 *    exists and is NOT described for rodin), PLL prepare/
 *    unprepare and PCW from the MT6989 family, data-rate and
 *    SSC from the N4 generation, impedance backup/refill from
 *    MT6897, lane control fields for D0..D3 plus CK and CK1.
 *
 * Upstream drivers/phy/mediatek has phy-mtk-mipi-dsi{,-mt8173,
 * -mt8183,-mt8196}.c but no MT6899/mipi-tx entry (checked in the
 * 7.3 tree on the deivihome, 2026-12-26), and the vendor driver
 * is an 8731-line DRM-side clk_hw+phy hybrid.  This skeleton
 * therefore records the contract faithfully and refuses to
 * power the PHY until the MT6989 PLL sequence, the dispsys
 * select path (series 0121) and the DSI host are ported and
 * measured.  No register is written from this file.
 */
#ifndef _PHY_MTK_MIPI_DPHY_MT6899_H_
#define _PHY_MTK_MIPI_DPHY_MT6899_H_

#include <linux/types.h>

/* Vendor reg blocks (mt6899.dts mipi_tx_config0/1). */
#define MT6899_MIPI_TX0_BASE		0x11e90000U
#define MT6899_MIPI_TX1_BASE		0x11ea0000U
#define MT6899_MIPI_TX_REG_SIZE		0x1000U

/* Vendor dispsys-sel-offset pair, both instances. */
#define MT6899_MIPI_TX_DISPSYS_SEL0	0x170U
#define MT6899_MIPI_TX_DISPSYS_SEL1	0x174U

/* Vendor lane fields exist for D0..D3 (+ CK, CK1): 4 data lanes. */
#define MT6899_MIPI_TX_DATA_LANES	4U

enum mt6899_mipi_tx_phy_type {
	MT6899_MIPI_TX_DPHY = 0,	/* vendor .phy = MIPITX_DPHY */
};

struct mt6899_mipi_tx_data {
	enum mt6899_mipi_tx_phy_type phy_type;
	u32 reg_size;
	u32 data_lanes;
	u32 dispsys_sel_offset[2];
	/* Vendor implementation families, for the real port. */
	bool pll_mt6989_family;		/* prepare/unprepare/PCW */
	bool data_rate_n4;		/* _dsi_get_data_rate_N4 */
	bool ssc_n4;			/* mtk_mipi_tx_ssc_en_N4 */
	bool impedance_mt6897;		/* backup/refill impedance */
	bool cphy;			/* false: rodin is D-PHY */
};

extern const struct mt6899_mipi_tx_data mt6899_mipi_tx_data;

#endif /* _PHY_MTK_MIPI_DPHY_MT6899_H_ */
