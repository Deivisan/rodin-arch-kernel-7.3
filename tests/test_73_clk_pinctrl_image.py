"""Guardas da lane clk/pinctrl MT6899 no defconfig/Image.

NAO-FLASHABLE, HW=0. Le os arquivos que o CI consome: defconfig tem
que pedir os dois drivers built-in (=y, nao =m), os fragmentos
Kconfig tem que selecionar a infra promptless (depends derrubaria o
simbolo em silencio) e o mini-build tem que provar simbolo no
System.map do Image sem gerar .ko. Prova de compilacao e do CI.
"""
import pathlib
import subprocess
import sys
import tempfile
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
        # Consolidada: mesma linha linka topckgen + apmixedsys.
        clk_mk = read("drivers/clk/mediatek/Makefile.mt6899")
        self.assertRegex(
            clk_mk,
            r"obj-\$\(CONFIG_COMMON_CLK_MT6899\)\s*\+=.*\bclk-mt6899\.o\b")
        self.assertIn("clk-mt6899-apmixedsys.o", clk_mk)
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

    def test_injetor_todas_linhas_obj_idempotente(self):
        # Regressao CI cce2bc1: fragmento pinctrl ganhou 2a linha
        # obj- (EINT data-only) e o injetor exigia exatamente 1,
        # derrubando o mini-build antes do defconfig.
        pin_mk = read("drivers/pinctrl/mediatek/Makefile.mt6899")
        obj = [ln for ln in pin_mk.splitlines()
               if ln.startswith("obj-")]
        self.assertEqual(len(obj), 2)
        self.assertIn("obj-$(CONFIG_EINT_MTK_MT6899) "
                      "+= mtk-eint-mt6899.o", obj)
        script = read("scripts/ci/mini-build.sh")
        self.assertIn("inject_mt6899_overlay.py", script)
        self.assertIn("mtk-eint-mt6899.c", script)
        self.assertIn("mtk-eint-mt6899.h", script)
        with tempfile.TemporaryDirectory() as td:
            tree = pathlib.Path(td)
            fixtures = {
                "drivers/clk/mediatek": 'menu "x"\n\nendmenu\n',
                "drivers/pinctrl/mediatek": 'menu "x"\n\nendmenu\n',
                "drivers/mfd": 'menu "x"\n\nendmenu\n',
                "drivers/input/touchscreen": "if INPUT_TOUCHSCREEN\n\nendif\n",
                "drivers/gpu/drm/mediatek": "# sem menu\n",
                "drivers/phy/mediatek": "# sem menu\n",
                "drivers/leds": 'menu "x"\n\nendmenu\nendif\n',
                "drivers/thermal": 'menu "x"\n\nendmenu\n',
                "drivers/remoteproc": 'menu "x"\n\nendmenu\n',
                "drivers/gpu": 'menu "x"\n\nendmenu\n',
                "drivers/iio": 'menu "x"\n\nendmenu\n',
                "drivers/input": 'menu "x"\n\nendmenu\n',
                "drivers/iommu": 'menu "x"\n\nendmenu\n',
                "drivers/misc": 'menu "x"\n\nendmenu\n',
                "drivers/nfc": 'menu "x"\n\nendmenu\n',
                "drivers/power/supply": 'menu "x"\n\nendmenu\n',
                "drivers/ufs/host": 'menu "x"\n\nendmenu\n',
                "drivers/net": 'menu "x"\n\nendmenu\n',
                "drivers/net/wireless": 'menu "x"\n\nendmenu\n',
                "drivers/net/wireless/mediatek": 'menu "x"\n\nendmenu\n',
                "drivers/media/platform/mediatek": 'menu "x"\n\nendmenu\n',
                "drivers/media/platform/mediatek/mt6899-rodin-camera": 'menu "x"\n\nendmenu\n',
                "drivers/gnss": 'menu "x"\n\nendmenu\n',
            }
            for rel, kcfg in fixtures.items():
                (tree / rel).mkdir(parents=True, exist_ok=True)
                (tree / rel / "Kconfig").write_text(kcfg)
                (tree / rel / "Makefile").write_text("# base\n")
            # Audio compile-only + CCCI: forma real pinada
            # v7.3.11 = Kbuild raiz obj-y += sound/ (Makefile
            # raiz sem sound/) + sound/Makefile com
            # obj-$(CONFIG_SND) += ... soc/ em continuacao.
            (tree / "Makefile").write_text("# base\n")
            (tree / "Kbuild").write_text(
                "obj-y\t\t\t+= sound/\n")
            snd = tree / "sound/soc/mediatek/mt6899"
            snd.mkdir(parents=True, exist_ok=True)
            (snd / "Makefile").write_text("# base\n")
            (tree / "sound/Makefile").write_text(
                "obj-$(CONFIG_SND) += core/ i2c/ usb/ \\\n"
                "\tfirewire/ soc/ virtio/\n")
            cam = (tree / "drivers/media/platform/mediatek"
                   / "mt6899-rodin-camera")
            (cam / "Makefile").write_text(
                "obj-$(CONFIG_VIDEO_MT6899_RODIN_CAMERA) "
                "+= rodin_camera.o\n")
            ccci = tree / "drivers/misc/mediatek/ccci"
            ccci.mkdir(parents=True, exist_ok=True)
            (ccci / "Makefile").write_text(
                "obj-$(CONFIG_MTK_CCCI_MT6899) += mtk-ccci-mt6899.o\n")
            # Suspend idem CCCI: o mini-build copia o fragmento
            # como suspend/Makefile antes do injetor; a fixture
            # espelha essa copia (sem ela o injetor reprova
            # fail-closed, ci-testes-b 0dcb26f).
            susp = tree / "drivers/misc/mediatek/suspend"
            susp.mkdir(parents=True, exist_ok=True)
            (susp / "Makefile").write_text(
                "obj-$(CONFIG_MTK_MT6899_SUSPEND_RODIN) "
                "+= mt6899-suspend-rodin.o\n")
            # GPS/connsys idem: mini-build copia o fragmento como
            # connectivity/Makefile; gnss/ e drivers/Makefile
            # existem na pinada (fixture espelha os tres).
            conn = tree / "drivers/misc/mediatek/connectivity"
            conn.mkdir(parents=True, exist_ok=True)
            (conn / "Makefile").write_text(
                "obj-$(CONFIG_MTK_CONNSYS_MT6899) "
                "+= mtk-connsys-mt6899.o\n")
            (tree / "drivers" / "Makefile").write_text("# base\n")
            cmd = [sys.executable,
                   str(ROOT / "scripts/ci/inject_mt6899_overlay.py"),
                   str(ROOT), td]
            for _ in range(2):  # idempotente: 2a vez nao duplica
                r = subprocess.run(cmd, capture_output=True,
                                   text=True, timeout=30)
                self.assertEqual(r.returncode, 0, r.stderr)
            mk = (tree / "drivers/pinctrl/mediatek"
                  / "Makefile").read_text().splitlines()
            for line in obj:
                self.assertEqual(mk.count(line), 1, line)
            kcfg = (tree / "drivers/pinctrl/mediatek"
                    / "Kconfig").read_text()
            self.assertEqual(kcfg.count("config PINCTRL_MT6899"), 1)
            self.assertEqual(kcfg.count("config EINT_MTK_MT6899"), 1)

    def test_mini_build_linka_image(self):
        text = read("scripts/ci/mini-build.sh")
        for etapa in ("clk-mt6899.o", "pinctrl-mt6899.o",
                      "CONFIG_COMMON_CLK_MEDIATEK=y",
                      "clk_mt6899_top_probe", "mt6899_pinctrl_probe",
                      "System.map", '" Image', "41524d64"):
            self.assertIn(etapa, text)
        self.assertNotRegex(text, r"\|\|\s*true")


if __name__ == "__main__":
    unittest.main()
