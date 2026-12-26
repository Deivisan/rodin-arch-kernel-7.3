#!/usr/bin/env python3
# Negativos lane1829: GPIO estrangeiro fail-closed. NAO-FLASHABLE.
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "gpio_ext", ROOT / "scripts/check-rodin-gpio-ext-disabled.py")
gpio_ext = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gpio_ext)


def defconfig_ok():
    linhas = ["CONFIG_PINCTRL_MT6899=y"]
    linhas += [f"# CONFIG_{s} is not set"
               for s in gpio_ext.ESTRANGEIROS]
    return "\n".join(linhas) + "\n"


class GpioExtTest(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(gpio_ext.check_defconfig(defconfig_ok()), [])
        self.assertEqual(
            gpio_ext.check_dts({"mt6899.dtsi": 'compatible = '
                                '"mediatek,mt6899-pinctrl";'}), [])

    def test_estrangeiro_y_e_m_falham(self):
        for valor in ("y", "m"):
            texto = defconfig_ok().replace(
                "# CONFIG_GPIO_PL061 is not set",
                f"CONFIG_GPIO_PL061={valor}")
            self.assertTrue(gpio_ext.check_defconfig(texto), valor)

    def test_ausente_e_duplicado_falham(self):
        texto = defconfig_ok().replace(
            "# CONFIG_GPIO_PCA953X is not set\n", "")
        self.assertTrue(gpio_ext.check_defconfig(texto))
        texto = defconfig_ok() + "# CONFIG_GPIO_XGENE is not set\n"
        self.assertTrue(gpio_ext.check_defconfig(texto))

    def test_pinctrl_mt6899_m_ou_ausente_falha(self):
        for troca in ("CONFIG_PINCTRL_MT6899=m", ""):
            texto = defconfig_ok().replace(
                "CONFIG_PINCTRL_MT6899=y", troca)
            self.assertTrue(gpio_ext.check_defconfig(texto), troca)

    def test_compatible_estrangeiro_e_ran_zero_falham(self):
        self.assertTrue(gpio_ext.check_dts(
            {"x.dtsi": 'compatible = "nxp,pca9535";'}))
        self.assertTrue(gpio_ext.check_dts({}))

    def test_arvore_real(self):
        self.assertEqual(gpio_ext.check(ROOT), [])


if __name__ == "__main__":
    unittest.main()
