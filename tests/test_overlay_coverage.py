"""Lane08: checker de cobertura overlay (NAO-FLASHABLE, HW=0).

Gap fechado: CONFIG_EINT_MTK_MT6899=y no defconfig, os 4 objetos
do overlay (clk, apmixedsys, pinctrl, eint) tem simbolo ligado e
o checker PASSA. Este teste e a trava de regressao: objeto novo
no overlay sem simbolo = checker reprova = este teste reprova.

Negativos (lane06 caca-erros): sobre copia dos arquivos reais,
defconfig =y->=m, simbolo fora do mini-build e arvore vazia tem
que REPROVAR -- gate de CI so com caminho feliz vira fail-open
silencioso se o checker quebrar.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-overlay-coverage.py"

REL = (
    "arch/arm64/configs/rodin_defconfig",
    "scripts/ci/mini-build.sh",
    "drivers/clk/mediatek/clk-mt6899.c",
    "drivers/clk/mediatek/clk-mt6899-apmixedsys.c",
    "drivers/clk/mediatek/Makefile.mt6899",
    "drivers/clk/mediatek/Kconfig.mt6899",
    "drivers/pinctrl/mediatek/pinctrl-mt6899.c",
    "drivers/pinctrl/mediatek/mtk-eint-mt6899.c",
    "drivers/pinctrl/mediatek/Makefile.mt6899",
    "drivers/pinctrl/mediatek/Kconfig.mt6899",
)


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), str(root)],
                          capture_output=True, text=True, timeout=30)


class TestOverlayCoverage(unittest.TestCase):
    def test_cobertura_overlay_fechada(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("mtk-eint-mt6899.o", r.stdout)
        self.assertIn("RESULT PASS (4 objetos, 0 gaps)", r.stdout)

    def copia(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        root = pathlib.Path(td.name)
        for rel in REL:
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)
        return root

    def test_copia_integra_pass(self):
        r = run(self.copia())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_defconfig_m_fail(self):
        root = self.copia()
        p = root / "arch/arm64/configs/rodin_defconfig"
        txt = p.read_text()
        self.assertIn("CONFIG_COMMON_CLK_MT6899=y", txt)
        p.write_text(txt.replace("CONFIG_COMMON_CLK_MT6899=y",
                                 "CONFIG_COMMON_CLK_MT6899=m", 1))
        r = run(root)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("defconfig-=y", r.stdout)

    def test_simbolo_fora_do_mini_build_fail(self):
        root = self.copia()
        p = root / "scripts/ci/mini-build.sh"
        txt = p.read_text()
        self.assertIn("clk_mt6899_top_probe", txt)
        p.write_text(txt.replace("clk_mt6899_top_probe",
                                 "simbolo_removido"))
        r = run(root)
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("system.map", r.stdout)

    def test_arvore_vazia_fail(self):
        with tempfile.TemporaryDirectory() as td:
            r = run(pathlib.Path(td))
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertIn("RESULT FAIL", r.stdout)


if __name__ == "__main__":
    unittest.main()
