#!/usr/bin/env python3
"""Testes do gate keypad/kpd: limpo passa, mutantes falham."""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "kpd", ROOT / "scripts/check-rodin-keypad-kpd.py")
kpd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(kpd)
FRAG = (ROOT / "arch/arm64/configs/rodin-73-input-haptics.config").read_text()
DTSI = (ROOT / "arch/arm64/boot/dts/mediatek/mt6899-input-haptics.dtsi").read_text()


class KeypadKpd(unittest.TestCase):
    def test_limpo(self):
        self.assertEqual(kpd.check(FRAG, DTSI), [])

    def test_mutantes(self):
        muts = [
            (FRAG.replace("# CONFIG_KEYBOARD_MTK is not set",
                          "CONFIG_KEYBOARD_MTK=y"), DTSI),
            (FRAG.replace("# CONFIG_KEYBOARD_MATRIX is not set\n", ""), DTSI),
            (FRAG, DTSI.replace('compatible = "gpio-keys";',
                                 'compatible = "mediatek,mt6899-keypad";')),
            (FRAG, DTSI.replace('status = "disabled";\n\t};',
                                 'status = "disabled";\n\t\tvol { gpios = <&pio 1 0>;'
                                 ' linux,code = <115>; wakeup-source; };\n\t};', 1)),
            (FRAG, DTSI.replace('status = "disabled";', 'status = "okay";', 1)),
        ]
        for frag, dtsi in muts:
            self.assertTrue(kpd.check(frag, dtsi))


if __name__ == "__main__":
    unittest.main()
