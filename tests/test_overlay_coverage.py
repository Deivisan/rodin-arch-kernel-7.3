"""Lane08: checker de cobertura overlay (NAO-FLASHABLE, HW=0).

Gap conhecido e honesto: mtk-eint-mt6899.o e copiado/injetado mas
CONFIG_EINT_MTK_MT6899 nao esta ligado (depends EINT_MTK upstream
nao verificado; testes test_06/test_eint fixam off). O checker tem
que REPROVAR nomeando o EINT -- se um dia passar, a cobertura
fechou e este teste deve ser atualizado no mesmo commit.
"""
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestOverlayCoverage(unittest.TestCase):
    def test_gap_eint_detectado(self):
        r = subprocess.run(
            [sys.executable, str(ROOT / "scripts/check-overlay-coverage.py"),
             str(ROOT)], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("mtk-eint-mt6899", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
