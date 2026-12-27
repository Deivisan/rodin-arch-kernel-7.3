#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""SPI HWV muxes + pin field ranges: exact tuples, mutants FAIL."""
import importlib.util
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load(name):
    spec = importlib.util.spec_from_file_location(
        name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


clk = load("check-mt6899-clk-spi-hwv")
pin = load("check-mt6899-pin-fields")
DRIVER = (ROOT / "drivers/clk/mediatek/clk-mt6899.c").read_text()
HEADER = (ROOT / "include/dt-bindings/clock/mt6899-clk.h").read_text()
FIELDS_H = (ROOT / "drivers/pinctrl/mediatek/"
            "pinctrl-mt6899-fields.h").read_text()
ORACLE = next((ROOT / "patches/rodin").glob("0013*")).read_text()


class ClkSpi(unittest.TestCase):
    def test_exact(self):
        self.assertIsNone(clk.check_texts(DRIVER, HEADER))
        self.assertIsNone(clk.oracle_check(ROOT))

    def test_mutant_parent_rate_divider(self):
        bad = DRIVER.replace('"univpll_d6_d4", "univpll", 1, 24',
                             '"univpll_d6_d4", "univpll", 1, 25')
        self.assertNotEqual(bad, DRIVER)
        self.assertIsNotNone(clk.check_texts(bad, HEADER))

    def test_mutant_parent_order(self):
        bad = DRIVER.replace('"univpll_d6_d4",\n\t"univpll_d5_d4"',
                             '"univpll_d5_d4",\n\t"univpll_d6_d4"', 1)
        self.assertNotEqual(bad, DRIVER)
        self.assertIsNotNone(clk.check_texts(bad, HEADER))

    def test_mutant_gate_shift_swapped(self):
        bad = DRIVER.replace("0, 3, 7, CLK_CFG_UPDATE,\n"
                             "\t\t\t\t      TOP_MUX_SPI1_BCLK_SHIFT",
                             "0, 3, 15, CLK_CFG_UPDATE,\n"
                             "\t\t\t\t      TOP_MUX_SPI1_BCLK_SHIFT")
        self.assertNotEqual(bad, DRIVER)
        self.assertIsNotNone(clk.check_texts(bad, HEADER))

    def test_mutant_id_renumbered(self):
        bad = HEADER.replace("CLK_TOP_SPI7_BCLK_SEL\t\t34",
                             "CLK_TOP_SPI7_BCLK_SEL\t\t35")
        self.assertNotEqual(bad, HEADER)
        self.assertIsNotNone(clk.check_texts(DRIVER, bad))

    def test_cli(self):
        r = subprocess.run([sys.executable, str(
            ROOT / "scripts/check-mt6899-clk-spi-hwv.py")],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class PinFields(unittest.TestCase):
    def test_exact(self):
        self.assertIsNone(pin.check(FIELDS_H, ORACLE))

    def test_mutant_pin_range_swapped(self):
        bad = FIELDS_H.replace("MT6899_FIELD_RANGE(8, 15, 0, 0x0310",
                               "MT6899_FIELD_RANGE(9, 15, 0, 0x0310")
        self.assertNotEqual(bad, FIELDS_H)
        self.assertIsNotNone(pin.check(bad, ORACLE))

    def test_mutant_addr_swapped(self):
        bad = FIELDS_H.replace("MT6899_FIELD_RANGE(0, 31, 0, 0x0000",
                               "MT6899_FIELD_RANGE(0, 31, 0, 0x0100")
        self.assertNotEqual(bad, FIELDS_H)
        self.assertIsNotNone(pin.check(bad, ORACLE))

    def test_mutant_width(self):
        bad = FIELDS_H.replace("0x0300, 0x10, 0, 4",
                               "0x0300, 0x10, 0, 3")
        self.assertNotEqual(bad, FIELDS_H)
        self.assertIsNotNone(pin.check(bad, ORACLE))

    def test_probe_still_fail_closed(self):
        src = (ROOT / "drivers/pinctrl/mediatek/"
               "pinctrl-mt6899.c").read_text()
        self.assertIn("mt6899_pin_mode_range", src)
        self.assertIn("return -ENODEV;", src)
        self.assertNotIn("ioremap", src.split("check_pinmux")[0]
                         .split("fields[]")[0][-2000:])

    def test_cli(self):
        r = subprocess.run([sys.executable, str(
            ROOT / "scripts/check-mt6899-pin-fields.py")],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
