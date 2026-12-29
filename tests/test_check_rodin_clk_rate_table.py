#!/usr/bin/env python3
"""Testes do gate check-rodin-clk-rate-table.py (fixtures em memoria)."""
import importlib.util
import unittest
from pathlib import Path

CHECKER = (Path(__file__).resolve().parent.parent
           / "scripts/check-rodin-clk-rate-table.py")
_spec = importlib.util.spec_from_file_location("clk_rate_table", CHECKER)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

# top_divs ja ordenado (pai agrupado, div crescente) = forma pos-patch
TOP = """
static const struct mtk_fixed_factor top_divs[] = {
\tFACTOR(CLK_TOP_TCK_26M_MX9, "tck_26m_mx9_ck", "clk26m", 1, 1),
\tFACTOR(CLK_TOP_MAINPLL_D6, "mainpll_d6", "mainpll", 1, 6),
\tFACTOR(CLK_TOP_MAINPLL_D4_D2, "mainpll_d4_d2", "mainpll", 1, 8),
\tFACTOR(CLK_TOP_MAINPLL_D5_D2, "mainpll_d5_d2", "mainpll", 1, 10),
\tFACTOR(CLK_TOP_MAINPLL_D6_D2, "mainpll_d6_d2", "mainpll", 1, 12),
\tFACTOR(CLK_TOP_MAINPLL_D7_D2, "mainpll_d7_d2", "mainpll", 1, 14),
\tFACTOR(CLK_TOP_MAINPLL_D4_D4, "mainpll_d4_d4", "mainpll", 1, 16),
\tFACTOR(CLK_TOP_MAINPLL_D5_D4, "mainpll_d5_d4", "mainpll", 1, 20),
\tFACTOR(CLK_TOP_MAINPLL_D6_D4, "mainpll_d6_d4", "mainpll", 1, 24),
\tFACTOR(CLK_TOP_MAINPLL_D7_D4, "mainpll_d7_d4", "mainpll", 1, 28),
\tFACTOR(CLK_TOP_MAINPLL_D5_D8, "mainpll_d5_d8", "mainpll", 1, 40),
\tFACTOR(CLK_TOP_MAINPLL_D7_D8, "mainpll_d7_d8", "mainpll", 1, 56),
\tFACTOR(CLK_TOP_UNIVPLL_D6_D2, "univpll_d6_d2", "univpll", 1, 12),
\tFACTOR(CLK_TOP_UNIVPLL_192M, "univpll_192m_ck", "univpll", 1, 13),
\tFACTOR(CLK_TOP_UNIVPLL_D4_D4, "univpll_d4_d4", "univpll", 1, 16),
\tFACTOR(CLK_TOP_UNIVPLL_D5_D4, "univpll_d5_d4", "univpll", 1, 20),
\tFACTOR(CLK_TOP_UNIVPLL_D6_D4, "univpll_d6_d4", "univpll", 1, 24),
\tFACTOR(CLK_TOP_UNIVPLL_D6_D8, "univpll_d6_d8", "univpll", 1, 48),
\tFACTOR(CLK_TOP_OSC_D4, "osc_d4", "ulposc", 1, 4),
\tFACTOR(CLK_TOP_OSC_D8, "osc_d8", "ulposc", 1, 8),
\tFACTOR(CLK_TOP_OSC_D20, "osc_d20", "ulposc", 1, 20),
};
static const char * const axi_parents[] = {
\t"tck_26m_mx9_ck", "osc_d20", "osc_d8", "osc_d4",
\t"mainpll_d4_d4", "mainpll_d7_d2",
};
static const char * const peri_faxi_parents[] = {
\t"tck_26m_mx9_ck", "mainpll_d7_d8", "mainpll_d5_d8", "osc_d8",
\t"mainpll_d7_d4", "mainpll_d5_d4", "mainpll_d4_d4", "mainpll_d7_d2",
};
static const char * const bus_aximem_parents[] = {
	"tck_26m_mx9_ck", "osc_d20", "osc_d4", "mainpll_d7_d2",
	"mainpll_d5_d2", "mainpll_d4_d2", "mainpll_d6",
};
static const char * const atb_parents[] = {
	"tck_26m_mx9_ck", "mainpll_d5_d2", "mainpll_d4_d2", "mainpll_d6",
};
static const char * const cirq_parents[] = {
	"tck_26m_mx9_ck", "osc_d20", "mainpll_d7_d4",
};
static const char * const efuse_parents[] = {
	"tck_26m_mx9_ck", "osc_d20",
};
static const char * const mcu_l3gic_parents[] = {
	"tck_26m_mx9_ck", "osc_d8", "mainpll_d4_d4", "mainpll_d7_d2",
};
static const char * const tl_parents[] = {
	"tck_26m_mx9_ck", "mainpll_d7_d4", "mainpll_d6_d4", "mainpll_d4_d4",
};
static const char * const mfg_ref_parents[] = {
	"tck_26m_mx9_ck", "mainpll_d7_d2",
};
static const char * const mfg_eb_parents[] = {
	"tck_26m_mx9_ck", "mainpll_d7_d2", "mainpll_d6_d2", "mainpll_d5_d2",
};
static const char * const uart_parents[] = {
\t"tck_26m_mx9_ck", "univpll_d6_d8", "univpll_d6_d4", "univpll_d6_d2",
};
static const char * const spi0_b_parents[] = {
\t"tck_26m_mx9_ck", "univpll_d6_d4", "univpll_d5_d4", "mainpll_d4_d4",
\t"univpll_d4_d4", "mainpll_d6_d2", "univpll_192m_ck", "univpll_d6_d2",
};
"""

