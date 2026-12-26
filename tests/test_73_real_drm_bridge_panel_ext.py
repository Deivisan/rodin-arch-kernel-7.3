"""Lane1865: DRM bridge/panel estrangeiro fora do rodin (NAO-FLASHABLE).

O painel real e o O10 (compatible o10_*, DTS disabled, sem driver);
nenhum bridge tem no no DTS. Os 41 simbolos abaixo (heranca seed
GKI/arm64) estavam =m (ADV7511_AUDIO =y) no defconfig e no seed, e
o mini-build exigia que sobrevivessem ao Kconfig sem nenhuma guarda
contraria. Pin "# CONFIG_X is not set" exato nos dois arquivos: se
select/default ressuscitar, o loop Kconfig do mini-build reprova.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DEFCONFIG = ROOT / "arch/arm64/configs/rodin_defconfig"
SEED = ROOT / "arch/arm64/configs/seed-off.config"
FRAGMENT = ROOT / "arch/arm64/configs/rodin-73-display-touch.config"
MINI = ROOT / "scripts/ci/mini-build.sh"
FOREIGN = (
    "DRM_DISPLAY_CONNECTOR", "DRM_I2C_NXP_TDA998X", "DRM_ITE_IT6263",
    "DRM_LONTIUM_LT8912B", "DRM_LONTIUM_LT9611", "DRM_LONTIUM_LT9611UXC",
    "DRM_LONTIUM_LT8713SX", "DRM_ITE_IT66121", "DRM_NWL_MIPI_DSI",
    "DRM_PARADE_PS8640", "DRM_SII902X", "DRM_SIMPLE_BRIDGE",
    "DRM_THINE_THC63LVD1024", "DRM_TOSHIBA_TC358767",
    "DRM_TOSHIBA_TC358768", "DRM_TI_TFP410", "DRM_TI_SN65DSI83",
    "DRM_TI_SN65DSI86", "DRM_ANALOGIX_ANX7625", "DRM_I2C_ADV7511",
    "DRM_I2C_ADV7511_AUDIO", "DRM_CDNS_DSI", "DRM_CDNS_MHDP8546",
    "DRM_PANEL_BOE_TV101WUM_NL6", "DRM_PANEL_LVDS",
    "DRM_PANEL_HIMAX_HX8279", "DRM_PANEL_HIMAX_HX83112A",
    "DRM_PANEL_HIMAX_HX83112B", "DRM_PANEL_ILITEK_ILI9882T",
    "DRM_PANEL_KHADAS_TS050", "DRM_PANEL_MANTIX_MLAF057WE51",
    "DRM_PANEL_NOVATEK_NT36672A", "DRM_PANEL_NOVATEK_NT36672E",
    "DRM_PANEL_NOVATEK_NT37801", "DRM_PANEL_RAYDIUM_RM67191",
    "DRM_PANEL_RAYDIUM_RM692E5", "DRM_PANEL_SITRONIX_ST7703",
    "DRM_PANEL_STARTEK_KD070FHFID015", "DRM_PANEL_SUMMIT",
    "DRM_PANEL_TRULY_NT35597_WQXGA", "DRM_PANEL_VISIONOX_VTDR6130",
)
PAT = re.compile(
    r"^CONFIG_DRM_(PANEL_|DISPLAY_CONNECTOR|SIMPLE_BRIDGE|I2C_|ITE_|"
    r"LONTIUM_|PARADE_|SII902X|THINE_|TOSHIBA_|TI_|ANALOGIX_|CDNS_|"
    r"NWL_)[A-Z0-9_]*=[ym]$", re.M)


class TestDrmBridgePanelExt(unittest.TestCase):
    def test_pins_exatos_defconfig_e_seed(self):
        self.assertEqual(len(FOREIGN), 41)
        for path in (DEFCONFIG, SEED):
            text = path.read_text()
            for sym in FOREIGN:
                self.assertEqual(
                    text.count(f"# CONFIG_{sym} is not set"), 1,
                    f"{path.name}: pin exato unico de {sym}")
            self.assertIsNone(PAT.search(text),
                              f"{path.name}: estrangeiro ligado")

    def test_fragmento_enxuto_sem_estrangeiro(self):
        text = FRAGMENT.read_text()
        self.assertIsNone(PAT.search(text))
        for sym in FOREIGN:
            self.assertNotIn(sym, text)

    def test_mini_build_guarda_antes_do_fetch(self):
        text = MINI.read_text()
        self.assertIn("drm-bridge-ext", text)
        self.assertIn("seed-off.config", text)
        self.assertLess(text.index("drm-bridge-ext"),
                        text.index("fetch -q --depth 1"))


if __name__ == "__main__":
    unittest.main()
