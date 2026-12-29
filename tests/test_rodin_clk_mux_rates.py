#!/usr/bin/env python3
"""Fixture+mutantes do gate check-rodin-clk-mux-rates (em memoria).

Fixture = tabelas reais de clk-mt6899.c/main (top_divs, *_parents,
muxes) + fmin/fmax apmixedsys + raizes fixed-clock mt6899.dtsi.
Rodar: python3 tests/test_rodin_clk_mux_rates.py
"""
import importlib.util
import pathlib
import sys

_p = (pathlib.Path(__file__).resolve().parent.parent
      / "scripts/check-rodin-clk-mux-rates.py")
_spec = importlib.util.spec_from_file_location("mux_rates", _p)
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

TOP = """
static const struct mtk_fixed_factor top_divs[] = {
	FACTOR(CLK_TOP_TCK_26M_MX9, "tck_26m_mx9_ck", "clk26m", 1, 1),
	FACTOR(CLK_TOP_MAINPLL_D6, "mainpll_d6", "mainpll", 1, 6),
	FACTOR(CLK_TOP_MAINPLL_D4_D2, "mainpll_d4_d2", "mainpll", 1, 8),
	FACTOR(CLK_TOP_MAINPLL_D5_D2, "mainpll_d5_d2", "mainpll", 1, 10),
	FACTOR(CLK_TOP_MAINPLL_D4_D4, "mainpll_d4_d4", "mainpll", 1, 16),
	FACTOR(CLK_TOP_MAINPLL_D5_D4, "mainpll_d5_d4", "mainpll", 1, 20),
	FACTOR(CLK_TOP_MAINPLL_D5_D8, "mainpll_d5_d8", "mainpll", 1, 40),
	FACTOR(CLK_TOP_MAINPLL_D6_D4, "mainpll_d6_d4", "mainpll", 1, 24),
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
	FACTOR(CLK_TOP_OSC_D4, "osc_d4", "ulposc", 1, 4),
	FACTOR(CLK_TOP_OSC_D8, "osc_d8", "ulposc", 1, 8),
	FACTOR(CLK_TOP_OSC_D20, "osc_d20", "ulposc", 1, 20),
};
static const char * const axi_parents[] = {
	"tck_26m_mx9_ck", "osc_d20", "osc_d8", "osc_d4",
	"mainpll_d4_d4", "mainpll_d7_d2",
};
static const char * const peri_faxi_parents[] = {
	"tck_26m_mx9_ck", "mainpll_d7_d8", "mainpll_d5_d8", "osc_d8",
	"mainpll_d7_d4", "mainpll_d5_d4", "mainpll_d4_d4", "mainpll_d7_d2",
};
static const char * const uart_parents[] = {
	"tck_26m_mx9_ck", "univpll_d6_d8", "univpll_d6_d4", "univpll_d6_d2",
};
static const char * const spi0_b_parents[] = {
	"tck_26m_mx9_ck", "univpll_d6_d4", "univpll_d5_d4", "mainpll_d4_d4",
	"univpll_d4_d4", "mainpll_d6_d2", "univpll_192m_ck", "univpll_d6_d2",
};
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
static const char * const tl_parents[] = {
	"tck_26m_mx9_ck",
	"mainpll_d7_d4",
	"mainpll_d6_d4",
	"mainpll_d4_d4",
};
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
static const struct mtk_mux top_muxes[] = {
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
	MUX_CLR_SET_UPD(CLK_TOP_BUS_AXIMEM_SEL, "bus_aximem_sel",
			bus_aximem_parents,
			CLK_CFG_1, CLK_CFG_1_SET,
			CLK_CFG_1_CLR, 0, 3, CLK_CFG_UPDATE,
			TOP_MUX_BUS_AXIMEM_SHIFT),
	MUX_CLR_SET_UPD(CLK_TOP_ATB_SEL, "atb_sel", atb_parents,
			CLK_CFG_3, CLK_CFG_3_SET, CLK_CFG_3_CLR,
			16, 2, CLK_CFG_UPDATE, TOP_MUX_ATB_SHIFT),
	MUX_CLR_SET_UPD(CLK_TOP_CIRQ_SEL, "cirq_sel", cirq_parents,
			CLK_CFG_3, CLK_CFG_3_SET, CLK_CFG_3_CLR,
			24, 2, CLK_CFG_UPDATE, TOP_MUX_CIRQ_SHIFT),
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
	MUX_CLR_SET_UPD(CLK_TOP_TL_SEL, "tl_sel", tl_parents,
			CLK_CFG_5, CLK_CFG_5_SET, CLK_CFG_5_CLR,
			0, 2, CLK_CFG_UPDATE, TOP_MUX_TL_SHIFT),
	MUX_CLR_SET_UPD(CLK_TOP_MFG_REF_SEL, "mfg_ref_sel", mfg_ref_parents,
			CLK_CFG_5, CLK_CFG_5_SET,
			CLK_CFG_5_CLR, 24, 1, CLK_CFG_UPDATE,
			TOP_MUX_MFG_REF_SHIFT),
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
static const struct mtk_mux top_hwv_muxes[] = {
""" + "".join(
    f'\tMUX_GATE_HWV_FENC_CLR_SET_UPD(CLK_TOP_SPI{i}_BCLK_SEL,\n'
    f'\t\t\t\t      "spi{i}_b_sel", spi0_b_parents,\n'
    f'\t\t\t\t      CLK_CFG_6, CLK_CFG_6_SET, CLK_CFG_6_CLR,\n'
    f'\t\t\t\t      HWV_CG_3_DONE, HWV_CG_3_SET, HWV_CG_3_CLR,\n'
    f'\t\t\t\t      24, 3, 31, CLK_CFG_UPDATE,\n'
    f'\t\t\t\t      TOP_MUX_SPI{i}_BCLK_SHIFT, CKSTA_REG, 4),\n'
    for i in range(8)) + "};\n"

