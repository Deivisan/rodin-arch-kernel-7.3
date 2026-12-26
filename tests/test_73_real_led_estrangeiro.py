#!/usr/bin/env python3
# Negativos do checker LED estrangeiro (lane 1828). NAO-FLASHABLE.
# Roda no mini-build pelo glob tests/test_73_real_*.py.
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "led_ext", ROOT / "scripts/check-rodin-led-estrangeiro-disabled.py")
led = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(led)

BASE = "\n".join(f"# {s} is not set" for s in led.ESTRANGEIROS) + "\n"


class LedEstrangeiro(unittest.TestCase):
    def test_base_passa(self):
        self.assertEqual(led.check_text(BASE), [])

    def test_defconfig_real_passa(self):
        text = (ROOT / "arch/arm64/configs/rodin_defconfig").read_text()
        self.assertEqual(led.check_text(text), [])

    def test_cada_estrangeiro_ligado_reprova(self):
        for sym in led.ESTRANGEIROS:
            for val in ("y", "m"):
                bad = BASE.replace(f"# {sym} is not set",
                                   f"{sym}={val}")
                self.assertTrue(led.check_text(bad), f"{sym}={val}")

    def test_pin_apagado_reprova(self):
        for sym in led.ESTRANGEIROS:
            bad = BASE.replace(f"# {sym} is not set\n", "")
            self.assertTrue(led.check_text(bad), sym)

    def test_pin_duplicado_e_malformado_reprovam(self):
        sym = led.ESTRANGEIROS[0]
        self.assertTrue(led.check_text(BASE + f"# {sym} is not set\n"))
        self.assertTrue(led.check_text(
            BASE.replace(f"# {sym} is not set", f"#{sym} is not set")))
        self.assertTrue(led.check_text(BASE + f"{sym}=n\n"))

    def test_aw21024_fora_do_escopo(self):
        # 1773 liga =m com no disabled; aqui nem exige nem proibe.
        self.assertEqual(
            led.check_text(BASE + "CONFIG_LEDS_AW21024=m\n"), [])


if __name__ == "__main__":
    unittest.main()
