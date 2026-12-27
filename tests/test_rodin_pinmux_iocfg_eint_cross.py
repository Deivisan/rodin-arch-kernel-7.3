#!/usr/bin/env python3
"""Gate test: pinmux x pinfunc mask x IOCFG x EINT cross (HW=0).

Real staging tree must PASS; mutants inventing a function, drifting
the mask, claiming an EINT-only/gap pin wrongly or rerouting an IRQ
pin must FAIL.  RODIN_ROOT points at the tree under audit (the
lane02 staging copy; main has no drivers/arch yet).
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(os.environ.get("RODIN_ROOT") or
                    pathlib.Path(__file__).resolve().parent.parent)
CHECKER = pathlib.Path(__file__).resolve().parent.parent / \
    "scripts/check-rodin-pinmux-iocfg-eint-cross.py"
PINFUNC = "include/dt-bindings/pinctrl/mt6899-pinfunc.h"
MASK_H = "drivers/pinctrl/mediatek/pinctrl-mt6899-pinfunc.h"
IOCFG_H = "drivers/pinctrl/mediatek/pinctrl-mt6899-iocfg.h"
EINT_H = "drivers/pinctrl/mediatek/mtk-eint-mt6899.h"
PINMUX = "arch/arm64/boot/dts/mediatek/mt6899-pinmux.dtsi"
FILES = [PINFUNC, MASK_H, IOCFG_H, EINT_H, PINMUX]


def run(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True)


class CrossGate(unittest.TestCase):
    def scratch(self):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="pinmux-cross-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for f in FILES:
            dst = tmp / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / f, dst)
        return tmp

    def assertFails(self, edits):
        tmp = self.scratch()
        for rel, old, new in edits:
            p = tmp / rel
            text = p.read_text()
            self.assertIn(old, text, f"mutant anchor missing in {rel}")
            p.write_text(text.replace(old, new, 1))
        r = run(tmp)
        self.assertNotEqual(r.returncode, 0,
                            f"mutant survived: {edits} -> {r.stdout}")
        self.assertIn("FAIL", r.stderr)

    def test_real_tree_passes(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("42 pinmux claims", r.stdout)
        self.assertIn("IRQ pins [8, 9, 37]", r.stdout)

    def test_invented_function_fails(self):
        self.assertFails([(PINMUX, "PINMUX_GPIO50__FUNC_SPI1_CLK",
                           "PINMUX_GPIO50__FUNC_SPI9_CLK")])

    def test_mask_drift_fails(self):
        # GPIO0 mask 0xc9 -> 0xc8 drops the GPIO0 mux0 bit.
        self.assertFails([(MASK_H, "0xc9, 0xcb", "0xc8, 0xcb")])

    def test_pinfunc_duplicate_pin_mux_fails(self):
        self.assertFails([(PINFUNC,
                           "#define PINMUX_GPIO0__FUNC_FMI2S_LRCK "
                           "(MTK_PIN_NO(0) | 3)",
                           "#define PINMUX_GPIO0__FUNC_FMI2S_LRCK "
                           "(MTK_PIN_NO(0) | 0)")])

    def test_pinfunc_name_pin_mismatch_fails(self):
        self.assertFails([(PINFUNC,
                           "#define PINMUX_GPIO1__FUNC_GPIO1 "
                           "(MTK_PIN_NO(1) | 0)",
                           "#define PINMUX_GPIO1__FUNC_GPIO1 "
                           "(MTK_PIN_NO(2) | 0)")])

    def test_eint_only_pin_claimed_fails(self):
        self.assertFails([(PINMUX, "PINMUX_GPIO207__FUNC_UTXD0",
                           "PINMUX_GPIO253__FUNC_UTXD0")])

    def test_pin_claimed_twice_fails(self):
        self.assertFails([(PINMUX, "PINMUX_GPIO208__FUNC_URXD0",
                           "PINMUX_GPIO207__FUNC_URXD0")])

    def test_irq_pin_rerouted_fails(self):
        self.assertFails([(EINT_H, "MT6899_EINT_PIN(9, 3, 6, 1)",
                           "MT6899_EINT_PIN(9, 3, 7, 1)")])

    def test_gap_pin_gains_eint_fails(self):
        self.assertFails([(EINT_H, "MT6899_EINT_PIN(130,",
                           "MT6899_EINT_PIN(134,")])

    def test_iocfg_window_zero_fails(self):
        self.assertFails([(IOCFG_H, "14, 14, 14, 14,  6,",
                           " 0, 14, 14, 14,  6,")])

    def test_pinctrl0_consumer_fails(self):
        self.assertFails([(PINMUX, '\tstatus = "disabled";',
                           '\tstatus = "disabled";\n\tpinctrl-0 = <&uart0_pins>;')])


if __name__ == "__main__":
    unittest.main()
