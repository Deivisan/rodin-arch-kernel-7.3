"""Guardas da lane clk/pinctrl MT6899 no defconfig/Image.

NAO-FLASHABLE, HW=0. Le os arquivos que o CI consome: defconfig tem
que pedir os dois drivers built-in (=y, nao =m), os fragmentos
Kconfig tem que selecionar a infra promptless (depends derrubaria o
simbolo em silencio) e o mini-build tem que provar simbolo no
System.map do Image sem gerar .ko. Prova de compilacao e do CI.
"""
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    return (ROOT / rel).read_text()


class TestClkPinctrlImage(unittest.TestCase):
    def test_defconfig_builtin_nao_modulo(self):
        text = read("arch/arm64/configs/rodin_defconfig")
        self.assertIn("CONFIG_COMMON_CLK_MT6899=y", text)
        self.assertIn("CONFIG_PINCTRL_MT6899=y", text)
        self.assertNotIn("CONFIG_COMMON_CLK_MT6899=m", text)
        self.assertNotIn("CONFIG_PINCTRL_MT6899=m", text)
        # Promptless: linha direta seria descartada pelo Kconfig.
        self.assertNotIn("CONFIG_COMMON_CLK_MEDIATEK=", text)

    def test_kconfig_select_nao_depends(self):
        clk = read("drivers/clk/mediatek/Kconfig.mt6899")
        self.assertIn("config COMMON_CLK_MT6899", clk)
        self.assertIn("select COMMON_CLK_MEDIATEK", clk)
        self.assertNotIn("depends on COMMON_CLK_MEDIATEK", clk)
        pin = read("drivers/pinctrl/mediatek/Kconfig.mt6899")
        self.assertIn("config PINCTRL_MT6899", pin)
        self.assertIn("depends on OF", pin)

    def test_makefile_obj(self):
        self.assertIn("obj-$(CONFIG_COMMON_CLK_MT6899) += clk-mt6899.o",
                      read("drivers/clk/mediatek/Makefile.mt6899"))
        self.assertIn("clk-mt6899-apmixedsys.o",
                      read("drivers/clk/mediatek/Makefile.mt6899"))
        self.assertIn("obj-$(CONFIG_PINCTRL_MT6899) += pinctrl-mt6899.o",
                      read("drivers/pinctrl/mediatek/Makefile.mt6899"))

    def test_drivers_fail_closed(self):
        clk = read("drivers/clk/mediatek/clk-mt6899.c")
        self.assertIn('"mediatek,mt6899-topckgen"', clk)
        self.assertIn("clk_mt6899_top_probe", clk)
        pin = read("drivers/pinctrl/mediatek/pinctrl-mt6899.c")
        self.assertIn('"mediatek,mt6899-pinctrl"', pin)
        self.assertIn("return -ENODEV", pin)
        dtsi = read("arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi")
        self.assertNotIn('status = "okay"', dtsi)

    def test_mini_build_linka_image(self):
        text = read("scripts/ci/mini-build.sh")
        for etapa in ("clk-mt6899.o", "pinctrl-mt6899.o",
                      "CONFIG_COMMON_CLK_MEDIATEK=y",
                      "clk_mt6899_top_probe", "clk_mt6899_apmixed_probe",
                      "mt6899_pinctrl_probe", "clk-mt6899-apmixedsys.c",
                      "clk-mt6899-apmixedsys.ko",
                      "System.map", '" Image', "41524d64"):
            self.assertIn(etapa, text)
        self.assertNotRegex(text, r"\|\|\s*true")


if __name__ == "__main__":
    unittest.main()
