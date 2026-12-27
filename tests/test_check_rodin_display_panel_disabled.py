#!/usr/bin/env python3
"""Mutant tests for check-rodin-display-panel-disabled.py (fail-closed).

Fixture: evidence/head-e2325e3-mt6899-rodin.dts (consolidada, read-only
copy via git show).  Every mutant must produce >=1 checker error; a
mutant whose replacement is a no-op fails the test itself.
"""
import importlib.util
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
LANE = HERE.parents[1]
CHECKER = HERE.parents[1] / "scripts" / "check-rodin-display-panel-disabled.py"
FIXTURE = LANE / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"

spec = importlib.util.spec_from_file_location("checker", CHECKER)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

PRISTINE = FIXTURE.read_text(encoding="utf-8")


def mutant(old, new, count=1):
    assert old in PRISTINE, f"mutant anchor missing: {old!r}"
    out = PRISTINE.replace(old, new, count)
    assert out != PRISTINE
    return out


class TestDisplayPanelDisabled(unittest.TestCase):
    def assertFails(self, text):
        self.assertTrue(checker.check_text(text),
                        "checker accepted a mutant (not fail-closed)")

    def test_pristine_passes(self):
        self.assertEqual(checker.check_text(PRISTINE), [])

    def test_panel1_okay_fails(self):
        self.assertFails(mutant(
            'compatible = "o10_42_02_0a_dsc_vdo,lcm";\n\t\t\t\treg = <0>;\n'
            '\t\t\t\tgate-ic = <4831>;\n\t\t\t\tstatus = "disabled";',
            'compatible = "o10_42_02_0a_dsc_vdo,lcm";\n\t\t\t\treg = <0>;\n'
            '\t\t\t\tgate-ic = <4831>;\n\t\t\t\tstatus = "okay";'))

    def test_dsi0_okay_fails(self):
        self.assertFails(mutant(
            'dsi0: dsi@1420a000 {',
            'dsi0: dsi@1420a000 {\n\t\t\tstatus = "okay";'))

    def test_second_okay_elsewhere_fails(self):
        self.assertFails(mutant(
            '&uart3 {\n\tstatus = "disabled";\n};',
            '&uart3 {\n\tstatus = "okay";\n};'))

    def test_uart0_disabled_fails(self):
        self.assertFails(mutant(
            '&uart0 {\n\tstatus = "okay";',
            '&uart0 {\n\tstatus = "disabled";'))

    def test_missing_panel2_fails(self):
        self.assertFails(mutant("panel2@1", "panel2@9", count=99))

    def test_wrong_compatible_fails(self):
        self.assertFails(mutant("o10_36_02_0b_dsc_vdo,lcm",
                                "o10_36_02_0b_dsc_vdo,other", count=99))

    def test_wrong_gate_ic_fails(self):
        self.assertFails(mutant("gate-ic = <4831>;", "gate-ic = <9999>;"))

    def test_broken_endpoint_fails(self):
        self.assertFails(mutant("remote-endpoint = <&panel_in2>;",
                                "remote-endpoint = <&panel_in1>;"))

    def test_live_supply_phandle_fails(self):
        self.assertFails(mutant(
            "gate-ic = <4831>;",
            "gate-ic = <4831>;\n\t\t\t\tvio18-supply = <&mt6368_vio28>;"))

    def test_live_clocks_phandle_fails(self):
        self.assertFails(mutant(
            'compatible = "mediatek,mt6899-dsi";',
            'compatible = "mediatek,mt6899-dsi";\n'
            '\t\t\tclocks = <&mmsys0_clk 0>;'))

    def test_live_reset_gpio_fails(self):
        self.assertFails(mutant(
            "gate-ic = <4831>;",
            "gate-ic = <4831>;\n\t\t\t\treset-gpios = <&pio 41 0>;"))

    def test_duplicate_fragment_label_fails(self):
        self.assertFails(PRISTINE + "\n/ { soc { dsi0: dsi@1420a000 {\n"
                         '\tstatus = "disabled";\n}; }; };\n')

    def test_wrong_dsi_reg_fails(self):
        self.assertFails(mutant("reg = <0 0x1420a000 0 0x1000>;",
                                "reg = <0 0x1420b000 0 0x1000>;"))

    def test_wrong_irq_fails(self):
        self.assertFails(mutant("GIC_SPI 488", "GIC_SPI 489", count=99))

    def test_panel_duplicate_ok_after_disabled_fails(self):
        # Noite-0400 lane03: escapava (contagem okay + prop 1a
        # ocorrencia); no DT a ultima atribuicao vence.
        anchor = 'gate-ic = <4831>;\n\t\t\t\tstatus = "disabled";'
        self.assertFails(mutant(
            anchor, anchor + '\n\t\t\t\tstatus = "ok";'))

    def test_panel_ok_alias_fails(self):
        anchor = 'gate-ic = <4831>;\n\t\t\t\tstatus = "disabled";'
        self.assertFails(mutant(
            anchor, 'gate-ic = <4831>;\n\t\t\t\tstatus = "ok";'))

    def test_delete_property_status_fails(self):
        anchor = 'gate-ic = <4831>;\n\t\t\t\tstatus = "disabled";'
        self.assertFails(mutant(
            anchor, 'gate-ic = <4831>;\n\t\t\t\t/delete-property/ status;'))

    def test_empty_input_fails_closed(self):
        self.assertFails("")


if __name__ == "__main__":
    unittest.main(verbosity=2)
