#!/usr/bin/env python3
"""Gate test: IOCFG x EINT sparse partition (NAO-FLASHABLE, HW=0).

Real tree must PASS; every mutant that invents the missing half
of a sparse domain or enables a node without proof must FAIL.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(os.environ.get(
    "RODIN_ROOT", pathlib.Path(__file__).resolve().parent.parent))
CHECKER = pathlib.Path(__file__).resolve().parent.parent / \
    "scripts/check-rodin-iocfg-eint-sparse.py"
FILES = [
    "drivers/pinctrl/mediatek/pinctrl-mt6899-iocfg.h",
    "drivers/pinctrl/mediatek/mtk-eint-mt6899.h",
    "arch/arm64/boot/dts/mediatek/mt6899-gpio-eint.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-pinmux.dtsi",
    "include/dt-bindings/pinctrl/mt6899-pinfunc.h",
]
IOCFG, EINT_H, GPIO_EINT, PINMUX, _PINFUNC = FILES


def run(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True)


class SparseGate(unittest.TestCase):
    def mutant(self, rel, old, new, count=1):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="iocfg-eint-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for f in FILES:
            dst = tmp / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / f, dst)
        p = tmp / rel
        text = p.read_text()
        self.assertIn(old, text, f"mutant anchor missing in {rel}")
        p.write_text(text.replace(old, new, count))
        return run(tmp)

    def assertFails(self, rel, old, new):
        r = self.mutant(rel, old, new)
        self.assertNotEqual(r.returncode, 0,
                            f"mutant survived: {old!r} -> {new!r}")
        self.assertIn("FAIL", r.stderr)

    def test_real_tree_passes(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("131 both / 104 IOCFG-only / 21 EINT-only",
                      r.stdout)

    def test_enable_eint_without_proof_fails(self):
        self.assertFails(GPIO_EINT, 'status = "disabled";',
                         'status = "okay";')

    def test_enable_pio_without_proof_fails(self):
        self.assertFails(PINMUX, 'status = "disabled";',
                         'status = "okay";')

    def test_invent_eint_for_gap_pin_fails(self):
        # Pin 131 is IOCFG-only; giving it an EINT tuple in BOTH
        # mirrors (so mirror equality still holds) must fail the
        # sparse partition itself, not just the mirror check.
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="iocfg-eint-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for f in FILES:
            dst = tmp / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / f, dst)
        d = tmp / GPIO_EINT
        d.write_text(d.read_text().replace("<235 4 0 0>", "<131 4 0 0>"))
        h = tmp / EINT_H
        h.write_text(h.read_text().replace(
            "MT6899_EINT_PIN(235, 4, 0, 0)", "MT6899_EINT_PIN(131, 4, 0, 0)"))
        r = run(tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("gap ids present: [131]", r.stderr)

    def test_invent_pinmux_for_eint_only_pin_fails(self):
        self.assertFails(
            PINMUX, "PINMUX_GPIO207__FUNC_UTXD0",
            "PINMUX_GPIO240__FUNC_UTXD0")

    def test_invent_iocfg_entry_fails(self):
        # Appending a 236th IOCFG entry (for EINT-only pin 235).
        self.assertFails(IOCFG, "\t15, 15, 10,  9,  9,",
                         "\t15, 15, 10,  9,  9,  9,")

    def test_invent_bias_fails(self):
        self.assertFails(PINMUX, "pinmux = <PINMUX_GPIO207__FUNC_UTXD0>,",
                         "bias-pull-up;\n\t\tpinmux = "
                         "<PINMUX_GPIO207__FUNC_UTXD0>,")

    def test_pinmux_consumer_fails(self):
        self.assertFails(PINMUX, "uart0_pins: uart0-pins {",
                         "uart0_pins: uart0-pins {\n\t\tpinctrl-0 = "
                         "<&uart0_pins>;")

    def test_duplicate_pin_claim_fails(self):
        self.assertFails(PINMUX, "PINMUX_GPIO208__FUNC_URXD0",
                         "PINMUX_GPIO207__FUNC_URXD0")

    def test_bitmap_gap_bit_fails(self):
        self.assertFails(EINT_H, "0x0000000000000007ULL",
                         "0x000000000000000fULL")

    def test_debounce_beyond_34_fails(self):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="iocfg-eint-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for f in FILES:
            dst = tmp / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / f, dst)
        d = tmp / GPIO_EINT
        d.write_text(d.read_text().replace("<35 1 7 0>", "<35 1 7 1>"))
        h = tmp / EINT_H
        h.write_text(h.read_text().replace(
            "MT6899_EINT_PIN(35, 1, 7, 0)", "MT6899_EINT_PIN(35, 1, 7, 1)"))
        r = run(tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("debounce", r.stderr)

    # --- fail-open mutants found noite-2242 lane02: each of
    # these PASSED the gate before the hardening.
    def test_invented_func_name_fails(self):
        self.assertFails(PINMUX, "PINMUX_GPIO207__FUNC_UTXD0",
                         "PINMUX_GPIO207__FUNC_INVENTADO9")

    def test_raw_numeric_pinmux_cell_fails(self):
        self.assertFails(PINMUX, "<PINMUX_GPIO207__FUNC_UTXD0>",
                         "<0xcf01>")

    def test_mediatek_eint_wiring_fails(self):
        self.assertFails(PINMUX, "&pio {\n\tstatus",
                         "&pio {\n\tmediatek,eint = <&eint>;\n\tstatus")

    def test_gpio_controller_wiring_fails(self):
        self.assertFails(
            GPIO_EINT, 'compatible = "mediatek,gpio";',
            'compatible = "mediatek,gpio";\n\t\tgpio-controller;'
            ' #gpio-cells = <2>;')

    def test_status_okay_no_space_fails(self):
        # Extra okay node beside the disabled one, no spaces:
        # exact-string status check used to miss this.
        self.assertFails(PINMUX, 'status = "disabled";',
                         'status = "disabled";\n\tstatus="okay";')


if __name__ == "__main__":
    unittest.main(verbosity=2)
