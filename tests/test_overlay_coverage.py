"""Lane08: checker de cobertura overlay (NAO-FLASHABLE, HW=0).

Gap fechado: CONFIG_EINT_MTK_MT6899=y no defconfig, os 4 objetos
do overlay (clk, apmixedsys, pinctrl, eint) tem simbolo ligado e
o checker PASSA. Este teste e a trava de regressao: objeto novo
no overlay sem simbolo = checker reprova = este teste reprova.
"""
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


class TestOverlayCoverage(unittest.TestCase):
    def test_cobertura_overlay_fechada(self):
        r = subprocess.run(
            [sys.executable, str(ROOT / "scripts/check-overlay-coverage.py"),
             str(ROOT)], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("mtk-eint-mt6899.o", r.stdout)
        self.assertIn("RESULT PASS (4 objetos, 0 gaps)", r.stdout)


if __name__ == "__main__":
    unittest.main()
