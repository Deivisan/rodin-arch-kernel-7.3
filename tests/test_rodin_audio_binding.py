#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Onda 2/3 audio: binding disabled-only, zero playback surface.

Fixture DTS is authorial and mirrors only the node shapes of
mt6899.dtsi/mt6899-rodin.dts (labels, compatibles, disabled at
SoC and board level); the checker cross-checks the real DTS when
the integrator runs it on the tree. Every mutation must FAIL:
a checker that cannot go red proves nothing. HW=0.
"""
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BINDING = ("Documentation/devicetree/bindings/sound/"
           "mediatek,mt6899-audio.yaml")

DTSI = """
/ {
\tsoc {
\t\tafe: mt6899-afe-pcm@11050000 {
\t\t\tcompatible = "mediatek,mt6899-sound";
\t\t\treg = <0 0x11050000 0 0x10000>;
\t\t\tinterrupts = <0 701 4>;
\t\t\t#address-cells = <2>;
\t\t\t#size-cells = <2>;
\t\t\tstatus = "disabled";
\t\t\tafe_clk: syscon@11050000 {
\t\t\t\tcompatible = "mediatek,mt6899-audiosys", "syscon";
\t\t\t\treg = <0 0x11050000 0 0x1000>;
\t\t\t\t#clock-cells = <1>;
\t\t\t\tstatus = "disabled";
\t\t\t};
\t\t};
\t\taudio_sram: audio-sram@11060000 {
\t\t\tcompatible = "mediatek,audio_sram";
\t\t\treg = <0 0x11060000 0 0x14000>;
\t\t\tprefer-mode = <0>;
\t\t\tmode-size = <0x14000 0x1aa00>;
\t\t\tblock-size = <0x1000>;
\t\t\tstatus = "disabled";
\t\t};
\t\tbtcvsd_snd: mtk-btcvsd-snd@18830000 {
\t\t\tcompatible = "mediatek,mtk-btcvsd-snd";
\t\t\treg = <0 0x18830000 0 0x2000>;
\t\t\tinterrupts = <0 438 4>;
\t\t\tstatus = "disabled";
\t\t};
\t};
\tsound: sound {
\t\tcompatible = "mediatek,mt6899-mt6368-sound";
\t\tmediatek,platform = <&afe>;
\t\tmediatek,ipm = <1>;
\t\tstatus = "disabled";
\t};
\tsnd_audio_dsp: snd-audio-dsp {
\t\tcompatible = "mediatek,snd-audio-dsp";
\t\tstatus = "disabled";
\t};
};
"""

DTS = """
&afe_clk { status = "disabled"; };
&afe { status = "disabled"; };
&audio_sram { status = "disabled"; };
&btcvsd_snd { status = "disabled"; };
&sound { status = "disabled"; };
&snd_audio_dsp { status = "disabled"; };
"""


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "check_rodin_audio_binding",
        ROOT / "scripts/check-rodin-audio-binding.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class AudioBindingTest(unittest.TestCase):
    def setUp(self):
        self.checker = load_checker()
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        dst = self.tmp / BINDING
        dst.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / BINDING, dst)
        dtsdir = self.tmp / "arch/arm64/boot/dts/mediatek"
        dtsdir.mkdir(parents=True)
        (dtsdir / "mt6899.dtsi").write_text(DTSI)
        (dtsdir / "mt6899-rodin.dts").write_text(DTS)
        self.binding = dst
        self.dtsi = dtsdir / "mt6899.dtsi"
        self.dts = dtsdir / "mt6899-rodin.dts"

    def fails(self):
        fails, _warns = self.checker.check(self.tmp)
        return fails

    def mutate_binding(self, old, new):
        text = self.binding.read_text()
        self.assertIn(old, text)
        self.binding.write_text(text.replace(old, new, 1))

    def test_clean_passes(self):
        self.assertEqual(self.fails(), [])

    def test_status_okay_in_binding_fails(self):
        self.mutate_binding("    const: disabled",
                            "    enum: [disabled, okay]")
        self.assertTrue(self.fails())

    def test_status_not_required_fails(self):
        self.mutate_binding("required:\n  - compatible\n  - status",
                            "required:\n  - compatible")
        self.assertTrue(self.fails())

    def test_fail_open_fails(self):
        self.mutate_binding("\nunevaluatedProperties: false\n",
                            "\nunevaluatedProperties: true\n")
        self.assertTrue(self.fails())

    def test_extra_amp_compatible_fails(self):
        self.mutate_binding("          - mediatek,snd-audio-dsp",
                            "          - mediatek,snd-audio-dsp\n"
                            "          - foursemi,fs19xx")
        self.assertTrue(self.fails())

    def test_dai_link_property_fails(self):
        self.mutate_binding("  status:\n    const: disabled",
                            "  dai-link:\n    type: object\n\n"
                            "  status:\n    const: disabled")
        self.assertTrue(self.fails())

    def test_clocks_property_fails(self):
        self.mutate_binding("  status:\n    const: disabled",
                            "  clocks:\n    maxItems: 4\n\n"
                            "  status:\n    const: disabled")
        self.assertTrue(self.fails())

    def test_example_okay_fails(self):
        text = self.binding.read_text()
        head, sep, tail = text.partition("examples:")
        self.binding.write_text(
            head + sep + tail.replace('status = "disabled"',
                                      'status = "okay"', 1))
        self.assertTrue(self.fails())

    def test_missing_conditional_fails(self):
        self.mutate_binding("      required:\n        - interrupts",
                            "      required:\n        - reg")
        self.assertTrue(self.fails())

    def test_missing_binding_fails(self):
        self.binding.unlink()
        self.assertTrue(self.fails())

    def test_dts_board_okay_fails(self):
        self.dts.write_text(DTS.replace(
            '&afe { status = "disabled"; };',
            '&afe { status = "okay"; };'))
        self.assertTrue(self.fails())

    def test_dts_dai_link_token_fails(self):
        self.dtsi.write_text(DTSI + "\n/* x */ dai-link { };\n")
        self.assertTrue(self.fails())

    def test_dts_fs19_token_fails(self):
        self.dts.write_text(DTS + '\namp { compatible = "fs19xx"; };\n')
        self.assertTrue(self.fails())

    def test_dts_extra_clocks_property_fails(self):
        # Antes: PASS (so status era conferido). clocks= arma caminho.
        self.dtsi.write_text(DTSI.replace(
            '\t\t\tstatus = "disabled";\n\t\t\tafe_clk',
            '\t\t\tclocks = <&afe_clk>;\n'
            '\t\t\tstatus = "disabled";\n\t\t\tafe_clk', 1))
        self.assertTrue(self.fails())

    def test_dts_extra_child_fails(self):
        self.dtsi.write_text(DTSI.replace(
            'mediatek,ipm = <1>;\n\t\tstatus = "disabled";',
            'mediatek,ipm = <1>;\n\t\tstatus = "disabled";\n'
            '\t\textra { status = "okay"; };', 1))
        self.assertTrue(self.fails())

    def test_dts_extra_compatible_string_fails(self):
        self.dtsi.write_text(DTSI.replace(
            '"mediatek,mt6899-sound"',
            '"mediatek,mt6899-sound", "evil,extra"', 1))
        self.assertTrue(self.fails())

    def test_dts_override_extra_property_fails(self):
        self.dts.write_text(DTS.replace(
            '&sound { status = "disabled"; };',
            '&sound { clocks = <&afe_clk>; '
            'status = "disabled"; };'))
        self.assertTrue(self.fails())

    def test_dts_duplicate_property_fails(self):
        self.dts.write_text(DTS.replace(
            '&afe { status = "disabled"; };',
            '&afe { status = "disabled"; status = "disabled"; };'))
        self.assertTrue(self.fails())

    def test_binding_syscon_child_extra_prop_fails(self):
        self.mutate_binding(
            '      "#clock-cells":\n        const: 1',
            '      "#clock-cells":\n        const: 1\n'
            '      clocks:\n        maxItems: 1')
        self.assertTrue(self.fails())

    def test_dts_node_dropped_fails(self):
        self.dtsi.write_text(DTSI.replace(
            '"mediatek,snd-audio-dsp"', '"mediatek,other-dsp"'))
        self.assertTrue(self.fails())


if __name__ == "__main__":
    unittest.main()
