#!/usr/bin/env python3
"""Mutant tests for check_rodin_pinmux_display.py (fail-closed).

PRISTINE mirrors the consolidated mt6899-pinmux.dtsi group set plus
the orch3-06 display-gpio-pins group (GPIO41/64/72/122, vendor GPIO
mode).  Every mutant must produce >=1 checker error; a mutant whose
replacement is a no-op fails the test itself.
"""
import importlib.util
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()
CHECKER = HERE.parents[1] / "scripts" / "check_rodin_pinmux_display.py"
spec = importlib.util.spec_from_file_location("checker", CHECKER)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

PRISTINE = """
&pio {
\tstatus = "disabled";
\tuart0_pins: uart0-pins {
\t\tpinmux = <PINMUX_GPIO207__FUNC_UTXD0>,
\t\t\t <PINMUX_GPIO208__FUNC_URXD0>;
\t};
\ti2c0_pins: i2c0-pins {
\t\tpinmux = <PINMUX_GPIO137__FUNC_SCL0>,
\t\t\t <PINMUX_GPIO138__FUNC_SDA0>;
\t};
\ti2c3_pins: i2c3-pins {
\t\tpinmux = <PINMUX_GPIO143__FUNC_SCL3>,
\t\t\t <PINMUX_GPIO144__FUNC_SDA3>;
\t};
\ti2c5_pins: i2c5-pins {
\t\tpinmux = <PINMUX_GPIO147__FUNC_SCL5>,
\t\t\t <PINMUX_GPIO148__FUNC_SDA5>;
\t};
\ti2c6_pins: i2c6-pins {
\t\tpinmux = <PINMUX_GPIO149__FUNC_SCL6>,
\t\t\t <PINMUX_GPIO150__FUNC_SDA6>;
\t};
\ti2c11_pins: i2c11-pins {
\t\tpinmux = <PINMUX_GPIO159__FUNC_SCL11>,
\t\t\t <PINMUX_GPIO160__FUNC_SDA11>;
\t};
\tspi1_touch_pins: spi1-touch-pins {
\t\tpinmux = <PINMUX_GPIO50__FUNC_SPI1_CLK>,
\t\t\t <PINMUX_GPIO51__FUNC_SPI1_CSB>,
\t\t\t <PINMUX_GPIO52__FUNC_SPI1_MI>,
\t\t\t <PINMUX_GPIO53__FUNC_SPI1_MO>;
\t};
\ttouch_gpio_pins: touch-gpio-pins {
\t\tpinmux = <PINMUX_GPIO9__FUNC_GPIO9>,
\t\t\t <PINMUX_GPIO73__FUNC_GPIO73>,
\t\t\t <PINMUX_GPIO134__FUNC_GPIO134>;
\t};
\tdisplay_gpio_pins: display-gpio-pins {
\t\tpinmux = <PINMUX_GPIO41__FUNC_GPIO41>,
\t\t\t <PINMUX_GPIO64__FUNC_GPIO64>,
\t\t\t <PINMUX_GPIO72__FUNC_GPIO72>,
\t\t\t <PINMUX_GPIO122__FUNC_GPIO122>;
\t};
\tspi2_fingerprint_pins: spi2-fingerprint-pins {
\t\tpinmux = <PINMUX_GPIO11__FUNC_SPI2_CLK>,
\t\t\t <PINMUX_GPIO12__FUNC_SPI2_CSB>,
\t\t\t <PINMUX_GPIO13__FUNC_SPI2_MI>,
\t\t\t <PINMUX_GPIO14__FUNC_SPI2_MO>;
\t};
\tfingerprint_gpio_pins: fingerprint-gpio-pins {
\t\tpinmux = <PINMUX_GPIO8__FUNC_GPIO8>,
\t\t\t <PINMUX_GPIO60__FUNC_GPIO60>;
\t};
\tspi3_ese_pins: spi3-ese-pins {
\t\tpinmux = <PINMUX_GPIO27__FUNC_SPI3_CLK>,
\t\t\t <PINMUX_GPIO28__FUNC_SPI3_CSB>,
\t\t\t <PINMUX_GPIO29__FUNC_SPI3_MI>,
\t\t\t <PINMUX_GPIO30__FUNC_SPI3_MO>;
\t};
\tnfc_gpio_pins: nfc-gpio-pins {
\t\tpinmux = <PINMUX_GPIO37__FUNC_GPIO37>,
\t\t\t <PINMUX_GPIO38__FUNC_GPIO38>,
\t\t\t <PINMUX_GPIO84__FUNC_GPIO84>;
\t};
\tmsdc2_pins: msdc2-pins {
\t\tpinmux = <PINMUX_GPIO78__FUNC_MSDC2_CLK>,
\t\t\t <PINMUX_GPIO79__FUNC_MSDC2_CMD>,
\t\t\t <PINMUX_GPIO80__FUNC_MSDC2_DAT0>,
\t\t\t <PINMUX_GPIO81__FUNC_MSDC2_DAT1>,
\t\t\t <PINMUX_GPIO82__FUNC_MSDC2_DAT2>,
\t\t\t <PINMUX_GPIO83__FUNC_MSDC2_DAT3>;
\t};
};
"""

