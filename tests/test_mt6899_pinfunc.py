# SPDX-License-Identifier: GPL-2.0-only
"""Tests for scripts/check-mt6899-pinfunc.py (fail-closed negatives)."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-mt6899-pinfunc.py"
HEADER = ROOT / "include/dt-bindings/pinctrl/mt6899-pinfunc.h"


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

    def test_malformed_define_fails(self):
        bad = self.text + "#define PINMUX_GPIO0__FUNC_BOGUS 1234\n"
        self.assertNotEqual(run_checker(bad).returncode, 0)


if __name__ == "__main__":
    unittest.main()
