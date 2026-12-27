#!/usr/bin/env python3
"""Checker tests + mutants for the LVTS calibration gate. HW=0."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADER = ROOT / "drivers/thermal/mt6899-lvts-calib.h"
CHECKER = ROOT / "scripts/check-lvts-calib-failclosed.py"


def run_checker(text: str) -> subprocess.CompletedProcess:
    with tempfile.NamedTemporaryFile(
            "w", suffix=".h", delete=False) as tmp:
        tmp.write(text)
        name = tmp.name
    return subprocess.run([sys.executable, str(CHECKER), name],
                          capture_output=True, text=True)


class LvtsCalibFailClosed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = HEADER.read_text()

    def test_real_header_passes(self):
        result = run_checker(self.text)
        self.assertEqual(result.returncode, 0, result.stdout)

    def test_mutant_range_check_removed_fails(self):
        mutant = self.text.replace(
            "words[i] > proof->ranges[i].max", "0")
        self.assertNotEqual(mutant, self.text)
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_enable_success_path_fails(self):
        mutant = self.text.replace(
            "\tif (ret)\n\t\treturn ret;\n\treturn -ENODEV;\n}\n\n/*\n"
            " * Coefficient extraction",
            "\tif (ret)\n\t\treturn ret;\n\treturn 0;\n}\n\n/*\n"
            " * Coefficient extraction", 1)
        self.assertNotEqual(mutant, self.text)
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_fallback_unknown_accepted_fails(self):
        mutant = self.text.replace(
            "!proof->fallback_known || proof->fallback_active",
            "proof->fallback_active")
        self.assertNotEqual(mutant, self.text)
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_cell_length_changed_fails(self):
        mutant = self.text.replace(
            "52U, 8U, 4U, 12U, 20U, 4U, 4U, 8U, 4U",
            "48U, 8U, 4U, 12U, 20U, 4U, 4U, 8U, 4U")
        self.assertNotEqual(mutant, self.text)
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_default_coefficient_fails(self):
        mutant = self.text + "\n#define DEFAULT_COEF 0\n"
        self.assertNotEqual(run_checker(mutant).returncode, 0)


if __name__ == "__main__":
    unittest.main()
