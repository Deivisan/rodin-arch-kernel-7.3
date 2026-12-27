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
SPARSE_H = (ROOT / "drivers/pinctrl/mediatek/"
            "pinctrl-mt6899-iocfg-sparse.h").read_text()
PULL_H = (ROOT / "drivers/pinctrl/mediatek/"
          "pinctrl-mt6899-iocfg-pull.h").read_text()
IOCFG_H = (ROOT / "drivers/pinctrl/mediatek/"
           "pinctrl-mt6899-iocfg.h").read_text()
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

    def test_sparse_exact(self):
        self.assertIsNone(pin.check_sparse(SPARSE_H, ORACLE, IOCFG_H))

    def test_mutant_sparse_entry(self):
        # One sparse entry drifted: pin 48 pupd s_bit 5 -> 6.
        bad = SPARSE_H.replace(
            "MT6899_FIELD_RANGE(48, 48, 10, 0x00a0, 0x10, 5, 1)",
            "MT6899_FIELD_RANGE(48, 48, 10, 0x00a0, 0x10, 6, 1)")
        self.assertNotEqual(bad, SPARSE_H)
        self.assertIsNotNone(pin.check_sparse(bad, ORACLE, IOCFG_H))

    def test_mutant_sparse_densified(self):
        # Invented entry for pin 50, which is a pu/pd pin: the
        # sparse family must not densify into the pu/pd set.
        bad = SPARSE_H.replace(
            "MT6899_FIELD_RANGE(49, 49, 10, 0x00a0, 0x10, 4, 1),",
            "MT6899_FIELD_RANGE(49, 49, 10, 0x00a0, 0x10, 4, 1),\n"
            "\tMT6899_FIELD_RANGE(50, 50, 10, 0x00a0, 0x10, 6, 1),")
        self.assertNotEqual(bad, SPARSE_H)
        self.assertIsNotNone(pin.check_sparse(bad, ORACLE, IOCFG_H))

    def test_mutant_sparse_iocfg_window(self):
        # Pin 66 lives in IOCFG window 11, not 10.
        bad = SPARSE_H.replace(
            "MT6899_FIELD_RANGE(66, 66, 11, 0x0050, 0x10, 0, 1)",
            "MT6899_FIELD_RANGE(66, 66, 10, 0x0050, 0x10, 0, 1)")
        self.assertNotEqual(bad, SPARSE_H)
        self.assertIsNotNone(pin.check_sparse(bad, ORACLE, IOCFG_H))

    def test_pull_exact(self):
        self.assertIsNone(
            pin.check_pull(PULL_H, SPARSE_H, ORACLE, IOCFG_H))

    def test_mutant_pull_entry_aliases_pd(self):
        # pu pin 0 s_addr 0x00a0 -> 0x0090 aliases pd pin 0 bit.
        bad = PULL_H.replace(
            "MT6899_FIELD_RANGE(0, 0, 14, 0x00a0, 0x10, 12, 1)",
            "MT6899_FIELD_RANGE(0, 0, 14, 0x0090, 0x10, 12, 1)", 1)
        self.assertNotEqual(bad, PULL_H)
        self.assertIsNotNone(
            pin.check_pull(bad, SPARSE_H, ORACLE, IOCFG_H))

    def test_mutant_pull_densified_into_sparse(self):
        # Pin 44 is a sparse pupd pin: pu must not claim it.
        bad = PULL_H.replace(
            "MT6899_FIELD_RANGE(43, 43, 14, 0x00a0, 0x10, 0, 1),",
            "MT6899_FIELD_RANGE(43, 43, 14, 0x00a0, 0x10, 0, 1),\n"
            "\tMT6899_FIELD_RANGE(44, 44, 10, 0x00a0, 0x10, 6, 1),", 1)
        self.assertNotEqual(bad, PULL_H)
        self.assertIsNotNone(
            pin.check_pull(bad, SPARSE_H, ORACLE, IOCFG_H))

    def test_probe_still_fail_closed(self):
        src = (ROOT / "drivers/pinctrl/mediatek/"
               "pinctrl-mt6899.c").read_text()
        self.assertIn("mt6899_pin_mode_range", src)
        self.assertIn("mt6899_pin_pupd_range", src)
        self.assertIn("mt6899_pin_pu_range", src)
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
