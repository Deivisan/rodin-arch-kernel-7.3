"""Backlight estrangeiro residual rodin 7.3 (NAO-FLASHABLE, HW=0).

QCOM_WLED (PMIC Qualcomm), LP855X (CI TI) e CROS_KBD_LED_BACKLIGHT
(ChromeOS EC) nao sao pecas do rodin (MT6899), nao tem no no DTS e
vinham =m por heranca do seed GKI, sem pin no fragmento display/touch
e sem guarda em checker nenhum. Fail-closed: off explicito identico
em defconfig, seed-off (espelho) e fragmento; genericos PWM/GPIO
ficam (provider-agnosticos, sem no inventado).
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXT = ("BACKLIGHT_QCOM_WLED", "BACKLIGHT_LP855X",
       "CROS_KBD_LED_BACKLIGHT")
SOURCES = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/seed-off.config",
           "arch/arm64/configs/rodin-73-display-touch.config")


def values(text, sym):
    # Linha exata ancorada: pin em comentario nao conta.
    return [m or "n" for m in re.findall(
        rf"^(?:CONFIG_{sym}=(.*)|# CONFIG_{sym} is not set)$",
        text, re.M)]


class TestBacklightExt(unittest.TestCase):
    def test_estrangeiros_off_explicito_nas_tres_fontes(self):
        for rel in SOURCES:
            text = (ROOT / rel).read_text()
            for sym in EXT:
                self.assertEqual(values(text, sym), ["n"],
                                 f"{rel}: {sym} != off explicito unico")

    def test_genericos_intactos_e_sem_no_inventado(self):
        defc = (ROOT / SOURCES[0]).read_text()
        self.assertEqual(values(defc, "BACKLIGHT_PWM"), ["n"])
        self.assertEqual(values(defc, "BACKLIGHT_GPIO"), ["n"])
        dts = "".join(p.read_text() for p in sorted(
            (ROOT / "arch/arm64/boot/dts/mediatek").glob("mt6899*.dts*")))
        self.assertIsNone(re.search(r"backlight|wled|lp855", dts, re.I))

    def test_guarda_ligada_no_checker_e_no_mini_build(self):
        chk = (ROOT / "scripts/check_defconfig_display_touch.py").read_text()
        for sym in EXT:
            self.assertIn(f'"{sym}": "n"', chk)
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check_defconfig_display_touch.py", mini)


if __name__ == "__main__":
    unittest.main()
