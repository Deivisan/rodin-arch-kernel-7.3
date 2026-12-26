#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Negative tests for scripts/check-rodin-nfc-ese.py (NAO-FLASHABLE).

Copies the minimal tree the checker reads into a temp dir, proves
the clean tree passes, then each mutation must fail (rc != 0):
enabling NFCC/eSE/spi3, inventing wiring/chip model/owner, second
spi3 definition, pinctrl consumer, chip driver or =y in config,
missing file. Run: python3 -m unittest tests.test_rodin_nfc_ese
or directly; tree root = $RODIN_TREE or repo root above tests/.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(os.environ.get(
    "RODIN_TREE", Path(__file__).resolve().parent.parent))
CHECKER = ROOT / "scripts/check-rodin-nfc-ese.py"
NFC = "arch/arm64/boot/dts/mediatek/mt6899-nfc.dtsi"
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
PINMUX = "arch/arm64/boot/dts/mediatek/mt6899-pinmux.dtsi"
PCIE = "arch/arm64/boot/dts/mediatek/mt6899-pcie.dtsi"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"


class NfcEseFence(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="nfc-ese-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        shutil.copytree(ROOT / "arch/arm64/boot/dts/mediatek",
                        self.tmp / "arch/arm64/boot/dts/mediatek")
        (self.tmp / "arch/arm64/configs").mkdir(parents=True)
        shutil.copy(ROOT / DEFCONFIG, self.tmp / DEFCONFIG)

    def run_checker(self):
        return subprocess.run(
            [sys.executable, str(CHECKER), str(self.tmp)],
            capture_output=True, text=True, timeout=30).returncode

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        t = p.read_text()
        self.assertIn(old, t, f"mutation anchor missing in {rel}")
        p.write_text(t.replace(old, new, 1))
        self.assertNotEqual(self.run_checker(), 0,
                            f"mutation accepted: {rel} {old!r}->{new!r}")

    def test_clean_tree_passes(self):
        self.assertEqual(self.run_checker(), 0)

    def test_enable_nfcc_fails(self):
        self.mutate(NFC, 'nfc_nxp: nxp@28 {\n\t\tcompatible = "qcom,nq-nci";'
                    '\n\t\treg = <0x28>;\n\t\tstatus = "disabled";',
                    'nfc_nxp: nxp@28 {\n\t\tcompatible = "qcom,nq-nci";'
                    '\n\t\treg = <0x28>;\n\t\tstatus = "okay";')

    def test_enable_ese_board_override_fails(self):
        self.mutate(RODIN, '&ese_p61 {\n\tstatus = "disabled";',
                    '&ese_p61 {\n\tstatus = "okay";')

    def test_enable_spi3_board_override_fails(self):
        self.mutate(RODIN, '&spi3 {\n\tstatus = "disabled";',
                    '&spi3 {\n\tstatus = "okay";')

    def test_invented_ven_gpio_fails(self):
        self.mutate(NFC, 'reg = <0x28>;',
                    'reg = <0x28>;\n\t\tven-gpios = <&pio 38 0>;')

    def test_invented_supply_fails(self):
        self.mutate(NFC, 'compatible = "nxp,p61";',
                    'compatible = "nxp,p61";\n\t\tvdd-supply = <&x>;')

    def test_chip_model_claim_fails(self):
        self.mutate(NFC, 'compatible = "qcom,nq-nci";',
                    'compatible = "nxp,pn7150", "qcom,nq-nci";')

    def test_second_ese_node_fails(self):
        self.mutate(NFC, 'ese_p61: p61@0 {',
                    'ese2: p61@1 {\n\t\tcompatible = "nxp,p61";\n'
                    '\t\treg = <1>;\n\t\tstatus = "disabled";\n\t};\n'
                    '\tese_p61: p61@0 {')

    def test_duplicate_spi3_reg_fails(self):
        self.mutate(NFC, 'spi@11013800 {\n\tstatus = "disabled";',
                    'spi@11013800 {\n\treg = <0 0x11013800 0 0x100>;\n'
                    '\tstatus = "disabled";')

    def test_pcie_claim_on_gpio143_fails(self):
        self.mutate(PINMUX, 'PINMUX_GPIO143__FUNC_SCL3',
                    'PINMUX_GPIO143__FUNC_GPIO143')

    def test_pinctrl_consumer_fails(self):
        self.mutate(NFC, 'reg = <0x28>;',
                    'reg = <0x28>;\n\t\tpinctrl-0 = <&nfc_gpio_pins>;')

    def test_owner_assertion_removed_fails(self):
        self.mutate(NFC, 'GPIO143/144 owner UNDECIDED',
                    'GPIO143/144 owner is i2c3')

    def test_pcie_claim_erased_fails(self):
        self.mutate(PCIE, 'GPIO143/144/145', 'GPIOxxx')

    def test_chip_driver_enabled_fails(self):
        self.mutate(DEFCONFIG, '# CONFIG_NFC_NXP_NCI_I2C is not set',
                    'CONFIG_NFC_NXP_NCI_I2C=m')

    def test_core_nfc_builtin_fails(self):
        self.mutate(DEFCONFIG, 'CONFIG_NFC=m', 'CONFIG_NFC=y')

    def test_missing_fragment_fails(self):
        (self.tmp / NFC).unlink()
        self.assertNotEqual(self.run_checker(), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
