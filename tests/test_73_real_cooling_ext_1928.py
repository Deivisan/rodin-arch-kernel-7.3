#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Lane1928: cooling estrangeiro residual pinado (NAO-FLASHABLE).

Anti-Skipped: nome casa o glob do CI (test_73_real_*.py), sem
skip; arquivo ausente e FAIL, nao skip. Mutacoes em copia
temporaria dos arquivos reais: flip =m ou apagar pin de
qualquer um dos 4 tem de reprovar no checker orfao
check-rodin-defconfig-power.py; intacto tem de passar.
HW=0, nenhum cooler provado.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = "scripts/check-rodin-defconfig-power.py"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
SEED_OFF = "arch/arm64/configs/seed-off.config"
PINS = ("THERMAL_STATISTICS", "GENERIC_ADC_THERMAL",
        "MTK_MT6899_LVTS_THERMAL", "THERMAL_GOV_FAIR_SHARE")


class CoolingExt1928(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="l1928-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        for rel in (CHECKER, DEFCONFIG, SEED_OFF):
            src = ROOT / rel
            self.assertTrue(src.is_file(), f"ausente (FAIL, sem skip): {rel}")
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)

    def run_checker(self):
        return subprocess.run(
            [sys.executable, str(self.tmp / CHECKER),
             str(self.tmp / DEFCONFIG)],
            capture_output=True, text=True, timeout=60)

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        t = p.read_text()
        self.assertIn(old, t, f"ancora sumiu em {rel}: {old}")
        p.write_text(t.replace(old, new, 1))

    def test_intact_passes(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_pins_explicit_in_both_mirrors(self):
        for rel in (DEFCONFIG, SEED_OFF):
            text = (self.tmp / rel).read_text()
            for sym in PINS:
                self.assertIn(f"# CONFIG_{sym} is not set", text,
                              f"{rel}: pin {sym} sem espelho")

    def test_flip_or_delete_pin_fails(self):
        for sym in PINS:
            for new in (f"CONFIG_{sym}=m", ""):
                with self.subTest(sym=sym, new=new or "delete"):
                    self.setUp()
                    self.mutate(DEFCONFIG,
                                f"# CONFIG_{sym} is not set\n",
                                new + "\n" if new else "")
                    r = self.run_checker()
                    self.assertEqual(r.returncode, 1,
                                     r.stdout + r.stderr)
                    self.assertIn(sym, r.stderr)


if __name__ == "__main__":
    unittest.main()
