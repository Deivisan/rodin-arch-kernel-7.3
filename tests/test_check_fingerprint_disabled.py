#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for check_fingerprint_disabled.py (fail-closed, no enroll).

Positive: the real consolidated DTS passes; prohibition comments
mentioning enroll/okay/TEE do not trip the checker.
Negative: every mutation is applied to a throwaway copy of the DTS
tree in a temp dir and must be rejected (rc != 0 with FAIL).
RODIN_73_SRC overrides the source tree (staging runs); by default
the repo layout (tests/ sibling of arch/, scripts/, include/) is used.
Run: python3 -m unittest -v test_check_fingerprint_disabled
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKER = HERE.parent / "scripts" / "check_fingerprint_disabled.py"
SRC = Path(os.environ.get("RODIN_73_SRC", HERE.parent))
MEDIATEK = SRC / "arch" / "arm64" / "boot" / "dts" / "mediatek"
PINFUNC = SRC / "include" / "dt-bindings" / "pinctrl" / "mt6899-pinfunc.h"


def run_checker(dts=None):
    cmd = [sys.executable, str(CHECKER)] + ([str(dts)] if dts else [])
    return subprocess.run(cmd, capture_output=True, text=True, timeout=60)


class CheckerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="orch73-06-fprint-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.dst = self.tmp / "arch" / "arm64" / "boot" / "dts" / "mediatek"
        self.dst.mkdir(parents=True)
        for f in MEDIATEK.iterdir():
            if f.suffix in (".dts", ".dtsi"):
                shutil.copy2(f, self.dst / f.name)
        hdr = self.tmp / "include" / "dt-bindings" / "pinctrl"
        hdr.mkdir(parents=True)
        shutil.copy2(PINFUNC, hdr / PINFUNC.name)
        self.rodin = self.dst / "mt6899-rodin.dts"
        self.fprint = self.dst / "mt6899-fingerprint.dtsi"

    def append_rodin(self, text):
        self.rodin.write_text(self.rodin.read_text() + text)

    def mutate(self, path, old, new, count=1):
        text = path.read_text()
        self.assertIn(old, text, f"mutation anchor missing in {path.name}")
        path.write_text(text.replace(old, new, count))

    def assert_rejected(self, why):
        r = run_checker(self.rodin)
        self.assertNotEqual(r.returncode, 0,
                            f"{why}: checker passed\n{r.stdout}{r.stderr}")
        self.assertIn("FAIL", r.stdout, f"{why}: no FAIL line\n{r.stdout}")

    # ---- positive -------------------------------------------------
    def test_real_consolidated_dts_passes(self):
        r = run_checker(self.rodin)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS", r.stdout)
        for label in ("xiaomi_fingerprint", "goodix_fp", "spi2"):
            self.assertIn(f"{label} (", r.stdout)

    def test_prohibition_comments_do_not_trip(self):
        self.append_rodin("\n/* never enroll, never okay, no mitee/TEE, "
                          "no DL0 for fingerprint */\n")
        r = run_checker(self.rodin)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    # ---- flip to okay / ok, each node, both layers ----------------
    def test_flip_board_override_okay_rejected(self):
        for label in ("xiaomi_fingerprint", "goodix_fp", "spi2"):
            with self.subTest(label=label):
                self.setUp()
                self.append_rodin(f'\n&{label} {{\n\tstatus = "okay";\n}};\n')
                self.assert_rejected(f"&{label} okay")

    def test_flip_ok_alias_rejected(self):
        # DT alias "ok" enables the node but a naive okay-counter
        # (build-rodin-dtb.sh before this lane) would not count it.
        self.append_rodin('\n&goodix_fp {\n\tstatus = "ok";\n};\n')
        self.assert_rejected('status = "ok" alias')

    def test_flip_definition_okay_rejected(self):
        self.mutate(self.fprint,
                    'compatible = "xiaomi,xiaomi-fp";',
                    'compatible = "xiaomi,xiaomi-fp";\n\t\t\tstatus = "okay";')
        self.assert_rejected("definition-layer okay")

    def test_missing_board_override_rejected(self):
        self.mutate(self.rodin,
                    '&spi2 {\n\tstatus = "disabled";\n};', "")
        self.assert_rejected("board override deleted (defence in depth)")

    def test_missing_status_rejected(self):
        # No status at all = enabled by DT default.
        self.mutate(self.fprint,
                    'goodix_fp: fingerprint {\n\t\tcompatible = '
                    '"mediatek,goodix-fp";\n\t\t/* No enroll, no probe: '
                    'see header. */\n\t\tstatus = "disabled";',
                    'goodix_fp: fingerprint {\n\t\tcompatible = '
                    '"mediatek,goodix-fp";')
        self.mutate(self.rodin,
                    '&goodix_fp {\n\tstatus = "disabled";\n};',
                    '&goodix_fp {\n};')
        self.assert_rejected("status removed everywhere")

    def test_uart_swap_rejected(self):
        # Fingerprint okay + uart0 disabled keeps a naive okay-count
        # at 1; the sole-okay-must-be-uart0 rule must catch it.
        self.append_rodin('\n&uart0 {\n\tstatus = "disabled";\n};\n'
                          '&spi2 {\n\tstatus = "okay";\n};\n')
        self.assert_rejected("uart0/fingerprint okay swap")

    # ---- duplicates ------------------------------------------------
    def test_duplicate_sensor_node_rejected(self):
        self.append_rodin(
            '\n/ {\n\tfp2: fingerprint2 {\n'
            '\t\tcompatible = "mediatek,goodix-fp";\n'
            '\t\tstatus = "disabled";\n\t};\n};\n')
        self.assert_rejected("second goodix-fp node, even disabled")

    def test_duplicate_spi_bus_rejected(self):
        self.append_rodin(
            '\n/ {\n\tsoc {\n\t\tspi@11012800 {\n'
            '\t\t\tcompatible = "mediatek,mt6899-spi";\n'
            '\t\t\treg = <0 0x11012800 0 0x100>;\n'
            '\t\t\tstatus = "disabled";\n\t\t};\n\t};\n};\n')
        self.assert_rejected("second spi@11012800 alias of spi2")

    def test_spi_child_sensor_rejected(self):
        self.append_rodin(
            '\n&spi2 {\n\tsensor@0 {\n'
            '\t\tcompatible = "goodix,goodix-fp";\n'
            '\t\treg = <0>;\n\t\tstatus = "disabled";\n\t};\n};\n')
        self.assert_rejected("sensor child under &spi2 duplicates &odm node")

    def test_fingerprint_include_deleted_rejected(self):
        self.mutate(self.rodin, '#include "mt6899-fingerprint.dtsi"\n', "")
        self.assert_rejected("fingerprint nodes deleted entirely")

    # ---- enroll / TEE / wiring -------------------------------------
    def test_enroll_token_rejected(self):
        self.append_rodin(
            '\n&xiaomi_fingerprint {\n\txiaomi,enroll-enable = <1>;\n};\n')
        self.assert_rejected("enroll property")

    def test_mitee_tee_node_rejected(self):
        self.append_rodin(
            '\n/ {\n\tmitee: mitee {\n'
            '\t\tcompatible = "mediatek,mitee";\n'
            '\t\tstatus = "disabled";\n\t};\n};\n')
        self.assert_rejected("mitee/TEE node before TEE lane")

    def test_supply_wiring_rejected(self):
        self.append_rodin(
            '\n&xiaomi_fingerprint {\n\tvfp-supply = <&spi2>;\n};\n')
        self.assert_rejected("regulator wiring before driver+TEE")

    def test_pinctrl_wiring_rejected(self):
        self.append_rodin(
            '\n&spi2 {\n\tpinctrl-names = "default";\n'
            '\tpinctrl-0 = <&spi2_fingerprint_pins>;\n};\n')
        self.assert_rejected("pinctrl wiring before driver+TEE")

    def test_delete_node_rejected(self):
        self.append_rodin("\n/delete-node/ &goodix_fp;\n")
        self.assert_rejected("/delete-node/ unmodelled")

    def test_empty_and_missing_input_rejected(self):
        empty = self.tmp / "empty.dts"
        empty.write_text("")
        r = run_checker(empty)
        self.assertNotEqual(r.returncode, 0)
        r = run_checker(self.tmp / "does-not-exist.dts")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("FAIL", r.stdout)


if __name__ == "__main__":
    unittest.main()