APM = """
#define MT6899_PLL_FMAX\t\t(3800UL * MHZ)
#define MT6899_PLL_FMIN\t\t(1500UL * MHZ)
static const struct mtk_pll_data apmixed_hwv_plls[] = {
\t{ .id = CLK_APMIXED_MAINPLL, .name = "mainpll", .reg = MAINPLL_CON0,
\t  .pll_en_bit = 8 },
\t{ .id = CLK_APMIXED_UNIVPLL, .name = "univpll", .reg = UNIVPLL_CON0,
\t  .pll_en_bit = 3 },
\t{ .id = CLK_APMIXED_MMPLL, .name = "mmpll", .reg = MMPLL_CON0,
\t  .pll_en_bit = 7 },
\t{ .id = CLK_APMIXED_IMGPLL, .name = "imgpll", .reg = IMGPLL_CON0,
\t  .pll_en_bit = 10 },
\t{ .id = CLK_APMIXED_TVDPLL, .name = "tvdpll", .reg = TVDPLL_CON0,
\t  .pll_en_bit = 4 },
};
static const struct mtk_pll_data apmixed_plls[] = {
\tPLL_SETCLR_MT6899(CLK_APMIXED_APLL2, "apll2", APLL2_CON0, 0, 0,
\t\tAPLL2_CON1, APLL2_TUNER_CON0, AP_PLL_CON3, 5, APLL2_CON2, 32),
\tPLL_SETCLR_MT6899(CLK_APMIXED_APLL1, "apll1", APLL1_CON0, 1, 0,
\t\tAPLL1_CON1, APLL1_TUNER_CON0, AP_PLL_CON3, 0, APLL1_CON2, 32),
\tPLL_SETCLR_MT6899(CLK_APMIXED_EMIPLL2, "emipll2", EMIPLL2_CON0, 2,
\t\tPLL_AO, EMIPLL2_CON1, 0, 0, 0, EMIPLL2_CON1, 22),
\tPLL_SETCLR_MT6899(CLK_APMIXED_MSDCPLL, "msdcpll", MSDCPLL_CON0, 5,
\t\t0, MSDCPLL_CON1, 0, 0, 0, MSDCPLL_CON1, 22),
\tPLL_SETCLR_MT6899(CLK_APMIXED_EMIPLL, "emipll", EMIPLL_CON0, 9,
\t\tPLL_AO, EMIPLL_CON1, 0, 0, 0, EMIPLL_CON1, 22),
\tPLL_SETCLR_MT6899(CLK_APMIXED_ADSPPLL, "adsppll", ADSPPLL_CON0, 14,
\t\t0, ADSPPLL_CON1, 0, 0, 0, ADSPPLL_CON1, 22),
};
"""

