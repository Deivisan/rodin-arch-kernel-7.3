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
REL_H = "path-final/include/dt-bindings/clock/mt6899-clk.h"
REL_D = "path-final/arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), str(root)],
                          capture_output=True, text=True, timeout=30)


class TestClkParents(unittest.TestCase):
    def mutated(self, rel, old, new):
        tmp = Path(tempfile.mkdtemp(prefix="clk-parents-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for r in (REL_C, REL_H, REL_D):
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
            '\tFACTOR(CLK_TOP_OSC_D4, "osc_d4", "ulposc", 1, 4),')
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
        r = self.mutated(REL_H, "#define CLK_TOP_TCK_26M_MX9\t\t177",
                         "#define CLK_TOP_TCK_26M_MX9\t\t178")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_dts_okay(self):
        r = self.mutated(REL_D, 'status = "disabled";', 'status = "okay";')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_pai_removido(self):
        r = self.mutated(REL_C, '\t"osc_d20",\n', "")
        self.assertNotEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
