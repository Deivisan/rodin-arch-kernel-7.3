#!/usr/bin/env python3
"""Host + mutant tests for LVTS raw->mC conversion. HW=0.

The header must carry no coefficient instance (none is
proven for MT6899) and the provider must never deliver a
temperature.  Mutants that swap/flip coefficients, drop a
bound or open the provider must FAIL the host test.
"""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADER = ROOT / "drivers/thermal/mt6899-lvts-convert.h"
CALIB = ROOT / "drivers/thermal/mt6899-lvts-calib.h"
GATE = ROOT / "drivers/thermal/mt6899-lvts-gate.h"
HOST = ROOT / "tests/host_test_lvts_convert.c"


def build_and_run(convert_text: str) -> subprocess.CompletedProcess:
    cc = shutil.which("cc")
    if not cc:
        raise unittest.SkipTest("cc ausente")
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "mt6899-lvts-convert.h").write_text(convert_text)
        shutil.copy(CALIB, tmp / "mt6899-lvts-calib.h")
        shutil.copy(GATE, tmp / "mt6899-lvts-gate.h")
        exe = tmp / "host_test_lvts_convert"
        build = subprocess.run(
            [cc, "-std=gnu11", "-Wall", "-Wextra", "-Werror",
             "-I", str(tmp), str(HOST), "-o", str(exe)],
            capture_output=True, text=True)
        if build.returncode != 0:
            return build
        return subprocess.run([str(exe)], capture_output=True,
                              text=True)


class LvtsConvertFailClosed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = HEADER.read_text()

    def mutant_fails(self, old: str, new: str):
        mutant = self.text.replace(old, new, 1)
        self.assertNotEqual(mutant, self.text, old)
        result = build_and_run(mutant)
        self.assertNotEqual(result.returncode, 0,
                            result.stdout + result.stderr)

    def test_real_header_host_passes(self):
        result = build_and_run(self.text)
        self.assertEqual(result.returncode, 0,
                         result.stdout + result.stderr)
        self.assertIn("LVTS-CONVERT HOST PASS", result.stdout)

    def test_kernel_stub_syntax_compiles(self):
        cc = shutil.which("cc")
        if not cc:
            self.skipTest("cc ausente")
        with tempfile.TemporaryDirectory() as tmp:
            tu = Path(tmp) / "tu.c"
            tu.write_text('#include "mt6899-lvts-convert.h"\n')
            result = subprocess.run(
                [cc, "-std=gnu11", "-Wall", "-Wextra", "-Werror",
                 "-D__KERNEL__",
                 "-I", str(ROOT / "tests/lvts-stub-include"),
                 "-I", str(ROOT / "drivers/thermal"),
                 "-fsyntax-only", str(tu)],
                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_no_coefficient_instance_or_vendor_term(self):
        code = re.sub(r"/\*.*?\*/", "", self.text, flags=re.S)
        self.assertNotIn("280000", code)
        self.assertNotIn("14437", code)
        self.assertIsNone(re.search(
            r"convert_coef\s+\w+\s*(\[\w*\])?\s*=\s*\{", code))
        self.assertNotIn("DEFAULT_COEF", code)

    def test_mutant_slope_sign_flipped_fails(self):
        self.mutant_fails("(mt6899_lvts_s64)coef->slope_num *",
                          "-(mt6899_lvts_s64)coef->slope_num *")

    def test_mutant_coefficient_swapped_fails(self):
        # Numerator/denominator swapped: 2/3 instead of 3/2.
        self.mutant_fails(
            "((mt6899_lvts_s64)coef->slope_num *\n"
            "\t\t (mt6899_lvts_s64)raw) /\n"
            "\t\t(mt6899_lvts_s64)coef->slope_den",
            "((mt6899_lvts_s64)coef->slope_den *\n"
            "\t\t (mt6899_lvts_s64)raw) /\n"
            "\t\t(mt6899_lvts_s64)coef->slope_num")

    def test_mutant_offset_sign_flipped_fails(self):
        self.mutant_fails("(mt6899_lvts_s64)coef->offset_mc +",
                          "-(mt6899_lvts_s64)coef->offset_mc +")

    def test_mutant_raw_max_bound_dropped_fails(self):
        self.mutant_fails("raw > coef->raw_max", "0")

    def test_mutant_raw_min_bound_dropped_fails(self):
        self.mutant_fails("raw < coef->raw_min", "0")

    def test_mutant_result_clamped_fails(self):
        self.mutant_fails(
            "if (result > 2147483647LL || "
            "result < -2147483647LL - 1LL)\n\t\treturn -ERANGE;",
            "if (result > 2147483647LL)\n"
            "\t\tresult = 2147483647LL;\n"
            "\tif (result < -2147483647LL - 1LL)\n"
            "\t\tresult = -2147483647LL - 1LL;")

    def test_mutant_vacuous_domain_accepted_fails(self):
        self.mutant_fails(
            "if (coef->raw_min == 0U &&\n"
            "\t    coef->raw_max == 0xffffffffU)",
            "if (0)")

    def test_mutant_constant_coef_accepted_fails(self):
        self.mutant_fails(
            "if (mt6899_lvts_convert_coef_constant(coef))",
            "if (0)")

    def test_mutant_other_channel_constant_unchecked_fails(self):
        self.mutant_fails(
            "if (mt6899_lvts_convert_coef_constant(&coefs[i]))",
            "if (0)")

    def test_mutant_provider_delivers_temperature_fails(self):
        self.mutant_fails(
            "\tret = mt6899_lvts_convert_raw_to_mc(coef, raw, "
            "&scratch);\n\tif (ret)\n\t\treturn ret;\n"
            "\treturn -ENODEV;",
            "\tret = mt6899_lvts_convert_raw_to_mc(coef, raw, "
            "&scratch);\n\tif (ret)\n\t\treturn ret;\n"
            "\t*out_mc = scratch;\n\treturn 0;")

    def test_mutant_channel_bound_dropped_fails(self):
        self.mutant_fails(
            "if (channel >= MT6899_LVTS_GATE_NUM_CHANNELS)",
            "if (0)")

    def test_mutant_single_coef_alias_accepted_fails(self):
        self.mutant_fails(
            "num_coefs != MT6899_LVTS_GATE_NUM_CHANNELS",
            "num_coefs == 0")

    def test_mutant_other_channel_coef_unchecked_fails(self):
        self.mutant_fails(
            "for (i = 0; i < MT6899_LVTS_GATE_NUM_CHANNELS; i++)",
            "for (i = channel; i <= channel; i++)")

    def test_mutant_identity_gate_skipped_fails(self):
        self.mutant_fails(
            "ret = mt6899_lvts_identity_gate(gate);",
            "ret = -ENODEV;")


if __name__ == "__main__":
    unittest.main()
