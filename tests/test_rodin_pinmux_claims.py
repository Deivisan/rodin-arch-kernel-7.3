#!/usr/bin/env python3
# SPDX-License-Identifier: (GPL-2.0 OR MIT)
"""Negative tests for scripts/check-rodin-pinmux-claims.py.

Each mutation materialises one latent double-claim (or enables a
consumer / the pio) in a temp copy of the mediatek DTS dir and must
make the checker fail; the pristine copy must pass with WARNs for
the unresolved textual claims.  NAO-FLASHABLE, source-only.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts" / "check-rodin-pinmux-claims.py"
MEDIATEK = Path("arch/arm64/boot/dts/mediatek")


class PinmuxClaimsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="pinmux-claims-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        dst = self.tmp / MEDIATEK
        dst.mkdir(parents=True)
        for src in (ROOT / MEDIATEK).glob("*.dts*"):
            shutil.copy(src, dst / src.name)
        self.pinmux = dst / "mt6899-pinmux.dtsi"

    def run_checker(self):
        return subprocess.run(
            [sys.executable, str(CHECKER), "--root", str(self.tmp)],
            capture_output=True, text=True, timeout=30)

    def mutate_pinmux(self, old, new):
        text = self.pinmux.read_text()
        self.assertIn(old, text)
        self.pinmux.write_text(text.replace(old, new, 1))

    def test_pristine_passes_with_unresolved_warns(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("pinctrl-0 zero", r.stdout)
        self.assertIn("GPIO143/144", r.stdout)  # WARN, not resolved
        self.assertIn("ANTSEL", r.stdout)
        self.assertIn("GPIO73", r.stdout)

    def test_antsel_group_double_claim_fails(self):
        self.mutate_pinmux(
            "\tmsdc2_pins: msdc2-pins {",
            "\tantsel_pins: antsel-pins {\n"
            "\t\tpinmux = <PINMUX_GPIO13__FUNC_ANT_SEL20>;\n\t};\n\n"
            "\tmsdc2_pins: msdc2-pins {")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_msdc1_cmd_on_gpio73_fails(self):
        self.mutate_pinmux("PINMUX_GPIO73__FUNC_GPIO73",
                           "PINMUX_GPIO73__FUNC_MSDC1_CMD")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_pcie_claim_on_gpio143_fails(self):
        self.mutate_pinmux(
            "\tmsdc2_pins: msdc2-pins {",
            "\tpcie0_pins: pcie0-pins {\n"
            "\t\tpinmux = <PINMUX_GPIO143__FUNC_GPIO143>;\n\t};\n\n"
            "\tmsdc2_pins: msdc2-pins {")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_duplicate_pin_fails(self):
        self.mutate_pinmux("PINMUX_GPIO208__FUNC_URXD0",
                           "PINMUX_GPIO207__FUNC_UTXD0")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_real_pinctrl0_consumer_fails(self):
        rodin = self.tmp / MEDIATEK / "mt6899-rodin.dts"
        rodin.write_text(rodin.read_text()
                         + "\n&i2c3 { pinctrl-0 = <&i2c3_pins>; };\n")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_pio_okay_fails(self):
        self.mutate_pinmux('&pio {\n\tstatus = "disabled";',
                           '&pio {\n\tstatus = "okay";')
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_raw_group_in_other_fragment_fails(self):
        # <0x900> is GPIO9 mux0 (touch IRQ, already claimed):
        # a raw cell in another fragment named no macro, so
        # every macro scan passed it before noite-0829/03.
        touch = self.tmp / MEDIATEK / "mt6899-touch-goodix.dtsi"
        touch.write_text(touch.read_text() + (
            "\n&pio {\n\tmutant_pins: mutant-pins {\n"
            "\t\tpinmux = <0x900>;\n\t};\n};\n"))
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_pinconf_in_other_fragment_fails(self):
        touch = self.tmp / MEDIATEK / "mt6899-touch-goodix.dtsi"
        touch.write_text(touch.read_text() + (
            "\n&pio {\n\tmutant_pins: mutant-pins {\n"
            "\t\tdrive-strength = <999>;\n\t\tbias-pull-up;\n"
            "\t};\n};\n"))
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_generic_pinconf_outside_old_list_fails(self):
        # Generic pinconf the old PINCONF_RE never named (and
        # drive-strength-ua, whose "-ua" defeated the \b after
        # "strength"): each passed the checker silently, valid
        # value or not; only the disabled pio probe refused it.
        for prop in ("input-enable;", "input-disable;",
                     "input-schmitt-disable;",
                     "input-debounce = <999>;",
                     "drive-open-drain;", "drive-open-source;",
                     "drive-push-pull;",
                     "drive-strength-ua = <999999>;",
                     "output-enable;", "output-disable;",
                     "output-impedance-ohms = <999>;",
                     "power-source = <999>;",
                     "low-power-enable;", "low-power-disable;",
                     "mediatek,pull-up-adv = <999>;",
                     "mediatek,pull-down-adv = <999>;"):
            with self.subTest(prop=prop):
                touch = self.tmp / MEDIATEK / "mt6899-touch-goodix.dtsi"
                orig = touch.read_text()
                touch.write_text(orig + (
                    "\n&pio {\n\tmutant_pins: mutant-pins {\n"
                    f"\t\t{prop}\n\t}};\n}};\n"))
                try:
                    self.assertNotEqual(
                        self.run_checker().returncode, 0, prop)
                finally:
                    touch.write_text(orig)

    def test_raw_cell_in_pinmux_fails(self):
        self.mutate_pinmux("PINMUX_GPIO9__FUNC_GPIO9", "0x900")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_missing_fragment_fails_closed(self):
        (self.tmp / MEDIATEK / "mt6899-pcie.dtsi").unlink()
        self.assertNotEqual(self.run_checker().returncode, 0)


if __name__ == "__main__":
    unittest.main()
