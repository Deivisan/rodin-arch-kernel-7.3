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

    def test_panel_default_brightness_max_fails(self):
        # B08: brilho maximo dentro do painel disabled escapava;
        # viajaria ate um flip futuro sem revisao do default.
        anchor = 'gate-ic = <4831>;\n\t\t\t\tstatus = "disabled";'
        self.assertFails(mutant(
            anchor, 'gate-ic = <4831>;\n'
                    '\t\t\t\tdefault-brightness = <255>;\n'
                    '\t\t\t\tbrightness-levels = <0 255>;\n'
                    '\t\t\t\tstatus = "disabled";'))

    def test_implicit_okay_backlight_node_fails(self):
        # B08: no sem status = okay implicito em DT.
        self.assertFails(PRISTINE + '\n/ { backlight {\n'
                         '\tcompatible = "pwm-backlight";\n'
                         '\tdefault-brightness = <255>;\n}; };\n')

    def test_renamed_pwm_backlight_node_fails(self):
        # C08: nome de no e arbitrario; compatible liga o driver.
        self.assertFails(PRISTINE + '\n/ { bl0 {\n'
                         '\tcompatible = "pwm-backlight";\n'
                         '\tpwms = <&pwm 0 1000>;\n}; };\n')

    def test_panel_backlight_node_and_max_brightness_fail(self):
        self.assertFails(PRISTINE + '\n/ { panel-backlight {\n'
                         '\tmax-brightness = <255>;\n}; };\n')

    def test_brightness_prop_without_value_fails(self):
        # C08: forma booleana (sem =) escapava do regex do B08.
        self.assertFails(PRISTINE + '\n/ { x {\n'
                         '\tdefault-brightness;\n}; };\n')

    def test_backlight_mention_in_comment_passes(self):
        # Sem falso positivo: comentario nao e prop viva.
        self.assertEqual(checker.check_text(
            PRISTINE + "\n/* backlight { default-brightness; } */\n"),
            [])

    def test_duplicate_implicit_okay_panel_node_fails(self):
        # No panel duplicado fora do fragmento, sem label/status:
        # okay implicito ligaria o driver; escapava de okay/labels.
        self.assertFails(PRISTINE + '\n/ { panelx@0 {\n'
                         '\tcompatible = "o10_42_02_0a_dsc_vdo,lcm";\n'
                         '\treg = <0>;\n\tgate-ic = <4831>;\n}; };\n')

    def test_duplicate_implicit_okay_dsi_node_fails(self):
        self.assertFails(PRISTINE + '\n/ { dsi@1420b000 {\n'
                         '\tcompatible = "mediatek,mt6899-dsi";\n'
                         '\treg = <0 0x1420b000 0 0x1000>;\n}; };\n')

    def test_pinned_compatible_in_comment_passes(self):
        self.assertEqual(checker.check_text(
            PRISTINE + '\n/* "mediatek,mt6899-dsi" */\n'), [])

    def test_empty_input_fails_closed(self):
        self.assertFails("")


if __name__ == "__main__":
    unittest.main(verbosity=2)
