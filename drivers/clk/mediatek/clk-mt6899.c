// SPDX-License-Identifier: GPL-2.0
/*
 * MediaTek MT6899 topckgen clock driver - Linux 7.3 rodin.
 *
 * NAO-FLASHABLE, HW=0: the DTS node ships status="disabled" and
 * probe defers fail-closed (see below), so nothing here probes
 * on the rodin. Mux offsets/fields/parent lists are
 * vendor-verbatim from kernel_device_modules-6.6
 * vendor topckgen clock driver (topckgen @ 0x10000000,
 * compatible "mediatek,mt6899-topckgen"), as already carried by
 * the consolidado skeleton this staging advances.
 *
 * Parents: all 21 unique mux parents are now described as
 * fixed-factor dividers. The (name, parent, mult, div)
 * tuples are the vendor top_divs[] entries transcribed in
 * patches/rodin/0026 (tck_26m_mx9_ck) and 0057 (mainpll_*,
 * univpll_*, osc_*); no factor or rate is derived from a
 * clock name here. Boot-fabric muxes ids 2,3,4,14,15,16,
 * 17,18,20,23,24,25 (ufs/pextp_faxi, bus_aximem, atb, cirq,
 * efuse, mcu_l3gic, mcu_infra, tl, mfg_ref, mfgsc_ref,
 * mfg_eb) are the plain MUX_CLR_SET_UPD entries of
 * patches/rodin/0010 whose parents are all factors above
 * (mainpll_d4_d2/d5_d2/d6/d6_d4 added from 0057); muxes
 * whose parents are not yet factors (mem_sub, emi_*,
 * dsp, ...) stay unregistered holes, never orphan muxes.
 * ufs_faxi/pextp_faxi parent lists are identical to
 * peri_faxi in 0010, so they share peri_faxi_parents;
 * bus_aximem/mcu_infra lists are likewise identical and
 * share bus_aximem_parents; mfg_ref/mfgsc_ref share
 * mfg_ref_parents. Roots: clk26m and ulposc are the
 * fixed-clocks in mt6899.dtsi; mainpll/univpll are the
 * HW-voter PLLs of clk-mt6899-apmixedsys.c, which register
 * only with a mediatek,hardware-voter phandle.
 *
 * ulposc (lane 10, vendor-verbatim, read in
 * kernel_device_modules-6.6 on the build host):
 * arch/arm64/boot/dts/mediatek/mt6899.dts:1724-1728 has
 * "ulposc: ulposc { compatible = "fixed-clock";
 * #clock-cells = <0>; clock-frequency = <520000000>; }"
 * with no clock-output-names, and drivers/clk/mediatek/
 * clk-mt6899.c:569-580 parents osc_d4/d8/d20 on "ulposc"
 * with div 4/8/20. Nominal rates are therefore
 * 130/65/26 MHz by arithmetic only: vendor calibrates
 * ulposc through the SCP (do-ulposc-cali in mt6899.dts),
 * which is not ported or measured here, so the fixed
 * 520 MHz is the vendor nominal value, not a measured
 * rate. Factor ids are vendor-verbatim from
 * include/dt-bindings/clock/mt6899-clk.h (osc_d4=181,
 * osc_d8=184, osc_d20=186; the 182/185/187 derived in
 * patches/rodin/0056 and lane 03 were off by one, as was
 * tck_26m_mx9 177 vs vendor 176 -- both corrected).
 *
 * Still missing, deliberately not registered:
 * spi0..7_b_sel (CLK_TOP_SPI0..7_BCLK_SEL=27..34) are wired
 * below as the vendor MUX_MULT_HWV gates they are (hw_ccf
 * CG_3/CG_4/CG_5, cksta/cksta1 fenc; tuples verbatim from
 * patches/rodin/0057, parents/ids from 0010/0009 -- vendor
 * spi1..7 parent lists are identical to spi0, so they share
 * spi0_b_parents): they register only when the
 * mediatek,hardware-voter phandle resolves in probe,
 * otherwise ids 27..34 stay holes -- never plain muxes.
 * No rate is added: every spi parent is an existing factor.
 * Probe still defers while the parents guard below is closed,
 * so nothing registers today (NAO-FLASHABLE).
 *
 * Probe therefore still defers: the mainpll/univpll roots
 * only register with the apmixedsys hardware voter, and
 * that node (plus hw_ccf) stays disabled with unmeasured
 * PLL rates, so registering the muxes today would publish
 * selectable orphan parents. Flip checklist for the lane
 * that removes the guard, all measured, none guessed:
 *  1. apmixedsys + hw_ccf nodes enabled together so the
 *     mainpll/univpll roots actually register, rates
 *     measured (ulposc/osc_* are described as of lane 10,
 *     nominal vendor rate, SCP calibration unported);
 *  2. spi0..7_b_sel either HW-voter-gated or left as holes;
 *  3. this node flipped from disabled only with Deivison OK.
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
#define CLK_CFG_UPDATE1		0x0008
#define CLK_CFG_0		0x0010
#define CLK_CFG_0_SET		0x0014
#define CLK_CFG_0_CLR		0x0018
#define CLK_CFG_1		0x0020
#define CLK_CFG_1_SET		0x0024
#define CLK_CFG_1_CLR		0x0028
#define CLK_CFG_3		0x0040
#define CLK_CFG_3_SET		0x0044
#define CLK_CFG_3_CLR		0x0048
#define CLK_CFG_4		0x0050
#define CLK_CFG_4_SET		0x0054
#define CLK_CFG_4_CLR		0x0058
#define CLK_CFG_5		0x0060
#define CLK_CFG_5_SET		0x0064
#define CLK_CFG_5_CLR		0x0068
#define CLK_CFG_6		0x0070
#define CLK_CFG_6_SET		0x0074
#define CLK_CFG_6_CLR		0x0078
#define CLK_CFG_7		0x0080
#define CLK_CFG_7_SET		0x0084
#define CLK_CFG_7_CLR		0x0088
#define CLK_CFG_8		0x0090
#define CLK_CFG_8_SET		0x0094
#define CLK_CFG_8_CLR		0x0098

#define TOP_MUX_AXI_SHIFT	0
#define TOP_MUX_PERI_FAXI_SHIFT	1
#define TOP_MUX_UFS_FAXI_SHIFT	2
#define TOP_MUX_PEXTP_FAXI_SHIFT	3
#define TOP_MUX_BUS_AXIMEM_SHIFT	4
#define TOP_MUX_ATB_SHIFT	14
#define TOP_MUX_CIRQ_SHIFT	15
#define TOP_MUX_EFUSE_SHIFT	16
#define TOP_MUX_MCU_L3GIC_SHIFT	17
#define TOP_MUX_MCU_INFRA_SHIFT	18
#define TOP_MUX_TL_SHIFT	20
#define TOP_MUX_MFG_REF_SHIFT	23
#define TOP_MUX_MFGSC_REF_SHIFT	24
#define TOP_MUX_MFG_EB_SHIFT	25
#define TOP_MUX_UART_SHIFT	26
#define TOP_MUX_SPI0_BCLK_SHIFT	27
#define TOP_MUX_SPI1_BCLK_SHIFT	28
#define TOP_MUX_SPI2_BCLK_SHIFT	29
#define TOP_MUX_SPI3_BCLK_SHIFT	30
#define TOP_MUX_SPI4_BCLK_SHIFT	0
#define TOP_MUX_SPI5_BCLK_SHIFT	1
#define TOP_MUX_SPI6_BCLK_SHIFT	2
#define TOP_MUX_SPI7_BCLK_SHIFT	3

/* hw_ccf HW-voter group 3 + topckgen clock status (vendor) */
#define HWV_CG_3_SET		0x0018
#define HWV_CG_3_CLR		0x001c
#define HWV_CG_3_DONE		0x1c0c
#define HWV_CG_4_SET		0x0020
#define HWV_CG_4_CLR		0x0024
#define HWV_CG_4_DONE		0x1c10
#define HWV_CG_5_SET		0x0028
#define HWV_CG_5_CLR		0x002c
#define HWV_CG_5_DONE		0x1c14
#define CKSTA_REG		0x0230
#define CKSTA_REG1		0x0234

