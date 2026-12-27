#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Negative tests for scripts/check-rodin-nfc-ese.py (NAO-FLASHABLE).

Copies the minimal tree the checker reads into a temp dir, proves
the clean tree passes, then each mutation must fail (rc != 0):
enabling NFCC/eSE/spi3, inventing wiring/chip model/owner, second
spi3 definition, pinctrl consumer, chip driver or =y in config,
missing file, re-enabling via another fragment, a drivers/ file
binding the compatible, chip driver smuggled in a config
fragment, GPIO36 firm claim, vendor-value drift. Run: python3 -m unittest tests.test_rodin_nfc_ese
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
        shutil.copytree(ROOT / "arch/arm64/configs",
                        self.tmp / "arch/arm64/configs")
        (self.tmp / "drivers").mkdir()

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

    def append_mutate(self, rel, text):
        p = self.tmp / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a") as f:
            f.write(text)
        self.assertNotEqual(self.run_checker(), 0,
                            f"append accepted: {rel} {text!r}")

    def test_enable_via_other_fragment_fails(self):
        self.append_mutate(PCIE, '\n&nfc_nxp {\n\tstatus = "okay";\n};\n')

    def test_enable_via_path_merge_fails(self):
        # Merge by node path repeats neither &label nor compatible:
        # /soc/i2c@11f00000/nxp@28 + spi3/p61@0 flipped to okay.
        self.append_mutate(
            RODIN,
            '\n/ {\n\tsoc {\n'
            '\t\ti2c@11f00000 {\n\t\t\tstatus = "okay";\n'
            '\t\t\tnxp@28 {\n\t\t\t\tstatus = "okay";\n'
            '\t\t\t};\n\t\t};\n'
            '\t\tspi@11013800 {\n\t\t\tstatus = "okay";\n'
            '\t\t\tp61@0 {\n\t\t\t\tstatus = "okay";\n'
            '\t\t\t};\n\t\t};\n\t};\n};\n')

    def test_enable_via_phandle_path_fails(self):
        self.append_mutate(
            RODIN,
            '\n&{/soc/i2c@11f00000/nxp@28} {\n'
            '\tstatus = "okay";\n};\n')

    def test_enable_pio_board_override_fails(self):
        self.mutate(RODIN, '&pio {\n\tstatus = "disabled";',
                    '&pio {\n\tstatus = "okay";')

    def test_invented_firmware_name_fails(self):
        self.mutate(NFC, 'reg = <0x28>;',
                    'reg = <0x28>;\n\t\tfirmware-name = "nfc.bin";')

    def test_ese_endpoint_drift_fails(self):
        self.mutate(NFC, 'nxp,nfcc = "3-0028";', 'nxp,nfcc = "3-0029";')

    def test_ese_spi_frequency_drift_fails(self):
        self.mutate(NFC, 'spi-max-frequency = <8000000>;',
                    'spi-max-frequency = <10000000>;')

    def test_gpio36_firm_claim_fails(self):
        self.mutate(PINMUX, '<PINMUX_GPIO84__FUNC_GPIO84>;',
                    '<PINMUX_GPIO84__FUNC_GPIO84>,\n'
                    '\t\t\t <PINMUX_GPIO36__FUNC_GPIO36>;')

    def test_gpio145_claim_fails(self):
        self.mutate(PINMUX, '<PINMUX_GPIO84__FUNC_GPIO84>;',
                    '<PINMUX_GPIO84__FUNC_GPIO84>,\n'
                    '\t\t\t <PINMUX_GPIO145__FUNC_GPIO145>;')

    def test_driver_binding_nfcc_fails(self):
        self.append_mutate("drivers/nfc/nxp-nci.c",
                           'static const struct of_device_id ids[] = '
                           '{{ .compatible = "qcom,nq-nci" }};\n')

    def test_driver_binding_ese_fails(self):
        self.append_mutate("drivers/misc/p61.c",
                           '/* .compatible = "nxp,p61" */\n')

    def test_gate_header_nfcc_literal_fails(self):
        # No special case for the identity-gate header: the
        # NFCC literal is allowed only in the .c, so putting
        # it back in the gate header must fail this fence.
        self.append_mutate(
            "drivers/nfc/nfc-mt6899-rodin-gate.h",
            '#define RODIN_NFC_COMPAT "qcom,nq-nci"\n')

    def test_gate_header_ese_literal_fails(self):
        self.append_mutate(
            "drivers/nfc/nfc-mt6899-rodin-gate.h",
            '/* eSE (nxp,p61) is never a bind target */\n')

    def test_chip_driver_in_config_fragment_fails(self):
        self.append_mutate(
            "arch/arm64/configs/rodin-73-i2c-spi.config",
            "CONFIG_NFC_NXP_NCI_I2C=m\n")

    def test_core_nfc_builtin_in_fragment_fails(self):
        self.append_mutate("arch/arm64/configs/seed-off.config",
                           "CONFIG_NFC=y\n")

    def test_enable_ok_not_okay_via_other_fragment_fails(self):
        # status="ok" enables in of_device_is_available() like "okay"
        self.append_mutate(PCIE, '\n&ese_p61 { status = "ok"; };\n')

    def test_delete_property_status_via_other_fragment_fails(self):
        self.append_mutate(PCIE,
                           '\n&nfc_nxp { /delete-property/ status; };\n')

    def test_enable_nospace_override_fails(self):
        self.append_mutate(PCIE, '\n&ese_p61{status = "okay";};\n')

    def test_chip_driver_config_comment_value_fails(self):
        self.mutate(DEFCONFIG, '# CONFIG_NFC_NXP_NCI_I2C is not set',
                    'CONFIG_NFC_NXP_NCI_I2C=m # smuggled')

    def test_core_nfc_builtin_trailing_space_fragment_fails(self):
        self.append_mutate(
            "arch/arm64/configs/rodin-73-i2c-spi.config", "CONFIG_NFC=y \n")

    def test_missing_fragment_fails(self):
        (self.tmp / NFC).unlink()
        self.assertNotEqual(self.run_checker(), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