SOC = """
\tclk26m: clk26m {
\t\tcompatible = "fixed-clock";
\t\t#clock-cells = <0>;
\t\tclock-frequency = <26000000>;
\t};
\tclk13m: clk13m {
\t\tcompatible = "fixed-clock";
\t\t#clock-cells = <0>;
\t\tclock-frequency = <13000000>;
\t};
\tulposc: ulposc {
\t\tcompatible = "fixed-clock";
\t\t#clock-cells = <0>;
\t\tclock-frequency = <520000000>;
\t};
"""


def run(top=TOP, apm=APM, soc=SOC):
    errs = _mod.audit(top, apm, soc)
    return (1 if errs else 0), "\n".join(errs)


class RateTable(unittest.TestCase):
    def test_base_ordenada_passa(self):
        rc, out = run()
        self.assertEqual(rc, 0, out)

    def test_mutante_rate_alterada_fora_de_ordem(self):
        # div 56 -> 10: rate sobe e quebra ordem crescente do mainpll
        rc, out = run(top=TOP.replace('"mainpll_d7_d8", "mainpll", 1, 56',
                                      '"mainpll_d7_d8", "mainpll", 1, 10'))
        self.assertEqual(rc, 1, out)
        self.assertIn("fora de ordem", out)

    def test_mutante_ordem_vendor_antiga(self):
        # forma pre-patch: mainpll 16 antes de 12
        old = TOP.replace(
            '\tFACTOR(CLK_TOP_MAINPLL_D6_D2, "mainpll_d6_d2", "mainpll", 1, 12),\n'
            '\tFACTOR(CLK_TOP_MAINPLL_D7_D2, "mainpll_d7_d2", "mainpll", 1, 14),\n'
            '\tFACTOR(CLK_TOP_MAINPLL_D4_D4, "mainpll_d4_d4", "mainpll", 1, 16),',
            '\tFACTOR(CLK_TOP_MAINPLL_D4_D4, "mainpll_d4_d4", "mainpll", 1, 16),\n'
            '\tFACTOR(CLK_TOP_MAINPLL_D6_D2, "mainpll_d6_d2", "mainpll", 1, 12),\n'
            '\tFACTOR(CLK_TOP_MAINPLL_D7_D2, "mainpll_d7_d2", "mainpll", 1, 14),')
        rc, out = run(top=old)
        self.assertEqual(rc, 1, out)

    def test_mutante_pai_div_duplicado(self):
        rc, out = run(top=TOP.replace('"osc_d8", "ulposc", 1, 8',
                                      '"osc_d8", "ulposc", 1, 4'))
        self.assertEqual(rc, 1, out)
        self.assertIn("duplicado", out)

    def test_mutante_pai_orfao(self):
        rc, out = run(top=TOP.replace('"osc_d4", "ulposc"',
                                      '"osc_d4", "pll_inexistente"'))
        self.assertEqual(rc, 1, out)
        self.assertIn("orfao", out)

    def test_mutante_mux_pai_desconhecido(self):
        rc, out = run(top=TOP.replace('"univpll_d6_d2",\n};',
                                      '"univpll_d9_d9",\n};', 1))
        self.assertEqual(rc, 1, out)

    def test_mutante_rate_exato_dup_novo_no_uart(self):
        # osc_d20 (26 MHz) no uart duplica o tck_26m sem pin
        rc, out = run(top=TOP.replace(
            '"tck_26m_mx9_ck", "univpll_d6_d8"',
            '"tck_26m_mx9_ck", "osc_d20", "univpll_d6_d8"'))
        self.assertEqual(rc, 1, out)
        self.assertIn("rate exato duplicado", out)

    def test_mutante_pll_en_bit_duplicado(self):
        rc, out = run(apm=APM.replace(".pll_en_bit = 3", ".pll_en_bit = 8"))
        self.assertEqual(rc, 1, out)
        self.assertIn("pll_en_bit duplicado", out)


if __name__ == "__main__":
    unittest.main()
