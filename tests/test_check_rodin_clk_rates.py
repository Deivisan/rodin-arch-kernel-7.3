#!/usr/bin/env python3
"""Testes do gate check-rodin-clk-rates.py (positivo + mutantes)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LANE = Path(__file__).resolve().parent.parent
CHECKER = LANE / "scripts/check-rodin-clk-rates.py"
REL = ("drivers/clk/mediatek/clk-mt6899.c",
       "drivers/clk/mediatek/clk-mt6899-apmixedsys.c",
       "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
       "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi")


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), str(root)],
                          capture_output=True, text=True)


class TestClkRates(unittest.TestCase):
    def mutated(self, rel, old, new):
        tmp = Path(tempfile.mkdtemp(prefix="clk-rates-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for r in REL:
            dst = tmp / "path-final" / r
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(LANE / r, dst)
        p = tmp / "path-final" / rel
        txt = p.read_text()
        self.assertIn(old, txt, f"mutante sem alvo em {rel}: {old!r}")
        p.write_text(txt.replace(old, new, 1))
        return run(tmp)

    def test_positivo(self):
        r = run(LANE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_neg_div_nao_bate_nome(self):
        # mainpll_d5_d8 tem de ser 40; 32 passaria no gate de pais
        # se o conjunto esperado fosse editado junto -- aqui nao.
        r = self.mutated(REL[0], '"mainpll_d5_d8", "mainpll", 1, 40',
                         '"mainpll_d5_d8", "mainpll", 1, 32')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_pai_trocado_mesmo_div(self):
        r = self.mutated(REL[0], '"univpll_d6_d4", "univpll", 1, 24',
                         '"univpll_d6_d4", "mainpll", 1, 24')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_osc_div(self):
        r = self.mutated(REL[0], '"osc_d8", "ulposc", 1, 8',
                         '"osc_d8", "ulposc", 1, 4')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_192m_div(self):
        # 192*12=2304 tambem cai em [fmin,fmax]: so o div exato pega
        r = self.mutated(REL[0], '"univpll_192m_ck", "univpll", 1, 13',
                         '"univpll_192m_ck", "univpll", 1, 12')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_ulposc_freq(self):
        r = self.mutated(REL[2], "clock-frequency = <520000000>;",
                         "clock-frequency = <500000000>;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_fmax(self):
        r = self.mutated(REL[1], "(3800UL * MHZ)", "(4000UL * MHZ)")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_fmin_override_literal(self):
        r = self.mutated(REL[1], ".fmin = MT6899_PLL_FMIN,",
                         ".fmin = 1000000000,")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_pcw_invade_pd(self):
        r = self.mutated(REL[1], ".pcwbits = 22,", ".pcwbits = 25,")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_apll_pcwbits(self):
        r = self.mutated(REL[1], "APLL2_CON2, 32)", "APLL2_CON2, 22)")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_parent_name_override(self):
        # pai trocado muda a base de todos os rates sem tocar
        # fmin/fmax/div: so o pin de pai clk26m pega
        r = self.mutated(REL[1], '.name = "mainpll",',
                         '.name = "mainpll",\n\t\t.parent_name = "ulposc",')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_apmixed_clocks_no_dts(self):
        r = self.mutated(REL[3], "clock-output-names =",
                         "clocks = <&topckgen_clk 0>;\n\t\t\t"
                         "clock-output-names =")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_mainpll_pd_reg_trocado(self):
        # pd = pos-divisor: ler o CON1 do univpll muda o rate
        r = self.mutated(REL[1], ".pd_reg = MAINPLL_CON1,",
                         ".pd_reg = UNIVPLL_CON1,")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_mainpll_pcw_reg_trocado(self):
        r = self.mutated(REL[1], ".pcw_reg = MAINPLL_CON1,",
                         ".pcw_reg = UNIVPLL_CON1,")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_mainpll_en_bit_colide_univ(self):
        r = self.mutated(REL[1], ".pll_en_bit = 8,", ".pll_en_bit = 3,")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_apll1_pcw_reg_con1(self):
        r = self.mutated(
            REL[1],
            "APLL1_CON1, APLL1_TUNER_CON0, AP_PLL_CON3, 0, APLL1_CON2, 32",
            "APLL1_CON1, APLL1_TUNER_CON0, AP_PLL_CON3, 0, APLL1_CON1, 32")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_mainpll_con0_define_drift(self):
        r = self.mutated(REL[1], "#define MAINPLL_CON0\t\t0x350",
                         "#define MAINPLL_CON0\t\t0x308")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_factor_duplicado(self):
        r = self.mutated(
            REL[0], 'FACTOR(CLK_TOP_OSC_D4, "osc_d4", "ulposc", 1, 4),',
            'FACTOR(CLK_TOP_OSC_D4, "osc_d4", "ulposc", 1, 4),\n'
            '\tFACTOR(CLK_TOP_OSC_D4, "osc_d4", "ulposc", 1, 4),')
    def test_neg_factor_duplicado(self):
        line = '\tFACTOR(CLK_TOP_OSC_D4, "osc_d4", "ulposc", 1, 4),\n'
        r = self.mutated(REL[0], line, line + line)
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_set_rate_stub(self):
        r = self.mutated(REL[1], ".set_rate = mtk_pll_set_rate,",
                         ".set_rate = NULL,")
        self.assertNotEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
