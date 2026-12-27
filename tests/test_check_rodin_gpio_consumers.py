#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Testes do check-rodin-gpio-consumers (caca6 lane06). HW=0."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-gpio-consumers.py"
BASE = {
    "mt6899.dtsi": "pio: pinctrl@10005000 { #gpio-cells = <2>; };\n",
    "mt6899-pinmux.dtsi": (
        "&pio { display-gpio-pins { pinmux = "
        "<PINMUX_GPIO41__FUNC_GPIO41>, <PINMUX_GPIO64__FUNC_GPIO64>; }; "
        "spi2-pins { pinmux = <PINMUX_GPIO11__FUNC_SPI2_CLK>; }; };\n"),
    "mt6899-rodin.dts": (
        "&panel { reset-gpios = <&pio 41 GPIO_ACTIVE_LOW>; "
        "enable-gpios = <&pio 64 0>; };\n"),
}


def run(extra):
    with tempfile.TemporaryDirectory() as td:
        dts = Path(td) / "arch/arm64/boot/dts/mediatek"
        dts.mkdir(parents=True)
        for name, text in {**BASE, **extra}.items():
            (dts / name).write_text(text)
        return subprocess.run(
            [sys.executable, str(CHECKER), "--root", td],
            capture_output=True, text=True)


class GpioConsumersTest(unittest.TestCase):
    def assertFails(self, extra, needle):
        r = run(extra)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(needle, r.stderr)

    def test_limpo_passa(self):
        r = run({})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_flags_vendor(self):
        self.assertFails(
            {"mt6899-touch-goodix.dtsi":
             "&t { goodix,irq-gpio = <&pio 9 0x2008>; };\n"},
            "fora da mask mainline")

    def test_aridade_uma_cell(self):
        self.assertFails(
            {"mt6899-touch-goodix.dtsi":
             "&t { reset-gpios = <&pio 134>; };\n"}, "#gpio-cells=2")

    def test_pino_fora_da_faixa_e_od_os(self):
        self.assertFails(
            {"mt6899-x.dtsi": "&x { enable-gpios = <&pio 999 0>; };\n"},
            "fora de 0..234")
        self.assertFails(
            {"mt6899-x.dtsi":
             "&x { enable-gpios = <&pio 100 "
             "(GPIO_OPEN_DRAIN | GPIO_OPEN_SOURCE)>; };\n"},
            "OPEN_DRAIN|GPIO_OPEN_SOURCE")

    def test_gpio_names_dup_e_divergente(self):
        self.assertFails(
            {"mt6899-x.dtsi":
             '&x { gpios = <&pio 100 0>, <&pio 101 0>; '
             'gpio-names = "a", "a"; };\n'}, "gpio-names duplicado")
        self.assertFails(
            {"mt6899-x.dtsi":
             '&x { gpios = <&pio 100 0>; gpio-names = "a", "b"; };\n'},
            "gpio-names=2 != gpios=1")

    def test_pinctrl_names_despareado(self):
        self.assertFails(
            {"mt6899-x.dtsi":
             '&x { pinctrl-names = "default", "sleep"; '
             "pinctrl-0 = <&a>; };\n"}, "pinctrl-names=2 != pinctrl-N=1")
        self.assertFails(
            {"mt6899-x.dtsi": "&x { pinctrl-1 = <&a>; };\n"},
            "sem pinctrl-names")

    def test_hog_conflito_e_fora_do_pio(self):
        self.assertFails(
            {"mt6899-x.dtsi":
             "&pio { hog { gpio-hog; gpios = <41 0>; output-low; }; };\n"},
            "ja reivindicado")
        self.assertFails(
            {"mt6899-x.dtsi":
             "&x { hog { gpio-hog; gpios = <100 0>; output-low; }; };\n"},
            "gpio-hog fora de &pio")

    def test_dup_entre_fragmentos_e_mux_nao_gpio(self):
        self.assertFails(
            {"mt6899-x.dtsi": "&x { reset-gpios = <&pio 41 0>; };\n"},
            "ja reivindicado")
        self.assertFails(
            {"mt6899-x.dtsi": "&x { cs-gpios = <&pio 11 0>; };\n"},
            "muxado p/ SPI2_CLK")


if __name__ == "__main__":
    unittest.main()
