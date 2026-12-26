#!/usr/bin/env python3
"""Testes checker lane 10 ulposc: positivo + negativos por mutacao."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

LANE = Path(__file__).resolve().parent.parent
CHECKER = LANE / "scripts/check-rodin-ulposc.py"
REL_C = "drivers/clk/mediatek/clk-mt6899.c"
REL_H = "include/dt-bindings/clock/mt6899-clk.h"
REL_D = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
REL_K = "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), str(root)],
                          capture_output=True, text=True, timeout=30)


class TestUlposc(unittest.TestCase):
    def mutated(self, rel, old, new):
        tmp = Path(tempfile.mkdtemp(prefix="ulposc-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for _rel in (REL_C, REL_H, REL_D, REL_K):
            (tmp / _rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(LANE / _rel, tmp / _rel)
        p = tmp / rel
        txt = p.read_text()
        self.assertIn(old, txt, f"ancora ausente em {rel}: {old!r}")
        p.write_text(txt.replace(old, new, 1))
        return run(tmp)

    def test_positivo(self):
        r = run(LANE)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_neg_freq_inventada(self):
        r = self.mutated(REL_D, "clock-frequency = <520000000>;",
                         "clock-frequency = <500000000>;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_sem_no_ulposc(self):
        r = self.mutated(REL_D, "ulposc: ulposc {", "ulposc: clock-520m {")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_output_names(self):
        r = self.mutated(REL_D, "clock-frequency = <520000000>;",
                         'clock-frequency = <520000000>;\n\t\tclock-output-names = "ulposc";')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_divisor_osc(self):
        r = self.mutated(REL_C, '"osc_d20", "ulposc", 1, 20',
                         '"osc_d20", "ulposc", 1, 10')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_pai_osc_errado(self):
        r = self.mutated(REL_C, '"osc_d4", "ulposc"', '"osc_d4", "clk26m"')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_sem_fator_osc_d8(self):
        r = self.mutated(REL_C,
                         '\tFACTOR(CLK_TOP_OSC_D8, "osc_d8", "ulposc", 1, 8),\n',
                         '')
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_id_mais_um_0056(self):
        r = self.mutated(REL_H, "#define CLK_TOP_OSC_D4\t\t\t181",
                         "#define CLK_TOP_OSC_D4\t\t\t182")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_id_tck_177(self):
        r = self.mutated(REL_H, "#define CLK_TOP_TCK_26M_MX9\t\t176",
                         "#define CLK_TOP_TCK_26M_MX9\t\t177")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_guarda_aberta(self):
        r = self.mutated(REL_C, "return false;", "return true;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_sem_defer(self):
        r = self.mutated(REL_C, "-EPROBE_DEFER", "-ENODEV")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_rate_no_c(self):
        r = self.mutated(REL_C, "static DEFINE_SPINLOCK(mt6899_top_lock);",
                         "static DEFINE_SPINLOCK(mt6899_top_lock);\n"
                         "static const unsigned long ulposc_rate = 520000000;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_fecho_comentario(self):
        r = self.mutated(REL_H, "mainpll/univpll below",
                         "mainpll_*/univpll_* below")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_neg_topckgen_okay(self):
        r = self.mutated(REL_K, 'status = "disabled";', 'status = "okay";')
        self.assertNotEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