APM = ("#define MT6899_PLL_FMAX\t\t(3800UL * MHZ)\n"
       "#define MT6899_PLL_FMIN\t\t(1500UL * MHZ)\n")
SOC = """
	clk26m: clk26m {
		compatible = "fixed-clock";
		#clock-cells = <0>;
		clock-frequency = <26000000>;
	};
	ulposc: ulposc {
		compatible = "fixed-clock";
		#clock-cells = <0>;
		clock-frequency = <520000000>;
	};
"""

MUTANTS = [
    # indice 0 deixa de ser o rate exato de 26 MHz
    ("indice0", TOP.replace('"tck_26m_mx9_ck", "osc_d20"',
                            '"osc_d20", "tck_26m_mx9_ck"', 1), APM, SOC),
    # uart perde o unico pai exato (fallback offline some)
    ("sem-exato", TOP.replace(
        '"tck_26m_mx9_ck", "univpll_d6_d8"',
        '"univpll_d5_d4", "univpll_d6_d8"', 1), APM, SOC),
    # pai PLL direto, sem divisor top_divs
    ("pll-direto", TOP.replace('"mainpll_d6_d2", "univpll_192m_ck"',
                               '"mainpll_d6_d2", "univpll"', 1),
     APM, SOC),
    # pai duplicado dentro do mux (slot desperdicado/encoding torto)
    ("duplicado", TOP.replace('"mainpll_d7_d4", "mainpll_d5_d4"',
                              '"mainpll_d7_d4", "mainpll_d7_d4"', 1),
     APM, SOC),
    # divisor muda: envelope axi/peri estoura 3800/14
    ("envelope", TOP.replace('"mainpll_d7_d2", "mainpll", 1, 14',
                             '"mainpll_d7_d2", "mainpll", 1, 7', 1),
     APM, SOC),
    # piso pd: div do fator de menor piso axi sobe 16->20; sem pd
    # no envelope o minimo seguia 26 MHz e o mutante passava
    ("pd-piso", TOP.replace('"mainpll_d4_d4", "mainpll", 1, 16',
                            '"mainpll_d4_d4", "mainpll", 1, 20', 1),
     APM, SOC),
    # axi ganha 7o pai: indice 6 deixa de ser invalido
    ("axi-7pais", TOP.replace('"mainpll_d4_d4", "mainpll_d7_d2",\n};',
                              '"mainpll_d4_d4", "mainpll_d7_d2", '
                              '"mainpll_d5_d4",\n};', 1), APM, SOC),
    # fmax sobe: envelope de todo mux PLL muda
    ("fmax", TOP, APM.replace("3800UL", "3900UL"), SOC),
    # raiz ulposc muda: rates exatos osc_* derivam
    ("ulposc", TOP, APM, SOC.replace("<520000000>", "<500000000>")),
]


def main():
    rc, msg = gate.check_texts(TOP, APM, SOC)
    print(("PASS" if rc == 0 else "FAIL") + f" fixture: {msg}")
    ok = rc == 0
    for name, top, apm, soc in MUTANTS:
        rc, msg = gate.check_texts(top, apm, soc)
        print(("PASS" if rc == 1 else "FAIL") +
              f" mutante {name}: rc={rc} {msg}")
        ok = ok and rc == 1
    print(f"{'PASS' if ok else 'FAIL'} {1 + len(MUTANTS)}/"
          f"{1 + len(MUTANTS)} (1 fixture + {len(MUTANTS)} mutantes)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
