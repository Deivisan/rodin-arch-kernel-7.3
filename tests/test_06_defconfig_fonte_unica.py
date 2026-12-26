"""Lane 06: fonte unica clk/pinctrl/eint = rodin_defconfig.

Uso: RODIN_ROOT=<worktree> python3 test_06_defconfig_fonte_unica.py
NAO-FLASHABLE, HW=0. Provider de boot built-in (=y, nunca =m).
"""
import os
import pathlib
import unittest

ROOT = pathlib.Path(os.environ.get(
    "RODIN_ROOT",
    pathlib.Path(__file__).resolve().parents[2] / "orch2-v2"))
CFG = ROOT / "arch/arm64/configs"


class TestFonteUnica(unittest.TestCase):
    def test_defconfig_builtin(self):
        t = (CFG / "rodin_defconfig").read_text()
        for sym in ("COMMON_CLK_MT6899", "PINCTRL_MT6899"):
            self.assertIn(f"CONFIG_{sym}=y", t)
            self.assertNotIn(f"CONFIG_{sym}=m", t)
        # Promptless: so via select, nunca linha direta.
        self.assertNotIn("CONFIG_COMMON_CLK_MEDIATEK=", t)
        # EINT data-only off: ausencia (bool sem default, depends
        # EINT_MTK); "# not set" invisivel nao sobrevive olddefconfig.
        self.assertNotIn("CONFIG_EINT_MTK_MT6899=y", t)
        self.assertNotIn("CONFIG_EINT_MTK_MT6899=m", t)

    def test_sem_fragmento_duplicado(self):
        for frag in ("rodin-73-clk-mt6899.config",
                     "rodin-73-pinctrl.config",
                     "rodin-73-gpio-eint.config",
                     "rodin-clocks.config"):
            self.assertFalse((CFG / frag).exists(), frag)

    def test_kconfig_select_e_builtin(self):
        clk = (ROOT / "drivers/clk/mediatek/Kconfig.mt6899").read_text()
        for sel in ("COMMON_CLK_MEDIATEK", "COMMON_CLK_MEDIATEK_PLL",
                    "COMMON_CLK_MEDIATEK_PLLFHCTL"):
            self.assertIn(f"select {sel}", clk)
        pin = (ROOT / "drivers/pinctrl/mediatek/Kconfig.mt6899").read_text()
        self.assertNotIn("Say M if unsure", pin)
        self.assertIn("depends on EINT_MTK", pin)


if __name__ == "__main__":
    unittest.main()
