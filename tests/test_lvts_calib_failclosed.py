#!/usr/bin/env python3
"""Checker tests + mutants for the LVTS calibration gate. HW=0."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADER = ROOT / "drivers/thermal/mt6899-lvts-calib.h"
CHECKER = ROOT / "scripts/check-lvts-calib-failclosed.py"
DRIVER = ROOT / "drivers/thermal/mt6899-lvts.c"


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

    def test_mutant_sentinel_range_gate_weakened_fails(self):
        # && instead of || reopens sentinel-inclusive and
        # near-vacuous ranges; shrinking the ones bound
        # drops the saturated-word half of the gate.
        for old, new in (
                ("proof->ranges[i].min == 0U ||",
                 "proof->ranges[i].min == 0U &&"),
                ("proof->ranges[i].max == 0xffffffffU",
                 "proof->ranges[i].max == 0xfffffffeU")):
            mutant = self.text.replace(old, new)
            self.assertNotEqual(mutant, self.text, old)
            self.assertNotEqual(run_checker(mutant).returncode,
                                0, old)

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

    def test_mutant_offset_table_reintroduced_fails(self):
        mutant = self.text + (
            "\nstatic const unsigned int cell_offsets[9] = "
            "{0U, 0U, 15U, 16U, 19U, 24U, 25U, 26U, 28U};\n")
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_cumulative_offset_removed_fails(self):
        mutant = self.text.replace("first += count;", "/*x*/")
        self.assertNotEqual(mutant, self.text)
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_default_coefficient_fails(self):
        mutant = self.text + "\n#define DEFAULT_COEF 0\n"
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_probe_wiring_removed_fails(self):
        # Gate consulted by probe, not an orphan header.
        with tempfile.TemporaryDirectory() as tmp:
            header = Path(tmp) / "mt6899-lvts-calib.h"
            driver = Path(tmp) / "mt6899-lvts.c"
            header.write_text(self.text)
            mutant = DRIVER.read_text().replace(
                "mt6899_lvts_calib_enable_gate(NULL, NULL, NULL)",
                "0")
            self.assertNotEqual(mutant, DRIVER.read_text())
            driver.write_text(mutant)
            result = subprocess.run(
                [sys.executable, str(CHECKER), str(header)],
                capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0, result.stdout)
            driver.write_text(DRIVER.read_text())
            result = subprocess.run(
                [sys.executable, str(CHECKER), str(header)],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout)

    def test_mutant_out_spelling_fails(self):
        for spelling in ("*out=1;", "out[0] = 1;",
                         "memcpy(out, words, 4);"):
            mutant = self.text + "\n" + spelling + "\n"
            self.assertNotEqual(run_checker(mutant).returncode, 0,
                                spelling)

    def test_mutant_return_paren_zero_fails(self):
        mutant = self.text.replace(
            "\tif (ret)\n\t\treturn ret;\n\treturn -ENODEV;\n}\n\n/*\n"
            " * Coefficient extraction",
            "\tif (ret)\n\t\treturn ret;\n\treturn (0);\n}\n\n/*\n"
            " * Coefficient extraction", 1)
        self.assertNotEqual(mutant, self.text)
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_token_only_in_comment_fails(self):
        mutant = self.text.replace(
            "words[i] > proof->ranges[i].max", "0")
        mutant += "\n/* words[i] > proof->ranges[i].max */\n"
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_conditional_success_and_leak_fail(self):
        mutants = [
            # Coefficient leaks the raw word at the last index.
            self.text.replace(
                "\tif (ret)\n\t\treturn ret;\n\treturn -ENODEV;"
                "\n}\n\n/*\n * Per-cell coefficient",
                "\tif (ret)\n\t\treturn ret;\n"
                "\tif (index == 28U)\n"
                "\t\treturn (int)words[index];\n"
                "\treturn -ENODEV;\n}\n\n/*\n * Per-cell coefficient"),
            # Enable succeeds only for a magic first word.
            self.text.replace(
                "\tif (ret)\n\t\treturn ret;\n\treturn -ENODEV;"
                "\n}\n\n/*\n * Coefficient",
                "\tif (words && words[0] == 0x12345678U)\n"
                "\t\treturn ret == 0 ? 0 : ret;\n"
                "\tif (ret)\n\t\treturn ret;\n"
                "\treturn -ENODEV;\n}\n\n/*\n * Coefficient"),
            # Validate bypass: magic word skips every proof.
            self.text.replace(
                "\tif (!lengths || !words || !proof)\n"
                "\t\treturn -EINVAL;",
                "\tif (words && words[0] == 0x12345678U)\n"
                "\t\treturn 0;\n"
                "\tif (!lengths || !words || !proof)\n"
                "\t\treturn -EINVAL;"),
            # Offset drift assigns words to the wrong cell.
            self.text.replace("first += count;", "first += 0;"),
        ]
        for mutant in mutants:
            self.assertNotEqual(mutant, self.text)
            self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_out_write_spellings_fail(self):
        for spelling in ("out[1] = 1;", "memset(out, 0, 4);",
                         "out++;", "*++out = 1;"):
            mutant = self.text + "\n" + spelling + "\n"
            self.assertNotEqual(run_checker(mutant).returncode, 0,
                                spelling)

    def test_mutant_cell_word_bound_removed_fails(self):
        # Without the strict in-cell bound, word_in_cell ==
        # count aliases the next cell's first word.
        mutant = self.text.replace(
            "word_in_cell >=\n"
            "\t    mt6899_lvts_calib_cell_lengths[cell] / 4U", "0")
        self.assertNotEqual(mutant, self.text)
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_cell_word_bound_off_by_one_fails(self):
        mutant = self.text.replace(
            "word_in_cell >=", "word_in_cell >")
        self.assertNotEqual(mutant, self.text)
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_cell_gate_success_path_fails(self):
        mutant = self.text.replace(
            "first + word_in_cell, out);\n\treturn ret;",
            "first + word_in_cell, out);\n\treturn 0;")
        self.assertNotEqual(mutant, self.text)
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_mutant_cell_gate_delegation_removed_fails(self):
        mutant = self.text.replace(
            "ret = mt6899_lvts_calib_coefficient(lengths, words, proof,",
            "ret = -ENODEV; /*")
        self.assertNotEqual(mutant, self.text)
        self.assertNotEqual(run_checker(mutant).returncode, 0)

    def test_driver_with_calib_gate_compiles(self):
        cc = shutil.which("cc")
        if not cc:
            self.skipTest("cc ausente")
        result = subprocess.run(
            [cc, "-std=gnu11", "-Wall", "-Wextra", "-Werror",
             "-D__KERNEL__", "-I", str(ROOT / "tests/lvts-stub-include"),
             "-I", str(ROOT / "drivers/thermal"), "-fsyntax-only",
             str(DRIVER)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
