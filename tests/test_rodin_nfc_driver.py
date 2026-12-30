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
    'drivers/nfc/nfc-mt6899-rodin.c,'
    'drivers/nfc/nfc-mt6899-rodin-gate.h"\n'
    ')\n'
    '# Latentes: 27 fontes / 25 simbolos\n'
    'latent_esperado_c=27\n'
    'latent_esperado_all=52\n'
    'checkpatch_esperado=76 # lane9: 24 nomeados + 52 latentes .c+.h (wifi-bt rodin + gnss)\n'
)


def clean_texts():
    return {
        checker.DRIVER: (ROOT / checker.DRIVER).read_text(),
        checker.GATE: (ROOT / checker.GATE).read_text(),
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
        self.mutate(checker.DRIVER,
                    '{ .compatible = RODIN_NFC_COMPAT },',
                    '{ .compatible = RODIN_NFC_COMPAT },\n'
                    '\t{ .compatible = "nxp,p61" },')

    def test_chip_model_guess_fails(self):
        self.mutate(checker.DRIVER,
                    '#define RODIN_NFC_COMPAT "qcom,nq-nci"',
                    '#define RODIN_NFC_COMPAT "nxp,pn7150"')

    def test_gate_nfcc_literal_fails(self):
        self.mutate(checker.GATE, "#ifndef RODIN_NFC_COMPAT",
                    '#define RODIN_NFC_COMPAT "qcom,nq-nci"\n'
                    "#ifndef RODIN_NFC_COMPAT")

    def test_gate_ese_literal_fails(self):
        self.mutate(checker.GATE, "#ifndef RODIN_NFC_COMPAT",
                    '#define RODIN_NFC_ESE "nxp,p61"\n'
                    "#ifndef RODIN_NFC_COMPAT")

    def test_gate_success_return_fails(self):
        self.mutate(checker.GATE, "return -ENODEV;", "return 0;")

    def test_gate_define_guard_removed_fails(self):
        self.mutate(checker.GATE, "#error",
                    '#define RODIN_NFC_COMPAT "other"\n// #error')

    def test_driver_define_removed_fails(self):
        self.mutate(checker.DRIVER,
                    '#define RODIN_NFC_COMPAT "qcom,nq-nci"\n', "")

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

    def test_latent_all_50_para_49_fails(self):
        self.mutate(checker.MINI_BUILD,
                    "latent_esperado_all=52",
                    "latent_esperado_all=49")

    def test_checkpatch_74_para_73_fails(self):
        self.mutate(checker.MINI_BUILD,
                    "checkpatch_esperado=76",
                    "checkpatch_esperado=75")

    def test_dt_shape_feed_removed_fails(self):
        self.mutate(checker.DRIVER,
                    ".dt_shape_exact = mt6899_nfc_shape_exact(node,",
                    ".dt_shape_exact = true, (void)(node,")

    def test_dt_shape_prop_count_fails(self):
        self.mutate(checker.GATE, "shape->prop_count == 3U",
                    "shape->prop_count == 4U")

    def test_dt_shape_status_okay_fails(self):
        self.mutate(checker.GATE,
                    'strcmp(shape->status, "disabled")',
                    'strcmp(shape->status, "okay")')

    def test_dt_shape_allowlist_fallback_fails(self):
        self.mutate(checker.GATE, "mask = RODIN_NFC_DRIFT_WIRING;",
                    "mask = 0U;")

    def test_dt_shape_compatible_count_fails(self):
        self.mutate(checker.DRIVER, "of_property_count_strings",
                    "of_property_count_stringz")

    def test_makefile_extra_obj_fails(self):
        self.mutate(checker.MAKEFILE, "nfc-mt6899-rodin.o",
                    "nfc-mt6899-rodin.o nfc-extra.o")


if __name__ == "__main__":
    unittest.main()
