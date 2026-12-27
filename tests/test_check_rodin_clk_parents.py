#!/usr/bin/env python3
"""Testes do checker lane 03 clk parents: positivo + negativos por mutacao."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LANE = Path(__file__).resolve().parent.parent  # raiz do repo
CHECKER = LANE / "scripts/check-rodin-clk-parents.py"
REL_C = "path-final/drivers/clk/mediatek/clk-mt6899.c"
REL_A = "path-final/drivers/clk/mediatek/clk-mt6899-apmixedsys.c"
REL_H = "path-final/include/dt-bindings/clock/mt6899-clk.h"
REL_D = "path-final/arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"
REL_S = "path-final/arch/arm64/boot/dts/mediatek/mt6899.dtsi"
REL_B = ("path-final/Documentation/devicetree/bindings/clock/"
         "mediatek,mt6899-clock.yaml")
ALL_REL = (REL_C, REL_A, REL_H, REL_D, REL_S, REL_B)


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), str(root)],
                          capture_output=True, text=True, timeout=30)


class TestClkParents(unittest.TestCase):
    def mutated(self, rel, old, new):
        tmp = Path(tempfile.mkdtemp(prefix="clk-parents-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for r in ALL_REL:
            src = LANE / r.removeprefix("path-final/")
            dst = tmp / r
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        p = tmp / rel
        txt = p.read_text()
        self.assertIn(old, txt, f"ancora de mutacao ausente em {rel}: {old!r}")
        p.write_text(txt.replace(old, new, 1))
        return run(tmp)

    def test_positivo(self):
        r = run(LANE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_neg_guarda_aberta(self):
        r = self.mutated(REL_C, "return false;", "return true;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_sem_defer(self):
        r = self.mutated(REL_C, "-EPROBE_DEFER", "-ENODEV")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_fator_osc_inventado(self):
        r = self.mutated(
            REL_C, 'FACTOR(CLK_TOP_TCK_26M_MX9, "tck_26m_mx9_ck", "clk26m", 1, 1),',
            'FACTOR(CLK_TOP_TCK_26M_MX9, "tck_26m_mx9_ck", "clk26m", 1, 1),\n'
            '\tFACTOR(CLK_TOP_OSC_D2, "osc_d2", "ulposc", 1, 2),')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_divisor_alterado(self):
        r = self.mutated(REL_C, '"univpll_192m_ck", "univpll", 1, 13',
                         '"univpll_192m_ck", "univpll", 1, 12')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_rate_literal(self):
        r = self.mutated(REL_C, "static DEFINE_SPINLOCK(mt6899_top_lock);",
                         "static DEFINE_SPINLOCK(mt6899_top_lock);\n"
                         "static const unsigned long ulposc_rate = 520000000;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_spi0_plain_mux(self):
        r = self.mutated(REL_C, "static const struct mtk_mux top_muxes[] = {",
                         "static const char * const spi0_b_parents[] = "
                         '{"tck_26m_mx9_ck"};\n'
                         "static const struct mtk_mux top_muxes[] = {")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_api_skeleton(self):
        r = self.mutated(REL_C, "dev->of_node, &mt6899_top_lock,",
                         "base, &mtk_clk_mux_ops,")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_id_renumerado(self):
        r = self.mutated(REL_H, "#define CLK_TOP_TCK_26M_MX9\t\t176",
                         "#define CLK_TOP_TCK_26M_MX9\t\t177")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_dts_okay(self):
        r = self.mutated(REL_D, 'status = "disabled";', 'status = "okay";')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_pai_removido(self):
        r = self.mutated(REL_C, '\t"osc_d20",\n', "")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_pais_reordenados(self):
        # ordem = valor HW do mux; conjunto igual nao basta
        r = self.mutated(REL_C, '\t"tck_26m_mx9_ck",\n\t"osc_d20",',
                         '\t"osc_d20",\n\t"tck_26m_mx9_ck",')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_mux_shift(self):
        r = self.mutated(REL_C, "CLK_CFG_0, CLK_CFG_0_SET, CLK_CFG_0_CLR,\n\t\t\t8, 3,",
                         "CLK_CFG_0, CLK_CFG_0_SET, CLK_CFG_0_CLR,\n\t\t\t9, 3,")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_spi0_gate_shift(self):
        r = self.mutated(REL_C, "24, 3, 31, CLK_CFG_UPDATE,",
                         "24, 3, 30, CLK_CFG_UPDATE,")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_spi0_fenc(self):
        r = self.mutated(REL_C, "CKSTA_REG, 4)", "CKSTA_REG, 5)")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_raiz_ulposc_renomeada(self):
        r = self.mutated(REL_S, "ulposc: ulposc {", "ulposc: ulposc2 {")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_update_bit_colide(self):
        # uart update 26->27 colide com spi0: tuplas usam o nome
        # da macro, so o pin do valor pega o update cruzado
        r = self.mutated(REL_C, "#define TOP_MUX_UART_SHIFT\t26",
                         "#define TOP_MUX_UART_SHIFT\t27")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_raiz_clk26m_freq(self):
        r = self.mutated(REL_S, "clock-frequency = <26000000>;",
                         "clock-frequency = <24000000>;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_mainpll_renomeado(self):
        r = self.mutated(REL_A, '.name = "mainpll"', '.name = "main_pll"')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_output_names_ordem(self):
        r = self.mutated(REL_D, '"mainpll", "univpll",', '"univpll", "mainpll",')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_apmixed_okay(self):
        # flip so do apmixedsys (2o disabled do arquivo)
        tmp = Path(tempfile.mkdtemp(prefix="clk-parents-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for rel in ALL_REL:
            src = LANE / rel.removeprefix("path-final/")
            dst = tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        p = tmp / REL_D
        txt = p.read_text()
        i = txt.find('compatible = "mediatek,mt6899-apmixedsys"')
        j = txt.find('status = "disabled";', i)
        p.write_text(txt[:j] + 'status = "okay";' + txt[j + 20:])
        r = run(tmp)
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_binding_sem_status_required(self):
        r = self.mutated(REL_B, "  - status\n", "")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    # --- lane05 noite-0112: mutantes que escapavam dos 2 gates ---
    def test_neg_factor_duplicado(self):
        line = '\tFACTOR(CLK_TOP_OSC_D4, "osc_d4", "ulposc", 1, 4),\n'
        r = self.mutated(REL_C, line, line + line)
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_offset_cfg6(self):
        r = self.mutated(REL_C, "#define CLK_CFG_6\t\t0x0070",
                         "#define CLK_CFG_6\t\t0x0074")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_offset_hwv_cksta(self):
        r = self.mutated(REL_C, "#define HWV_CG_3_DONE\t\t0x1c0c",
                         "#define HWV_CG_3_DONE\t\t0x1c10")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_offset_apmixed_con1(self):
        r = self.mutated(REL_A, "#define MAINPLL_CON1\t\t0x354",
                         "#define MAINPLL_CON1\t\t0x30c")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_apmixed_id_header(self):
        r = self.mutated(REL_H, "#define CLK_APMIXED_MAINPLL\t\t6",
                         "#define CLK_APMIXED_MAINPLL\t\t7")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_pcw_reg_trocado(self):
        r = self.mutated(REL_A, ".pcw_reg = MAINPLL_CON1,",
                         ".pcw_reg = UNIVPLL_CON1,")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_setclr_en_bit(self):
        r = self.mutated(REL_A, '"msdcpll", MSDCPLL_CON0, 5,',
                         '"msdcpll", MSDCPLL_CON0, 6,')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_define_id_duplicado(self):
        r = self.mutated(REL_H, "#define CLK_TOP_UART_SEL\t\t26",
                         "#define CLK_TOP_UART_SEL\t\t99\n"
                         "#define CLK_TOP_UART_SEL\t\t26")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_gate_extra(self):
        r = self.mutated(REL_C, "static const struct mtk_mux top_muxes[] = {",
                         "static const struct mtk_gate g[] = { "
                         'GATE(CLK_TOP_AXI_SEL, "axi_gate", "axi_sel", '
                         "CLK_CFG_0, 5, 0) };\n"
                         "static const struct mtk_mux top_muxes[] = {")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_binding_output_names_curto(self):
        r = self.mutated(REL_B, "      - const: tvdpll\n", "")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_cfg0_offset_drift(self):
        # trio coerente +4/+8 passava: so o valor absoluto pega
        r = self.mutated(REL_C, "#define CLK_CFG_0\t\t0x0010",
                         "#define CLK_CFG_0\t\t0x0020")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_cfg_update_offset_drift(self):
        r = self.mutated(REL_C, "#define CLK_CFG_UPDATE\t\t0x0004",
                         "#define CLK_CFG_UPDATE\t\t0x0008")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_factor_duplicado(self):
        # conjunto de fatores nao via duplicata exata
        r = self.mutated(
            REL_C, 'FACTOR(CLK_TOP_OSC_D4, "osc_d4", "ulposc", 1, 4),',
            'FACTOR(CLK_TOP_OSC_D4, "osc_d4", "ulposc", 1, 4),\n'
            '\tFACTOR(CLK_TOP_OSC_D4, "osc_d4", "ulposc", 1, 4),')
        self.assertNotEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
