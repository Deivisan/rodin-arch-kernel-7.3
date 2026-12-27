#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Mutant tests for check-rodin-spmi-topology.py (HW=0).

Each mutant is a change no pre-existing gate caught: swapped SPMI
reg windows, USID typo/duplication, a fourth bus child, SPMI
enabled from an unrelated config fragment, a deleted off-pin, or
the binding status pin removed.  All must FAIL; the real tree
must PASS.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-spmi-topology.py"
FIXTURE = (
    "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi",
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/rodin-73-power-failclosed.config",
    "Documentation/devicetree/bindings/mfd/mediatek,mt6363.yaml",
)
DTSI = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
FRAG = "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi"
BIND = "Documentation/devicetree/bindings/mfd/mediatek,mt6363.yaml"


def run(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True)


class SpmiTopologyTest(unittest.TestCase):
    def mutant(self, rel, old, new):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for f in FIXTURE:
            dst = tmp / f
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / f, dst)
        p = tmp / rel
        text = p.read_text()
        self.assertIn(old, text, f"mutant anchor missing in {rel}")
        p.write_text(text.replace(old, new, 1))
        return run(tmp)

    def test_real_tree_passes(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_swapped_reg_windows_fail(self):
        r = self.mutant(DTSI, "<0 0x1cc04000 0 0x0008ff>,\n\t\t\t      <0 0x1cc01000",
                        "<0 0x1cc01000 0 0x0008ff>,\n\t\t\t      <0 0x1cc04000")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_usid_typo_fails(self):
        r = self.mutant(FRAG, "reg = <0x4 0>;", "reg = <0x5 0>;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_irq_usid_mismatch_fails(self):
        r = self.mutant(FRAG, "interrupts = <4 0 4>;",
                        "interrupts = <5 0 4>;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_fourth_spmi_child_fails(self):
        r = self.mutant(
            DTSI, "mt6685_mfd: mt6685@9 {",
            "rogue@7 {\n\t\t\t\tcompatible = \"mediatek,mt6363\";\n"
            "\t\t\t\treg = <0x7 0>;\n\t\t\t\tstatus = \"disabled\";\n"
            "\t\t\t};\n\n\t\t\tmt6685_mfd: mt6685@9 {")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_duplicate_fragment_child_fails(self):
        r = self.mutant(
            FRAG, "&spmi {\n\tmt6363: main-pmic@4 {",
            "&spmi {\n\tdup: main-pmic@4 {\n"
            "\t\tcompatible = \"mediatek,mt6363\";\n"
            "\t\treg = <0x4 0>;\n"
            "\t\tinterrupt-parent = <&spmi>;\n"
            "\t\tinterrupts = <4 0 4>;\n\t};\n"
            "\tmt6363: main-pmic@4 {")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_second_spmi_block_fails(self):
        r = self.mutant(
            FRAG, "&spmi {\n\tmt6363: main-pmic@4 {",
            "&spmi {\n\trogue@5 {\n\t\treg = <0x5 0>;\n"
            "\t\tinterrupt-parent = <&spmi>;\n"
            "\t\tinterrupts = <5 0 4>;\n\t};\n};\n"
            "&spmi {\n\tmt6363: main-pmic@4 {")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_interrupts_extended_usid5_fails(self):
        r = self.mutant(
            FRAG, "\t\tinterrupts = <4 0 4>; /* USID, peripheral, LEVEL_HIGH */\n",
            "\t\tinterrupts = <4 0 4>; /* USID, peripheral, LEVEL_HIGH */\n"
            "\t\tinterrupts-extended = <&spmi 5 0 4>;\n")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_adc_child_irq_consumer_fails(self):
        r = self.mutant(
            FRAG, "\t\tauxadc_mt6363: adc {\n",
            "\t\tauxadc_mt6363: adc {\n"
            "\t\t\tinterrupt-parent = <&mt6363>;\n"
            "\t\t\tinterrupts = <4 0 4>;\n")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_mt6368_irq_peripheral_drift_fails(self):
        r = self.mutant(DTSI, "interrupts = <5 0 4>;",
                        "interrupts = <5 1 4>;")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_spmi_enabled_in_other_fragment_fails(self):
        r = self.mutant(
            "arch/arm64/configs/rodin-73-power-failclosed.config",
            "# CONFIG_SPMI is not set", "CONFIG_SPMI=y")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_deleted_off_pin_fails(self):
        r = self.mutant("arch/arm64/configs/rodin_defconfig",
                        "# CONFIG_SPMI_MTK_PMIF is not set\n", "")
        self.assertNotEqual(r.returncode, 0, r.stdout)

    def test_binding_status_pin_removed_fails(self):
        r = self.mutant(BIND, "  status:\n    const: disabled\n",
                        "  status: true\n")
        self.assertNotEqual(r.returncode, 0, r.stdout)


if __name__ == "__main__":
    unittest.main()