static DEFINE_SPINLOCK(mt6899_top_lock);

/*
 * Vendor top_divs[] subset covering every mux parent.
 * osc_d4/d8/d20 parent on the ulposc fixed-clock in
 * mt6899.dtsi (vendor-verbatim 520 MHz nominal, see file
 * header). Probe still defers on the mainpll/univpll
 * HW-voter roots, so nothing registers yet.
 * Table order is canonical (parent grouped, div ascending)
 * and gated by scripts/check-rodin-clk-rate-table.py.
 */
static const struct mtk_fixed_factor top_divs[] = {
	FACTOR(CLK_TOP_TCK_26M_MX9, "tck_26m_mx9_ck", "clk26m", 1, 1),
	FACTOR(CLK_TOP_MAINPLL_D6, "mainpll_d6", "mainpll", 1, 6),
	FACTOR(CLK_TOP_MAINPLL_D4_D2, "mainpll_d4_d2", "mainpll", 1, 8),
	FACTOR(CLK_TOP_MAINPLL_D5_D2, "mainpll_d5_d2", "mainpll", 1, 10),
	FACTOR(CLK_TOP_MAINPLL_D6_D2, "mainpll_d6_d2", "mainpll", 1, 12),
	FACTOR(CLK_TOP_MAINPLL_D7_D2, "mainpll_d7_d2", "mainpll", 1, 14),
	FACTOR(CLK_TOP_MAINPLL_D4_D4, "mainpll_d4_d4", "mainpll", 1, 16),
	FACTOR(CLK_TOP_MAINPLL_D5_D4, "mainpll_d5_d4", "mainpll", 1, 20),
	FACTOR(CLK_TOP_MAINPLL_D6_D4, "mainpll_d6_d4", "mainpll", 1, 24),
	FACTOR(CLK_TOP_MAINPLL_D7_D4, "mainpll_d7_d4", "mainpll", 1, 28),
	FACTOR(CLK_TOP_MAINPLL_D5_D8, "mainpll_d5_d8", "mainpll", 1, 40),
	FACTOR(CLK_TOP_MAINPLL_D7_D8, "mainpll_d7_d8", "mainpll", 1, 56),
	FACTOR(CLK_TOP_UNIVPLL_D6_D2, "univpll_d6_d2", "univpll", 1, 12),
	FACTOR(CLK_TOP_UNIVPLL_192M, "univpll_192m_ck", "univpll", 1, 13),
	FACTOR(CLK_TOP_UNIVPLL_D4_D4, "univpll_d4_d4", "univpll", 1, 16),
	FACTOR(CLK_TOP_UNIVPLL_D5_D4, "univpll_d5_d4", "univpll", 1, 20),
	FACTOR(CLK_TOP_UNIVPLL_D6_D4, "univpll_d6_d4", "univpll", 1, 24),
	FACTOR(CLK_TOP_UNIVPLL_D6_D8, "univpll_d6_d8", "univpll", 1, 48),
	FACTOR(CLK_TOP_OSC_D4, "osc_d4", "ulposc", 1, 4),
	FACTOR(CLK_TOP_OSC_D8, "osc_d8", "ulposc", 1, 8),
	FACTOR(CLK_TOP_OSC_D20, "osc_d20", "ulposc", 1, 20),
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

/* ufs_faxi/pextp_faxi share peri_faxi_parents (0010). */
static const char * const bus_aximem_parents[] = {
	"tck_26m_mx9_ck",
	"osc_d20",
	"osc_d4",
	"mainpll_d7_d2",
	"mainpll_d5_d2",
	"mainpll_d4_d2",
	"mainpll_d6",
};

static const char * const atb_parents[] = {
	"tck_26m_mx9_ck",
	"mainpll_d5_d2",
	"mainpll_d4_d2",
	"mainpll_d6",
};

static const char * const cirq_parents[] = {
	"tck_26m_mx9_ck",
	"osc_d20",
	"mainpll_d7_d4",
};

static const char * const efuse_parents[] = {
	"tck_26m_mx9_ck",
	"osc_d20",
};

static const char * const mcu_l3gic_parents[] = {
	"tck_26m_mx9_ck",
	"osc_d8",
	"mainpll_d4_d4",
	"mainpll_d7_d2",
};

/* mcu_infra shares bus_aximem_parents (0010). */
static const char * const tl_parents[] = {
	"tck_26m_mx9_ck",
	"mainpll_d7_d4",
	"mainpll_d6_d4",
	"mainpll_d4_d4",
};

/* mfgsc_ref shares mfg_ref_parents (0010). */
static const char * const mfg_ref_parents[] = {
	"tck_26m_mx9_ck",
	"mainpll_d7_d2",
};

static const char * const mfg_eb_parents[] = {
	"tck_26m_mx9_ck",
	"mainpll_d7_d2",
	"mainpll_d6_d2",
	"mainpll_d5_d2",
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
	MUX_CLR_SET_UPD(CLK_TOP_U_FAXI_SEL, "ufs_faxi_sel", peri_faxi_parents,
			CLK_CFG_0, CLK_CFG_0_SET,
			CLK_CFG_0_CLR, 16, 3, CLK_CFG_UPDATE,
			TOP_MUX_UFS_FAXI_SHIFT),
	MUX_CLR_SET_UPD(CLK_TOP_PEXTP_FAXI_SEL, "pextp_faxi_sel",
			peri_faxi_parents,
			CLK_CFG_0, CLK_CFG_0_SET,
			CLK_CFG_0_CLR, 24, 3, CLK_CFG_UPDATE,
			TOP_MUX_PEXTP_FAXI_SHIFT),
	/* CLK_CFG_1 */
	MUX_CLR_SET_UPD(CLK_TOP_BUS_AXIMEM_SEL, "bus_aximem_sel",
			bus_aximem_parents,
			CLK_CFG_1, CLK_CFG_1_SET,
			CLK_CFG_1_CLR, 0, 3, CLK_CFG_UPDATE,
			TOP_MUX_BUS_AXIMEM_SHIFT),
	/* CLK_CFG_3 */
	MUX_CLR_SET_UPD(CLK_TOP_ATB_SEL, "atb_sel", atb_parents,
			CLK_CFG_3, CLK_CFG_3_SET, CLK_CFG_3_CLR,
			16, 2, CLK_CFG_UPDATE, TOP_MUX_ATB_SHIFT),
	MUX_CLR_SET_UPD(CLK_TOP_CIRQ_SEL, "cirq_sel", cirq_parents,
			CLK_CFG_3, CLK_CFG_3_SET, CLK_CFG_3_CLR,
			24, 2, CLK_CFG_UPDATE, TOP_MUX_CIRQ_SHIFT),
	/* CLK_CFG_4 */
	MUX_CLR_SET_UPD(CLK_TOP_EFUSE_SEL, "efuse_sel", efuse_parents,
			CLK_CFG_4, CLK_CFG_4_SET,
			CLK_CFG_4_CLR, 0, 1, CLK_CFG_UPDATE,
			TOP_MUX_EFUSE_SHIFT),
	MUX_CLR_SET_UPD(CLK_TOP_MCU_L3GIC_SEL, "mcu_l3gic_sel",
			mcu_l3gic_parents,
			CLK_CFG_4, CLK_CFG_4_SET,
			CLK_CFG_4_CLR, 8, 2, CLK_CFG_UPDATE,
			TOP_MUX_MCU_L3GIC_SHIFT),
	MUX_CLR_SET_UPD(CLK_TOP_MCU_INFRA_SEL, "mcu_infra_sel",
			bus_aximem_parents,
			CLK_CFG_4, CLK_CFG_4_SET,
			CLK_CFG_4_CLR, 16, 3, CLK_CFG_UPDATE,
			TOP_MUX_MCU_INFRA_SHIFT),
	/* CLK_CFG_5 */
	MUX_CLR_SET_UPD(CLK_TOP_TL_SEL, "tl_sel", tl_parents,
			CLK_CFG_5, CLK_CFG_5_SET, CLK_CFG_5_CLR,
			0, 2, CLK_CFG_UPDATE, TOP_MUX_TL_SHIFT),
	MUX_CLR_SET_UPD(CLK_TOP_MFG_REF_SEL, "mfg_ref_sel", mfg_ref_parents,
			CLK_CFG_5, CLK_CFG_5_SET,
			CLK_CFG_5_CLR, 24, 1, CLK_CFG_UPDATE,
			TOP_MUX_MFG_REF_SHIFT),
	/* CLK_CFG_6 */
	MUX_CLR_SET_UPD(CLK_TOP_MFGSC_REF_SEL, "mfgsc_ref_sel", mfg_ref_parents,
			CLK_CFG_6, CLK_CFG_6_SET,
			CLK_CFG_6_CLR, 0, 1, CLK_CFG_UPDATE,
			TOP_MUX_MFGSC_REF_SHIFT),
	MUX_CLR_SET_UPD(CLK_TOP_MFG_EB_SEL, "mfg_eb_sel", mfg_eb_parents,
			CLK_CFG_6, CLK_CFG_6_SET,
			CLK_CFG_6_CLR, 8, 2, CLK_CFG_UPDATE,
			TOP_MUX_MFG_EB_SHIFT),
	MUX_CLR_SET_UPD(CLK_TOP_UART_SEL, "uart_sel", uart_parents,
			CLK_CFG_6, CLK_CFG_6_SET, CLK_CFG_6_CLR,
			16, 2, CLK_CFG_UPDATE, TOP_MUX_UART_SHIFT),
};

/*
 * Vendor MUX_MULT_HWV gate (patch 0057 verbatim): mux field
 * CLK_CFG_6 shift 24 width 3, gate shift 31, update shift
 * 27, votes through hw_ccf CG_3, fenc monitor CKSTA_REG
 * shift 4. Kept in its own array so probe can leave id 27
 * a hole when no hardware-voter phandle is present instead
 * of ever registering it as an ungated plain mux.
 */
static const struct mtk_mux top_hwv_muxes[] = {
	MUX_GATE_HWV_FENC_CLR_SET_UPD(CLK_TOP_SPI0_BCLK_SEL,
				      "spi0_b_sel", spi0_b_parents,
				      CLK_CFG_6, CLK_CFG_6_SET, CLK_CFG_6_CLR,
				      HWV_CG_3_DONE, HWV_CG_3_SET, HWV_CG_3_CLR,
				      24, 3, 31, CLK_CFG_UPDATE,
				      TOP_MUX_SPI0_BCLK_SHIFT, CKSTA_REG, 4),
	MUX_GATE_HWV_FENC_CLR_SET_UPD(CLK_TOP_SPI1_BCLK_SEL,
				      "spi1_b_sel", spi0_b_parents,
				      CLK_CFG_7, CLK_CFG_7_SET, CLK_CFG_7_CLR,
				      HWV_CG_4_DONE, HWV_CG_4_SET, HWV_CG_4_CLR,
				      0, 3, 7, CLK_CFG_UPDATE,
				      TOP_MUX_SPI1_BCLK_SHIFT, CKSTA_REG, 3),
	MUX_GATE_HWV_FENC_CLR_SET_UPD(CLK_TOP_SPI2_BCLK_SEL,
				      "spi2_b_sel", spi0_b_parents,
				      CLK_CFG_7, CLK_CFG_7_SET, CLK_CFG_7_CLR,
				      HWV_CG_4_DONE, HWV_CG_4_SET, HWV_CG_4_CLR,
				      8, 3, 15, CLK_CFG_UPDATE,
				      TOP_MUX_SPI2_BCLK_SHIFT, CKSTA_REG, 2),
	MUX_GATE_HWV_FENC_CLR_SET_UPD(CLK_TOP_SPI3_BCLK_SEL,
				      "spi3_b_sel", spi0_b_parents,
				      CLK_CFG_7, CLK_CFG_7_SET, CLK_CFG_7_CLR,
				      HWV_CG_4_DONE, HWV_CG_4_SET, HWV_CG_4_CLR,
				      16, 3, 23, CLK_CFG_UPDATE,
				      TOP_MUX_SPI3_BCLK_SHIFT, CKSTA_REG, 1),
	MUX_GATE_HWV_FENC_CLR_SET_UPD(CLK_TOP_SPI4_BCLK_SEL,
				      "spi4_b_sel", spi0_b_parents,
				      CLK_CFG_7, CLK_CFG_7_SET, CLK_CFG_7_CLR,
				      HWV_CG_4_DONE, HWV_CG_4_SET, HWV_CG_4_CLR,
				      24, 3, 31, CLK_CFG_UPDATE1,
				      TOP_MUX_SPI4_BCLK_SHIFT, CKSTA_REG1, 31),
	MUX_GATE_HWV_FENC_CLR_SET_UPD(CLK_TOP_SPI5_BCLK_SEL,
				      "spi5_b_sel", spi0_b_parents,
				      CLK_CFG_8, CLK_CFG_8_SET, CLK_CFG_8_CLR,
				      HWV_CG_5_DONE, HWV_CG_5_SET, HWV_CG_5_CLR,
				      0, 3, 7, CLK_CFG_UPDATE1,
				      TOP_MUX_SPI5_BCLK_SHIFT, CKSTA_REG1, 30),
	MUX_GATE_HWV_FENC_CLR_SET_UPD(CLK_TOP_SPI6_BCLK_SEL,
				      "spi6_b_sel", spi0_b_parents,
				      CLK_CFG_8, CLK_CFG_8_SET, CLK_CFG_8_CLR,
				      HWV_CG_5_DONE, HWV_CG_5_SET, HWV_CG_5_CLR,
				      8, 3, 15, CLK_CFG_UPDATE1,
				      TOP_MUX_SPI6_BCLK_SHIFT, CKSTA_REG1, 29),
	MUX_GATE_HWV_FENC_CLR_SET_UPD(CLK_TOP_SPI7_BCLK_SEL,
				      "spi7_b_sel", spi0_b_parents,
				      CLK_CFG_8, CLK_CFG_8_SET, CLK_CFG_8_CLR,
				      HWV_CG_5_DONE, HWV_CG_5_SET, HWV_CG_5_CLR,
				      16, 3, 23, CLK_CFG_UPDATE1,
				      TOP_MUX_SPI7_BCLK_SHIFT, CKSTA_REG1, 28),
};

/*
 * Flip to true only in the lane that enables the
 * apmixedsys HW-voter roots (mainpll/univpll) with
 * measured rates. Until then probe defers instead of
 * publishing orphan muxes. The osc/ulposc parents are
 * described (lane 10) but that alone does not lift this.
 */
static bool mt6899_top_parents_registered(void)
{
	return false;
}

static int clk_mt6899_top_probe(struct platform_device *pdev)
{
	struct device *dev = &pdev->dev;
	struct clk_hw_onecell_data *clk_data;
	struct regmap *hwv_regmap;
	int r;

	/*
	 * Fail-closed: the mainpll/univpll roots only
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
				     "topckgen parents unregistered: mainpll/univpll HW-voter roots disabled\n");

	/*
	 * Resolve the HW voter before registering anything: a
	 * deferred or broken hw_ccf regmap must defer/fail the
	 * whole probe with zero clocks registered (same rule
	 * as apmixedsys CG_9), not after the plain muxes are
	 * already visible by name. No phandle at all returns
	 * NULL and spi0..7_b_sel stay holes below.
	 */
	hwv_regmap = mtk_clk_get_hwv_regmap(dev->of_node);
	if (IS_ERR(hwv_regmap))
		return dev_err_probe(dev, PTR_ERR(hwv_regmap),
				     "cannot find hardware voter regmap\n");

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

	if (hwv_regmap) {
		r = mtk_clk_register_muxes(dev, top_hwv_muxes,
					   ARRAY_SIZE(top_hwv_muxes),
					   dev->of_node,
					   &mt6899_top_lock, clk_data);
		if (r)
			goto unregister_muxes;
	} else {
		dev_warn(dev,
			 "no hardware-voter: spi0..7_b_sel unregistered\n");
	}

	r = of_clk_add_hw_provider(dev->of_node, of_clk_hw_onecell_get,
				   clk_data);
	if (r)
		goto unregister_hwv_muxes;

	platform_set_drvdata(pdev, clk_data);

	return 0;

unregister_hwv_muxes:
	mtk_clk_unregister_muxes(top_hwv_muxes,
				 ARRAY_SIZE(top_hwv_muxes), clk_data);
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
	/* Hole-safe: unregister skips ERR/NULL ids (no voter). */
	mtk_clk_unregister_muxes(top_hwv_muxes,
				 ARRAY_SIZE(top_hwv_muxes), clk_data);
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
