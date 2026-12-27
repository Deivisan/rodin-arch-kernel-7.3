#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for check_xiaomi_spi_tee_gate.py (fail-closed, no enroll).

Positive: synthetic clean tree (spec pins + inert dirs) passes.
Negative: blob, firmware, vendor source name, modules.load token,
Makefile obj-m token, armed config, teei/510 include, spec drift
and missing spec/dirs must each be rejected (rc=1 with FAIL).
Run: python3 -m unittest -v test_check_xiaomi_spi_tee_gate
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECKER = HERE.parent / "scripts" / "check_xiaomi_spi_tee_gate.py"
SPEC_SRC = HERE.parent / "docs" / "subsystems" / \
    "fingerprint-xiaomi-spi-tee.md"
PINS = ("xiaomi_spi_tee xiaomi,xiaomi-fp 8000000 "
        "netlink-event = <29> status = \"disabled\" "
        "NAO-FLASHABLE NO ENROLL HW=0\n")


class GateTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="rodin-fp-tee-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        (self.tmp / "drivers/input").mkdir(parents=True)
        (self.tmp / "arch/arm64/configs").mkdir(parents=True)
        (self.tmp / "arch/arm64/boot/dts").mkdir(parents=True)
        spec = self.tmp / "docs/subsystems"
        spec.mkdir(parents=True)
        text = SPEC_SRC.read_text() if SPEC_SRC.is_file() else PINS
        (spec / "fingerprint-xiaomi-spi-tee.md").write_text(text)
        self.spec = spec / "fingerprint-xiaomi-spi-tee.md"

    def run_gate(self):
        return subprocess.run(
            [sys.executable, str(CHECKER), str(self.tmp)],
            capture_output=True, text=True, timeout=60)

    def assert_fail(self):
        r = self.run_gate()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FAIL:", r.stdout)

    def test_clean_passes(self):
        r = self.run_gate()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS:", r.stdout)

    def test_blob_ko_fails(self):
        (self.tmp / "drivers/input/xiaomi_spi_tee.ko").write_bytes(b"x")
        self.assert_fail()

    def test_goodix_firmware_fails(self):
        d = self.tmp / "firmware"
        d.mkdir()
        (d / "goodix_firmware_rodin.bin").write_bytes(b"x")
        self.assert_fail()

    def test_vendor_source_name_fails(self):
        (self.tmp / "drivers/input/fp_netlink.c").write_text("int x;\n")
        self.assert_fail()

    def test_modules_load_token_fails(self):
        (self.tmp / "modules.load").write_text("xiaomi_spi_tee.ko\n")
        self.assert_fail()

    def test_makefile_obj_m_fails(self):
        (self.tmp / "drivers/input/Makefile").write_text(
            "obj-m := xiaomi_spi_tee.o\n")
        self.assert_fail()

    def test_armed_config_fails(self):
        (self.tmp / "arch/arm64/configs/rodin_defconfig").write_text(
            "CONFIG_XIAOMI_FINGERPRINT=m\n")
        self.assert_fail()

    def test_teei_include_fails(self):
        (self.tmp / "drivers/input/fp.c").write_text(
            '#include "drivers/tee/teei/510/tz_driver/include/x.h"\n')
        self.assert_fail()

    def test_spec_drift_fails(self):
        self.spec.write_text(self.spec.read_text().replace(
            "8000000", "4000000"))
        self.assert_fail()

    def test_missing_spec_fails(self):
        self.spec.unlink()
        self.assert_fail()

    def test_missing_drivers_fails(self):
        shutil.rmtree(self.tmp / "drivers")
        self.assert_fail()


if __name__ == "__main__":
    unittest.main()
