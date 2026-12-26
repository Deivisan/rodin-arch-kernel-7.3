"""Orch3-07: fonte unica defconfig display/touch (NAO-FLASHABLE).

Positivo na arvore real + negativos mutando copia minima em tmp:
cada mutacao tem que derrubar o checker (fail-closed).
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check_defconfig_display_touch.py"
CFG = "arch/arm64/configs"


def run(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=60)


class TestDefconfigDisplayTouch(unittest.TestCase):
    def test_arvore_real_pass(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("OK", r.stdout)

    def _mutant(self, mutate):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / CFG).mkdir(parents=True)
        for name in ("rodin_defconfig", "seed-off.config",
                     "rodin-73-display-touch.config"):
            shutil.copy(ROOT / CFG / name, tmp / CFG / name)
        mutate(tmp)
        r = run(tmp)
        self.assertNotEqual(r.returncode, 0, "mutacao passou: " + r.stdout)
        return r.stderr

    def _edit(self, tmp, name, old, new):
        p = tmp / CFG / name
        t = p.read_text()
        self.assertIn(old, t)
        p.write_text(t.replace(old, new, 1))

    def test_goodix_legado_y_volta(self):
        err = self._mutant(lambda tmp: self._edit(
            tmp, "rodin_defconfig",
            "# CONFIG_TOUCHSCREEN_GOODIX is not set",
            "CONFIG_TOUCHSCREEN_GOODIX=y"))
        self.assertIn("TOUCHSCREEN_GOODIX", err)

    def test_goodix_legado_m_tambem_barra(self):
        self._mutant(lambda tmp: self._edit(
            tmp, "rodin-73-display-touch.config",
            "# CONFIG_TOUCHSCREEN_GOODIX is not set",
            "CONFIG_TOUCHSCREEN_GOODIX=m"))

    def test_berlin_spi_builtin_barra(self):
        self._mutant(lambda tmp: self._edit(
            tmp, "rodin_defconfig",
            "CONFIG_TOUCHSCREEN_GOODIX_BERLIN_SPI=m",
            "CONFIG_TOUCHSCREEN_GOODIX_BERLIN_SPI=y"))

    def test_berlin_i2c_ligado_barra(self):
        self._mutant(lambda tmp: self._edit(
            tmp, "rodin-73-display-touch.config",
            "# CONFIG_TOUCHSCREEN_GOODIX_BERLIN_I2C is not set",
            "CONFIG_TOUCHSCREEN_GOODIX_BERLIN_I2C=m"))

    def test_fragmento_substituido_volta(self):
        def mut(tmp):
            (tmp / CFG / "rodin-73-mipi-pll.config").write_text(
                "# CONFIG_PHY_MTK_MIPI_DPHY_MT6899 is not set\n")
        self.assertIn("substituido", self._mutant(mut))

    def test_simbolo_local_no_defconfig_barra(self):
        def mut(tmp):
            p = tmp / CFG / "rodin_defconfig"
            p.write_text(p.read_text().replace("CONFIG_LEDS_AW21024=m", "CONFIG_LEDS_AW21024=y", 1))
        self.assertIn("local", self._mutant(mut))

    def test_promptless_direto_barra(self):
        def mut(tmp):
            p = tmp / CFG / "rodin-73-display-touch.config"
            p.write_text(p.read_text()
                         + "CONFIG_TOUCHSCREEN_GOODIX_BERLIN_CORE=m\n")
        self.assertIn("promptless", self._mutant(mut))

    def test_dsi_ligado_barra(self):
        self._mutant(lambda tmp: self._edit(
            tmp, "rodin-73-display-touch.config",
            "# CONFIG_DRM_MEDIATEK_DSI_MT6899 is not set",
            "CONFIG_DRM_MEDIATEK_DSI_MT6899=m"))

    def test_duplicado_no_fragmento_barra(self):
        def mut(tmp):
            p = tmp / CFG / "rodin-73-display-touch.config"
            p.write_text(p.read_text() + "CONFIG_LEDS_AW21024=m\n")
        self.assertIn("duplicado", self._mutant(mut))

    def test_divergencia_fontes_barra(self):
        # Fragmento diz FT3683G=y (touch built-in) vs contrato =m.
        self._mutant(lambda tmp: self._edit(
            tmp, "rodin-73-display-touch.config",
            "CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m",
            "CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=y"))


if __name__ == "__main__":
    unittest.main()
