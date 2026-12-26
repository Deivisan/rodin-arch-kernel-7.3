#!/usr/bin/env python3
"""Lane1874: 3 espelhos pinctrl/GPIO. NAO-FLASHABLE, HW=0.
Glob CI: tests/test_73_real_*.py (mini-build.yml)."""
import importlib.util, pathlib, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "espelhos", ROOT / "scripts/check-rodin-pinctrl-gpio-espelhos.py")
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

def ok_text():
    return "CONFIG_PINCTRL_MT6899=y\n" + "".join(
        f"# CONFIG_{s} is not set\n" for s in chk.EXT)

class Espelhos(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(chk.check_text("x", ok_text()), [])

    def test_estrangeiro_ligado(self):
        for valor in ("y", "m"):
            t = ok_text().replace("# CONFIG_GPIO_PL061 is not set",
                                  f"CONFIG_GPIO_PL061={valor}")
            self.assertTrue(chk.check_text("x", t), valor)

    def test_pin_so_em_comentario_nao_conta(self):
        # substring em comentario nao e pin: off ausente = FAIL
        t = ok_text().replace("# CONFIG_GPIO_PL061 is not set",
                              "# ver CONFIG_GPIO_PL061 is not set (doc)")
        self.assertTrue(chk.check_text("x", t))

    def test_ausente_e_duplicado(self):
        self.assertTrue(chk.check_text(
            "x", ok_text().replace("# CONFIG_PINCTRL_SINGLE is not set\n", "")))
        self.assertTrue(chk.check_text(
            "x", ok_text() + "# CONFIG_PINCTRL_SINGLE is not set\n"))

    def test_mt6899(self):
        for troca in ("CONFIG_PINCTRL_MT6899=m", ""):
            self.assertTrue(chk.check_text(
                "x", ok_text().replace("CONFIG_PINCTRL_MT6899=y", troca)))

    def test_arvore_real(self):
        self.assertEqual(chk.check_root(ROOT), [])

if __name__ == "__main__":
    unittest.main()
