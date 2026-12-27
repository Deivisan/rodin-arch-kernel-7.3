#!/usr/bin/env python3
"""Gate test: IOCFG x EINT sparse partition (NAO-FLASHABLE, HW=0).

Real tree must PASS; every mutant that invents the missing half
of a sparse domain or enables a node without proof must FAIL.
Extension noite-0312 lane03: window/scalar fields around the
sparse tables (IOCFG bases, EINT instances, debounce steps,
register offsets, sysirq/touch defines) are pinned cross-file;
each drift mutant below passed every checker before.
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
    "drivers/pinctrl/mediatek/pinctrl-mt6899.h",
    "drivers/pinctrl/mediatek/mtk-eint-mt6899.h",
    "arch/arm64/boot/dts/mediatek/mt6899-gpio-eint.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-pinmux.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
    "include/dt-bindings/pinctrl/mt6899-pinfunc.h",
]
IOCFG, PINCTRL_H, EINT_H, GPIO_EINT, PINMUX, DTSI, _PINFUNC = FILES


def run(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True)


class SparseGate(unittest.TestCase):
    def staging(self):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="iocfg-eint-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for f in FILES:
            dst = tmp / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / f, dst)
        return tmp

    def mutant(self, rel, old, new, count=1):
        tmp = self.staging()
        p = tmp / rel
        text = p.read_text()
        self.assertIn(old, text, f"mutant anchor missing in {rel}")
        p.write_text(text.replace(old, new, count))
        return run(tmp)

    def assertFails(self, rel, old, new, needle="FAIL"):
        r = self.mutant(rel, old, new)
        self.assertNotEqual(r.returncode, 0,
                            f"mutant survived: {old!r} -> {new!r}")
        self.assertIn(needle, r.stderr)

    def test_real_tree_passes(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("131 both / 104 IOCFG-only / 21 EINT-only",
                      r.stdout)
        self.assertIn("16 IOCFG + 5 EINT windows", r.stdout)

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
        tmp = self.staging()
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
        tmp = self.staging()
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

    # --- noite-0312 lane03: window/scalar drift mutants.  Each
    # passed every checker (incl. the C validator, which only
    # checks monotonic debounce + per-instance counts) before.
    def test_iocfg_base_addr_drift_fails(self):
        self.assertFails(PINCTRL_H, '{ "iocfg_tm2",\t0x11f60000 }',
                         '{ "iocfg_tm2",\t0x11f70000 }',
                         "IOCFG/pio: header bases")

    def test_iocfg_reg_names_swap_fails(self):
        self.assertFails(DTSI, '"iocfg_tm1", "iocfg_tm2"',
                         '"iocfg_tm2", "iocfg_tm1"',
                         "IOCFG/pio: header names")

    def test_iocfg_npins_drift_fails(self):
        self.assertFails(PINCTRL_H, "#define MT6899_NPINS\t\t235",
                         "#define MT6899_NPINS\t\t256",
                         "MT6899_NPINS")

    def test_eint_instance_base_drift_fails(self):
        self.assertFails(EINT_H, '{ "eint-c", 0x1c01e000, 21, 20 }',
                         '{ "eint-c", 0x1c01f000, 21, 20 }',
                         "EINT: header bases")

    def test_eint_window_size_drift_fails(self):
        self.assertFails(GPIO_EINT, "<0 0x1c01e000 0 0x1000>",
                         "<0 0x1c01e000 0 0x2000>",
                         "EINT: header bases")

    def test_eint_max_index_drift_fails(self):
        self.assertFails(EINT_H, '{ "eint-c", 0x1c01e000, 21, 20 }',
                         '{ "eint-c", 0x1c01e000, 21, 19 }',
                         "pins/max_index")

    def test_eint_iocfg_window_collision_fails(self):
        # Move eint-c onto iocfg_tm2 in BOTH mirrors: each
        # single-domain check still agrees with itself.
        tmp = self.staging()
        h = tmp / EINT_H
        h.write_text(h.read_text().replace(
            '{ "eint-c", 0x1c01e000, 21, 20 }',
            '{ "eint-c", 0x11f60000, 21, 20 }'))
        d = tmp / GPIO_EINT
        d.write_text(d.read_text().replace(
            "<0 0x1c01e000 0 0x1000>", "<0 0x11f60000 0 0x1000>"))
        r = run(tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("window collision", r.stderr)

    def test_debounce_step_drift_fails(self):
        # Still strictly increasing: C validator would pass.
        self.assertFails(EINT_H, "\t156, 313, 625,",
                         "\t157, 313, 625,", "debounce_time drift")

    def test_reg_offset_swap_fails(self):
        self.assertFails(EINT_H,
                         "#define MT6899_EINT_REG_MASK\t\t0x080",
                         "#define MT6899_EINT_REG_MASK\t\t0x140",
                         "REG offsets drift")

    def test_sysirq_define_drift_fails(self):
        self.assertFails(EINT_H,
                         "#define MT6899_EINT_SYSIRQ_SPI\t\t910",
                         "#define MT6899_EINT_SYSIRQ_SPI\t\t911",
                         "SYSIRQ")

    def test_touch_id_drift_fails(self):
        self.assertFails(EINT_H,
                         "#define MT6899_EINT_TOUCH_ID\t\t9",
                         "#define MT6899_EINT_TOUCH_ID\t\t10",
                         "TOUCH_ID")


if __name__ == "__main__":
    unittest.main(verbosity=2)