PINFUNC = "\n".join(
    f"#define PINMUX_GPIO{g}__FUNC_{f} (MTK_PIN_NO({g}) | 0)"
    for g, f in [(207, "UTXD0"), (208, "URXD0"), (137, "SCL0"),
                 (138, "SDA0"), (143, "SCL3"), (144, "SDA3"),
                 (147, "SCL5"), (148, "SDA5"), (149, "SCL6"),
                 (150, "SDA6"), (159, "SCL11"), (160, "SDA11"),
                 (50, "SPI1_CLK"), (51, "SPI1_CSB"), (52, "SPI1_MI"),
                 (53, "SPI1_MO"), (9, "GPIO9"), (73, "GPIO73"),
                 (134, "GPIO134"), (41, "GPIO41"), (64, "GPIO64"),
                 (72, "GPIO72"), (122, "GPIO122"), (11, "SPI2_CLK"),
                 (12, "SPI2_CSB"), (13, "SPI2_MI"), (14, "SPI2_MO"),
                 (8, "GPIO8"), (60, "GPIO60"), (27, "SPI3_CLK"),
                 (28, "SPI3_CSB"), (29, "SPI3_MI"), (30, "SPI3_MO"),
                 (37, "GPIO37"), (38, "GPIO38"), (84, "GPIO84"),
                 (78, "MSDC2_CLK"), (79, "MSDC2_CMD"),
                 (80, "MSDC2_DAT0"), (81, "MSDC2_DAT1"),
                 (82, "MSDC2_DAT2"), (83, "MSDC2_DAT3")])


def mutant(old, new, count=1):
    assert old in PRISTINE, f"mutant anchor missing: {old!r}"
    out = PRISTINE.replace(old, new, count)
    assert out != PRISTINE
    return out


class TestPinmuxDisplay(unittest.TestCase):
    def assertFails(self, text, other=None, pinfunc=None):
        self.assertTrue(checker.check_text(text, other, pinfunc),
                        "checker accepted a mutant (not fail-closed)")

    def test_pristine_passes(self):
        self.assertEqual(checker.check_text(PRISTINE), [])

    def test_pristine_with_pinfunc_passes(self):
        self.assertEqual(checker.check_text(PRISTINE, {}, PINFUNC), [])

    def test_missing_display_group_fails(self):
        self.assertFails(mutant("display-gpio-pins", "display-pins"))

    def test_display_alt_mux_lcm_rst_fails(self):
        self.assertFails(mutant("PINMUX_GPIO41__FUNC_GPIO41",
                                "PINMUX_GPIO41__FUNC_LCM_RST"))

    def test_display_alt_mux_dsi2_te_fails(self):
        self.assertFails(mutant("PINMUX_GPIO64__FUNC_GPIO64",
                                "PINMUX_GPIO64__FUNC_DSI2_TE"))

    def test_display_alt_mux_msdc1_clk_fails(self):
        self.assertFails(mutant("PINMUX_GPIO72__FUNC_GPIO72",
                                "PINMUX_GPIO72__FUNC_MSDC1_CLK"))

    def test_display_missing_esd_pin_fails(self):
        self.assertFails(mutant(
            ",\n\t\t\t <PINMUX_GPIO122__FUNC_GPIO122>", ""))

    def test_double_claim_touch_avdd_in_display_fails(self):
        self.assertFails(mutant("PINMUX_GPIO122__FUNC_GPIO122",
                                "PINMUX_GPIO73__FUNC_GPIO73"))

    def test_double_claim_new_group_fails(self):
        self.assertFails(PRISTINE.replace(
            "\tmsdc2_pins:",
            "\textra_pins: extra-pins {\n"
            "\t\tpinmux = <PINMUX_GPIO41__FUNC_GPIO41>;\n\t};\n"
            "\tmsdc2_pins:"))

    def test_bias_pull_up_without_evidence_fails(self):
        self.assertFails(mutant(
            "\t\tpinmux = <PINMUX_GPIO41__FUNC_GPIO41>,",
            "\t\tbias-pull-up;\n"
            "\t\tpinmux = <PINMUX_GPIO41__FUNC_GPIO41>,"))

    def test_drive_strength_without_evidence_fails(self):
        self.assertFails(mutant(
            "\t\tpinmux = <PINMUX_GPIO9__FUNC_GPIO9>,",
            "\t\tdrive-strength = <8>;\n"
            "\t\tpinmux = <PINMUX_GPIO9__FUNC_GPIO9>,"))

    def test_pio_okay_fails(self):
        self.assertFails(mutant('status = "disabled";',
                                'status = "okay";'))

    def test_pio_ok_alias_fails(self):
        self.assertFails(mutant('status = "disabled";',
                                'status = "ok";'))

    def test_pinctrl0_in_pinmux_fails(self):
        self.assertFails(PRISTINE + "\n&spi1 {\n"
                         "\tpinctrl-0 = <&spi1_touch_pins>;\n};\n")

    def test_pinctrl0_in_other_dts_fails(self):
        self.assertFails(PRISTINE, {"mt6899-rodin.dts":
                                    "&dsi0 { pinctrl-0 = "
                                    "<&display_gpio_pins>; };"})
        # Same reference inside a comment is not a consumer.
        self.assertEqual(checker.check_text(
            PRISTINE, {"x.dts": "/* no pinctrl-0 yet */ &pio {};"}), [])

    def test_unknown_macro_vs_pinfunc_fails(self):
        self.assertFails(mutant("PINMUX_GPIO41__FUNC_GPIO41",
                                "PINMUX_GPIO41__FUNC_NOPE"),
                         pinfunc=PINFUNC)

    def test_touch_spi_pin_changed_fails(self):
        self.assertFails(mutant("PINMUX_GPIO50__FUNC_SPI1_CLK",
                                "PINMUX_GPIO50__FUNC_GPIO50"))

    def test_raw_cell_fails_closed(self):
        self.assertFails(mutant("<PINMUX_GPIO41__FUNC_GPIO41>",
                                "<0x2900>"))

    def test_empty_input_fails_closed(self):
        self.assertFails("")

    def test_unterminated_comment_fails_closed(self):
        self.assertFails(PRISTINE + "\n/* dangling")


if __name__ == "__main__":
    unittest.main(verbosity=2)
