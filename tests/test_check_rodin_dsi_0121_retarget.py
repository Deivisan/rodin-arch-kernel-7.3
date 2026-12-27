#!/usr/bin/env python3
"""Mutantes do gate 0121 retarget disabled (lane09 noite-2242).

Base ja integrada (8244830): DTS dsi0 clocks 29/53/hs + phys
mipi_tx_config0, dsi0/panel1/panel2 disabled. Delta: fechar
override externo &label{okay} e propriedade duplicada trocando
pin, que o checker anterior aceitava. HW=0 NAO-FLASHABLE.
"""
import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "checker", ROOT / "scripts/check-rodin-dsi-0121-retarget.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
TEXTS = [(ROOT / p).read_text() for p in
         (checker.RODIN, checker.CLOCKS, checker.DPHY, checker.BIND)]


def rodin_mut(old, new):
    assert old in TEXTS[0], old
    out = TEXTS[0].replace(old, new, 1)
    assert out != TEXTS[0]
    return [out] + TEXTS[1:]


class TestRetarget0121(unittest.TestCase):
    def fails(self, texts):
        self.assertTrue(checker.check_texts(*texts))

    def test_pristine_passes(self):
        self.assertEqual(checker.check_texts(*TEXTS), [])

    def test_external_dsi0_okay_fails(self):
        self.fails([TEXTS[0] + '\n&dsi0 { status = "okay"; };\n']
                   + TEXTS[1:])

    def test_external_panel_okay_fails(self):
        for label in ("rodin_42_02_0a_dsc_vdo", "rodin_36_02_0b_dsc_vdo",
                      "mipi_tx_config0"):
            self.fails([TEXTS[0] + f'\n&{label} {{ status = "okay"; }};\n']
                       + TEXTS[1:])

    def test_external_dispsys_second_override_fails(self):
        self.fails([TEXTS[0]
                    + '\n&dispsys1_config_clk { status = "okay"; };\n']
                   + TEXTS[1:])

    def test_duplicate_clocks_pin_swap_fails(self):
        self.fails(rodin_mut(
            'phy-names = "dphy";',
            'phy-names = "dphy";\n\t\t\tclocks = <&dispsys1_config_clk 30>;'))

    def test_duplicate_phys_swap_fails(self):
        self.fails(rodin_mut(
            'phy-names = "dphy";',
            'phys = <&dispsys1_config_clk>;\n\t\t\tphy-names = "dphy";'))

    def test_simple_pin_29_to_30_fails(self):
        self.fails(rodin_mut("<&dispsys1_config_clk 29>",
                             "<&dispsys1_config_clk 30>"))

    def test_panel2_okay_inplace_fails(self):
        self.fails(rodin_mut(
            'gate-ic = <4831>;\n\t\t\t\tstatus = "disabled";\n\n\t\t\t\tport {\n'
            '\t\t\t\t\tpanel_in2:',
            'gate-ic = <4831>;\n\t\t\t\tstatus = "okay";\n\n\t\t\t\tport {\n'
            '\t\t\t\t\tpanel_in2:'))

    def test_endpoint_swap_fails(self):
        self.fails(rodin_mut("remote-endpoint = <&panel_in1>;",
                             "remote-endpoint = <&panel_in2>;"))

    def test_delete_node_dsi0_fails(self):
        self.fails([TEXTS[0] + "\n/delete-node/ &dsi0;\n"] + TEXTS[1:])


if __name__ == "__main__":
    unittest.main()
