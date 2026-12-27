#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Negative tests for scripts/check-rodin-nfc-driver.py.

NAO-FLASHABLE, HW=0.  Pure in-memory mutations (no temp tree, no
writes): the clean texts must pass and every mutation must fail,
above all enabling the NFCC node (status="okay"), making probe()
succeed, adding an I2C transfer or binding the eSE.  Driver,
Kconfig and Makefile texts are read from the real tree; DTS,
defconfig and mini-build snippets are anchored to the exact
strings the patch produces (their full-tree fence is
check-rodin-nfc-ese.py + mini-build.sh itself).
Run: python3 -m unittest tests.test_rodin_nfc_driver
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_rodin_nfc_driver", ROOT / "scripts/check-rodin-nfc-driver.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)

DTS = (
    'i2c3: i2c@11f00000 {\n'
    '\tcompatible = "mediatek,mt6989-i2c";\n'
    '\tstatus = "disabled";\n'
    '\tnfc_nxp: nxp@28 {\n'
    '\t\tcompatible = "qcom,nq-nci";\n'
    '\t\treg = <0x28>;\n'
    '\t\tstatus = "disabled";\n'
    '\t};\n'
    '};\n'
    'spi@11013800 {\n'
    '\tstatus = "disabled";\n'
    '\tese_p61: p61@0 {\n'
    '\t\tcompatible = "nxp,p61";\n'
    '\t\treg = <0>;\n'
    '\t\tstatus = "disabled";\n'
    '\t};\n'
    '};\n'
)
DEFCONFIG = (
    "CONFIG_NFC=m\n"
    "CONFIG_NFC_NCI=m\n"
    "# CONFIG_NFC_MT6899_RODIN is not set\n"
)
MINI_BUILD = (
    'LATENT=(\n'
    '\t"NFC_MT6899_RODIN|drivers/nfc/Kconfig.mt6899-nfc|'
    'drivers/nfc/Makefile.mt6899-nfc|'
    'drivers/nfc/nfc-mt6899-rodin.c"\n'
    ')\n'
    'if [ "${#latent_c[@]}" -ne 22 ]; then\n'
    'echo "latentes OK: 21 simbolos desligados, 22 fontes"\n'
)


def clean_texts():
    return {
        checker.DRIVER: (ROOT / checker.DRIVER).read_text(),
        checker.KCONFIG: (ROOT / checker.KCONFIG).read_text(),
        checker.MAKEFILE: (ROOT / checker.MAKEFILE).read_text(),
        checker.DTS: DTS,
        checker.DEFCONFIG: DEFCONFIG,
        checker.MINI_BUILD: MINI_BUILD,
    }


class NfcDriverSkeleton(unittest.TestCase):
    def mutate(self, rel, old, new):
        texts = clean_texts()
        self.assertIn(old, texts[rel], f"anchor missing in {rel}")
        texts[rel] = texts[rel].replace(old, new, 1)
        self.assertTrue(checker.check_texts(texts),
                        f"mutation accepted: {rel} {old!r}->{new!r}")

    def test_clean_passes(self):
        self.assertEqual(checker.check_texts(clean_texts()), [])

    def test_enable_nfcc_okay_fails(self):
        self.mutate(checker.DTS,
                    'reg = <0x28>;\n\t\tstatus = "disabled";',
                    'reg = <0x28>;\n\t\tstatus = "okay";')

    def test_enable_ese_okay_fails(self):
        self.mutate(checker.DTS,
                    'reg = <0>;\n\t\tstatus = "disabled";',
                    'reg = <0>;\n\t\tstatus = "okay";')

    def test_probe_success_fails(self):
        self.mutate(checker.DRIVER, "return rodin_nfc_identity_gate(&data);", "return 0;")

    def test_probe_conditional_refusal_fails(self):
        self.mutate(checker.DRIVER, "return rodin_nfc_identity_gate(&data);",
                    "if (client->addr == 0x28)\n\t\treturn 0;\n"
                    "\treturn rodin_nfc_identity_gate(&data);")

    def test_i2c_transfer_fails(self):
        self.mutate(checker.DRIVER, "return rodin_nfc_identity_gate(&data);",
                    "i2c_transfer(client->adapter, NULL, 0);\n"
                    "\treturn rodin_nfc_identity_gate(&data);")

    def test_bind_ese_fails(self):
        self.mutate(checker.DRIVER, '{ .compatible = "qcom,nq-nci" },',
                    '{ .compatible = "qcom,nq-nci" },\n'
                    '\t{ .compatible = "nxp,p61" },')

    def test_chip_model_guess_fails(self):
        self.mutate(checker.DRIVER, '{ .compatible = "qcom,nq-nci" },',
                    '{ .compatible = "nxp,pn7150" },')

    def test_config_module_fails(self):
        self.mutate(checker.DEFCONFIG,
                    "# CONFIG_NFC_MT6899_RODIN is not set",
                    "CONFIG_NFC_MT6899_RODIN=m")

    def test_config_builtin_fails(self):
        self.mutate(checker.DEFCONFIG,
                    "# CONFIG_NFC_MT6899_RODIN is not set",
                    "CONFIG_NFC_MT6899_RODIN=y")

    def test_kconfig_default_fails(self):
        self.mutate(checker.KCONFIG, "\tdepends on NFC && I2C && OF\n",
                    "\tdepends on NFC && I2C && OF\n\tdefault m\n")

    def test_latent_entry_removed_fails(self):
        self.mutate(checker.MINI_BUILD, "NFC_MT6899_RODIN|", "REMOVED|")

    def test_makefile_extra_obj_fails(self):
        self.mutate(checker.MAKEFILE, "nfc-mt6899-rodin.o",
                    "nfc-mt6899-rodin.o nfc-extra.o")


if __name__ == "__main__":
    unittest.main()
