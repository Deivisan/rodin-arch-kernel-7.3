# SPDX-License-Identifier: GPL-2.0-only
"""Tests for scripts/check-mt6899-pinfunc.py (fail-closed negatives)."""

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-mt6899-pinfunc.py"
HEADER = ROOT / "include/dt-bindings/pinctrl/mt6899-pinfunc.h"
MASK = ROOT / "drivers/pinctrl/mediatek/pinctrl-mt6899-pinfunc.h"
PINMUX = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-pinmux.dtsi"


def run_checker(text):
    with tempfile.NamedTemporaryFile(
        "w", suffix=".h", delete=False
    ) as fh:
        fh.write(text)
        name = fh.name
    try:
        return subprocess.run(
            [sys.executable, str(CHECKER), name],
            capture_output=True, text=True, timeout=30,
        )
    finally:
        Path(name).unlink(missing_ok=True)


def group_errors(dtsi, header):
    """Mirror of probe group rules for the shipped DTS groups.

    dtc alone accepts a duplicate pin claim, a raw out-of-range
    cell and an unmeasured bias property; these are the mutations
    mt6899_pinctrl_check_pinmux_groups() refuses at probe time.
    """
    defined = set(re.findall(r"#define (PINMUX_GPIO\d+__FUNC_[A-Z0-9_]+) ",
                             header))
    body = re.sub(r"/\*.*?\*/", "", dtsi, flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    errors, claimed = [], {}
    for label, group in re.findall(r"(\w+):\s*[\w-]+\s*\{(.*?)\};",
                                   body, re.S):
        for prop in re.findall(r"^\s*([\w,-]+)\s*(?:=|;)", group, re.M):
            if prop != "pinmux":
                errors.append(f"{label}: unmeasured property {prop}")
        cells = re.search(r"pinmux\s*=\s*(.*?);", group, re.S)
        if not cells:
            errors.append(f"{label}: pinmux missing")
            continue
        for sym in re.findall(r"PINMUX_GPIO\d+__FUNC_[A-Z0-9_]+",
                              cells.group(1)):
            if sym not in defined:
                errors.append(f"{label}: {sym} not in vendor table")
            pin = int(re.match(r"PINMUX_GPIO(\d+)__", sym).group(1))
            if pin in claimed:
                errors.append(f"GPIO{pin} claimed by {claimed[pin]} and {label}")
            claimed[pin] = label
        for raw in re.findall(r"<\s*(0x[0-9a-fA-F]+|\d+)\s*>",
                              cells.group(1)):
            errors.append(f"{label}: raw pinmux cell {raw}, use PINMUX_*")
    return errors


class PinfuncTableTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = HEADER.read_text()

    def test_real_header_passes(self):
        r = run_checker(self.text)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('"defines": 1035', r.stdout)

    def test_empty_fails(self):
        self.assertNotEqual(run_checker("").returncode, 0)

    def test_duplicate_symbol_fails(self):
        bad = self.text + "#define PINMUX_GPIO0__FUNC_GPIO0 (MTK_PIN_NO(0) | 0)\n"
        self.assertNotEqual(run_checker(bad).returncode, 0)

    def test_mux_out_of_range_fails(self):
        bad = self.text.replace(
            "PINMUX_GPIO0__FUNC_DBG_MON_B25 (MTK_PIN_NO(0) | 7)",
            "PINMUX_GPIO0__FUNC_DBG_MON_B25 (MTK_PIN_NO(0) | 8)",
        )
        self.assertNotEqual(bad, self.text)
        self.assertNotEqual(run_checker(bad).returncode, 0)

    def test_name_pin_mismatch_fails(self):
        bad = self.text.replace(
            "PINMUX_GPIO9__FUNC_URTS3 (MTK_PIN_NO(9) | 2)",
            "PINMUX_GPIO9__FUNC_URTS3 (MTK_PIN_NO(8) | 2)",
        )
        self.assertNotEqual(bad, self.text)
        self.assertNotEqual(run_checker(bad).returncode, 0)

    def test_missing_func0_fails(self):
        bad = self.text.replace(
            "#define PINMUX_GPIO7__FUNC_GPIO7 (MTK_PIN_NO(7) | 0)\n", ""
        )
        self.assertNotEqual(bad, self.text)
        self.assertNotEqual(run_checker(bad).returncode, 0)

    def test_invented_vendor_gap_fails(self):
        bad = self.text + (
            "#define PINMUX_GPIO143__FUNC_PCIE_PERSTN (MTK_PIN_NO(143) | 1)\n"
        )
        self.assertNotEqual(run_checker(bad).returncode, 0)

    def _run_with_mask(self, mask_text):
        with tempfile.NamedTemporaryFile(
            "w", suffix=".h", delete=False
        ) as fh:
            fh.write(mask_text)
            name = fh.name
        try:
            return subprocess.run(
                [sys.executable, str(CHECKER), str(HEADER), name],
                capture_output=True, text=True, timeout=30,
            )
        finally:
            Path(name).unlink(missing_ok=True)

    def test_real_mask_passes(self):
        r = self._run_with_mask(MASK.read_text())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('"mask_entries": 235', r.stdout)

    def test_mask_invented_function_fails(self):
        # GPIO7 offers only mux0 in the vendor table (mask 0x01);
        # flipping in mux1 invents a function probe would accept.
        bad = MASK.read_text().replace("0x01,", "0x03,", 1)
        self.assertNotEqual(bad, MASK.read_text())
        self.assertNotEqual(self._run_with_mask(bad).returncode, 0)

    def test_mask_dropped_entry_fails(self):
        bad = MASK.read_text().replace("0x01, ", "", 1)
        self.assertNotEqual(self._run_with_mask(bad).returncode, 0)

    def test_shipped_pinmux_groups_pass(self):
        self.assertEqual(group_errors(PINMUX.read_text(), self.text), [])

    def test_group_duplicate_claim_fails(self):
        bad = PINMUX.read_text().replace(
            "PINMUX_GPIO207__FUNC_UTXD0", "PINMUX_GPIO208__FUNC_URXD0")
        self.assertTrue(group_errors(bad, self.text))

    def test_group_raw_bogus_cell_fails(self):
        # pin 999, mux 8: dtc compiles this happily.
        bad = PINMUX.read_text().replace(
            "<PINMUX_GPIO207__FUNC_UTXD0>", "<0x3e708>")
        self.assertTrue(group_errors(bad, self.text))

    def test_group_bias_property_fails(self):
        bad = PINMUX.read_text().replace(
            "uart0_pins: uart0-pins {",
            "uart0_pins: uart0-pins {\n\t\tbias-pull-up;")
        self.assertTrue(group_errors(bad, self.text))

    def test_malformed_define_fails(self):
        bad = self.text + "#define PINMUX_GPIO0__FUNC_BOGUS 1234\n"
        self.assertNotEqual(run_checker(bad).returncode, 0)


if __name__ == "__main__":
    unittest.main()
