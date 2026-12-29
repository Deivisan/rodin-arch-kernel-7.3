#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for check_xiaomi_spi_tee_gate.py (fail-closed, no enroll).

Positive: synthetic clean tree (spec pins + inert dirs) passes.
Negative: blob, firmware, vendor source name, modules.load token,
Makefile obj-m token, armed config, teei/510 include, spec drift
and missing spec/dirs must each be rejected (rc=1 with FAIL).
Renamed/compressed blobs, token on workflow/script/patch/arch-
Makefile surfaces, a Kconfig symbol armed by default, a spec
that keeps its pins but flips the verdict, non-canonical
modules-load names and hyphenated vendor sources likewise.
Tree-wide scan: token/Kconfig in sound/, init/, data/, root,
modules.builtin, uppercase suffixes, digit-suffixed vendor
sources and lowercase spec promotion likewise (C06).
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

    def _write(self, rel, text="x\n"):
        f = self.tmp / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)

    def test_renamed_or_compressed_blob_fails(self):
        for rel in ("drivers/input/xiaomi-fp.ko.xz",
                    "vendor/fingerprint_tee.ko",
                    "firmware/goodix_fp.bin"):
            with self.subTest(rel=rel):
                self._write(rel)
                self.assert_fail()
                (self.tmp / rel).unlink()

    def test_token_on_build_surfaces_fails(self):
        for rel, text in (
                (".github/workflows/arm.yml",
                 "run: cp xiaomi_spi_tee.ko out/\n"),
                ("scripts/package.sh", "cp xiaomi_spi_tee.ko .\n"),
                ("patches/rodin/9999-arm.patch",
                 "+obj-m := xiaomi_spi_tee.o\n"),
                ("arch/arm64/Makefile",
                 "obj-m += xiaomi_spi_tee.o\n"),
                ("init.modules.load.recovery", "xiaomi_spi_tee.ko\n")):
            with self.subTest(rel=rel):
                self._write(rel, text)
                self.assert_fail()
                (self.tmp / rel).unlink()

    def test_kconfig_symbol_default_fails(self):
        self._write("drivers/input/Kconfig",
                    "config XIAOMI_FINGERPRINT\n\ttristate\n"
                    "\tdefault m\n")
        self.assert_fail()

    def test_spec_contradiction_fails(self):
        with self.spec.open("a") as fh:
            fh.write("\nFLASHABLE HW=1 enroll authorized\n")
        self.assert_fail()

    def test_hyphenated_vendor_source_fails(self):
        self._write("drivers/input/fp-netlink.c", "int x;\n")
        self.assert_fail()

    def test_tree_wide_surfaces_fail(self):
        for rel, text in (
                ("sound/soc/Makefile", "obj-m += xiaomi_spi_tee.o\n"),
                ("init/Kconfig", "config XIAOMI_FINGERPRINT\n"
                 "\tdefault y\n"),
                ("drivers/input/Kconfig",
                 "menuconfig XIAOMI_FINGERPRINT\n\tdefault y\n"),
                ("data/arm.json", '{"m": "xiaomi_spi_tee"}\n'),
                ("Makefile", "obj-m += xiaomi_spi_tee.o\n"),
                ("modules.builtin",
                 "kernel/drivers/input/xiaomi_spi_tee.ko\n"),
                (".github/workflows/arm.YML",
                 "run: cp xiaomi_spi_tee.ko .\n"),
                ("drivers/input/arm.S",
                 '.incbin "xiaomi_spi_tee.ko"\n'),
                ("drivers/tee/Makefile", "obj-y += teei/510/\n")):
            with self.subTest(rel=rel):
                self._write(rel, text)
                self.assert_fail()
                (self.tmp / rel).unlink()

    def test_digit_or_long_vendor_source_fails(self):
        for rel in ("drivers/input/fp_driver2.c",
                    "drivers/input/xiaomi_fingerprint.c",
                    "firmware/tee_fp.bin"):
            with self.subTest(rel=rel):
                self._write(rel, "int x;\n")
                self.assert_fail()
                (self.tmp / rel).unlink()

    def test_spec_lowercase_promotion_fails(self):
        with self.spec.open("a") as fh:
            fh.write("\nflashable hw: 1\n")
        self.assert_fail()

    DOC_LINKS = (
        ("docs/README.md",
         "| Fingerprint (Xiaomi SPI/TEE) | "
         "[subsystems/fingerprint-xiaomi-spi-tee.md]"
         "(subsystems/fingerprint-xiaomi-spi-tee.md) |\n"),
        ("docs/subsystems/README.md",
         "- [fingerprint-xiaomi-spi-tee.md]"
         "(fingerprint-xiaomi-spi-tee.md) \u2014\n"),
    )

    def test_doc_index_links_pass(self):
        for rel, line in self.DOC_LINKS:
            self._write(rel, line)
        r = self.run_gate()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_doc_link_mutants_fail(self):
        cases = (
            # token extra no mesmo arquivo do link exato
            ("docs/README.md",
             self.DOC_LINKS[0][1] + "xiaomi_spi_tee.ko\n"),
            # linha exata no arquivo errado
            ("docs/other.md", self.DOC_LINKS[0][1]),
            # linha exata duplicada
            ("docs/README.md", self.DOC_LINKS[0][1] * 2),
            # link editado com token a mais
            ("docs/subsystems/README.md",
             self.DOC_LINKS[1][1].strip() + " xiaomi_spi_tee\n"),
            # token em codigo segue banido
            ("drivers/input/fp.c", "/* xiaomi_spi_tee */\n"),
        )
        for rel, text in cases:
            with self.subTest(rel=rel, text=text[:40]):
                self._write(rel, text)
                self.assert_fail()
                (self.tmp / rel).unlink()

    def test_sibling_checker_token_only_exempt(self):
        # check_fingerprint_disabled + its test name the token
        # in comments/mutation fixtures that ban it: PASS.
        self._write("scripts/check_fingerprint_disabled.py",
                    "# xiaomi_spi_tee.c vazio hoje\n"
                    "# CONFIG_XIAOMI_SPI_TEE esconde TEE\n")
        self._write("tests/test_check_fingerprint_disabled.py",
                    "def test_xiaomi_spi_tee_rejected(self):\n"
                    "    x = 'xiaomi_spi_tee spi_device_id'\n")
        r = self.run_gate()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        # Token-only: teei/510 in the exempt checker still
        # fails (exemption is not a full skip).
        self._write("scripts/check_fingerprint_disabled.py",
                    "# xiaomi_spi_tee\nobj-y += teei/510/\n")
        self.assert_fail()
        self._write("scripts/check_fingerprint_disabled.py",
                    "# xiaomi_spi_tee.c vazio hoje\n")
        # Exact paths only: token in any other checker fails.
        self._write("scripts/check_other_gate.py",
                    "# xiaomi_spi_tee\n")
        self.assert_fail()

    def test_missing_drivers_fails(self):
        shutil.rmtree(self.tmp / "drivers")
        self.assert_fail()


if __name__ == "__main__":
    unittest.main()
