#!/usr/bin/env python3
"""Gate test: pinmux/IOCFG/EINT pinned mapping (NAO-FLASHABLE).

Real tree PASS; mutants that count-only/mirror-only checkers
miss must FAIL. Pure-text mutants: no tree copies, no HW.
"""
import importlib.util
import os
import pathlib
import unittest

ROOT = pathlib.Path(os.environ.get(
    "RODIN_ROOT", pathlib.Path(__file__).resolve().parent.parent))
_checker = ROOT / "scripts/check-rodin-pinctrl-iocfg-eint-mapping.py"
if not _checker.exists():  # staging layout: checker beside tests/
    _checker = (pathlib.Path(__file__).resolve().parent.parent /
                "scripts/check-rodin-pinctrl-iocfg-eint-mapping.py")
_spec = importlib.util.spec_from_file_location("mapping", _checker)
mapping = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mapping)


def texts():
    return {k: (ROOT / v).read_text() for k, v in mapping.FILES.items()}


class MappingGate(unittest.TestCase):
    def mutant(self, edits):
        t = texts()
        for key, old, new in edits:
            self.assertIn(old, t[key], f"anchor missing in {key}")
            t[key] = t[key].replace(old, new, 1)
        return mapping.check_texts(t)

    def assertFails(self, edits, needle):
        err = self.mutant(edits)
        self.assertIsNotNone(err, f"mutant survived: {edits}")
        self.assertIn(needle, err)

    def test_real_tree_passes(self):
        self.assertIsNone(mapping.check_texts(texts()))

    def test_iocfg_window_swap_preserving_counts_fails(self):
        # pin0 14->6 and pin4 6->14: counts unchanged.
        self.assertFails(
            [("iocfg", "\t14, 14, 14, 14,  6,", "\t6, 14, 14, 14,  14,")],
            "IOCFG")

    def test_iocfg_window_out_of_range_fails(self):
        self.assertFails(
            [("iocfg", "\t14, 14, 14, 14,  6,", "\t16, 14, 14, 14,  6,")],
            "outside windows")

    def test_invalid_function_name_fails(self):
        self.assertFails(
            [("pinmux", "PINMUX_GPIO207__FUNC_UTXD0",
              "PINMUX_GPIO207__FUNC_INVENTADO9")], "funcao invalida")

    def test_renamed_function_same_pin_mux_fails(self):
        # Same (pin, mux) in pinfunc + pinmux: only the pin catches it.
        self.assertFails(
            [("pinfunc", "PINMUX_GPIO207__FUNC_UTXD0",
              "PINMUX_GPIO207__FUNC_UTXD9"),
             ("pinmux", "PINMUX_GPIO207__FUNC_UTXD0",
              "PINMUX_GPIO207__FUNC_UTXD9")], "pinfunc")

    def test_mux_out_of_range_fails(self):
        self.assertFails(
            [("pinfunc", "PINMUX_GPIO207__FUNC_UTXD0 (MTK_PIN_NO(207) | 1)",
              "PINMUX_GPIO207__FUNC_UTXD0 (MTK_PIN_NO(207) | 8)")],
            "mux 8")

    def test_mask_bit_cleared_fails(self):
        row = ("\t0x43, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03, 0x03,"
               " /* GPIO200..GPIO207 */")
        self.assertFails([("mask", row, row.replace("0x43", "0x42"))],
                         "mask")

    def test_eint_duplicate_id_fails(self):
        self.assertFails(
            [("eint_h", "MT6899_EINT_PIN(1, 3, 1, 1)",
              "MT6899_EINT_PIN(0, 3, 1, 1)"),
             ("gpio_eint", "<1 3 1 1>", "<0 3 1 1>")], "duplicado")

    def test_eint_duplicate_slot_fails(self):
        self.assertFails(
            [("eint_h", "MT6899_EINT_PIN(1, 3, 1, 1)",
              "MT6899_EINT_PIN(1, 3, 0, 1)"),
             ("gpio_eint", "<1 3 1 1>", "<1 3 0 1>")], "duplicado")

    def test_eint_id_out_of_range_fails(self):
        self.assertFails(
            [("eint_h", "MT6899_EINT_PIN(255, 4, 20, 0)",
              "MT6899_EINT_PIN(256, 4, 20, 0)"),
             ("gpio_eint", "<255 4 20 0>", "<256 4 20 0>")], "fora")

    def test_eint_gap_id_fails(self):
        self.assertFails(
            [("eint_h", "MT6899_EINT_PIN(235, 4, 0, 0)",
              "MT6899_EINT_PIN(131, 4, 0, 0)"),
             ("gpio_eint", "<235 4 0 0>", "<131 4 0 0>")], "fora")

    def test_eint_instance_out_of_range_fails(self):
        self.assertFails(
            [("eint_h", "MT6899_EINT_PIN(255, 4, 20, 0)",
              "MT6899_EINT_PIN(255, 5, 20, 0)"),
             ("gpio_eint", "<255 4 20 0>", "<255 5 20 0>")], "fora")

    def test_eint_index_out_of_range_fails(self):
        self.assertFails(
            [("eint_h", "MT6899_EINT_PIN(255, 4, 20, 0)",
              "MT6899_EINT_PIN(255, 4, 21, 0)"),
             ("gpio_eint", "<255 4 20 0>", "<255 4 21 0>")], "fora")

    def test_eint_mirrored_slot_swap_fails(self):
        # id0 (3,0) <-> id4 (1,0) in BOTH mirrors: counts, slots
        # and mirror equality all still hold; only the pin fails it.
        self.assertFails(
            [("eint_h", "MT6899_EINT_PIN(0, 3, 0, 1)",
              "MT6899_EINT_PIN(0, 1, 0, 1)"),
             ("eint_h", "MT6899_EINT_PIN(4, 1, 0, 1)",
              "MT6899_EINT_PIN(4, 3, 0, 1)"),
             ("gpio_eint", "<0 3 0 1>", "<0 1 0 1>"),
             ("gpio_eint", "<4 1 0 1>", "<4 3 0 1>")],
            "EINT tuple mapping drift")

if __name__ == "__main__":
    unittest.main(verbosity=2)
