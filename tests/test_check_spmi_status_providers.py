#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Mutants for check-spmi-status-providers.py (HW=0).

Each mutant is a flip no pre-existing dtbs gate caught: board
override okay (DTS last-wins), child okay, nested okay inside an
override, missing head status, binding without status const,
duplicate bus definition. Baseline fixture must PASS.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_spmi_status_providers",
    ROOT / "scripts/ci/check-spmi-status-providers.py")
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)

DTSI = """\
/ {
\tsoc {
\t\tspmi: spmi@1cc04000 {
\t\t\tcompatible = "mediatek,mt6899-spmi";
\t\t\tstatus = "disabled";
\t\t\tmt6685_mfd: mt6685@9 {
\t\t\t\tcompatible = "mediatek,mt6685";
\t\t\t\treg = <0x9 0>;
\t\t\t\tstatus = "disabled";
\t\t\t};
\t\t\tmt6368: second-pmic@5 {
\t\t\t\tcompatible = "mediatek,mt6368";
\t\t\t\treg = <0x5 0>;
\t\t\t\tstatus = "disabled";
\t\t\t};
\t\t};
\t};
};
"""
FRAG = """\
&spmi {
\tmt6363: main-pmic@4 {
\t\tcompatible = "mediatek,mt6363";
\t\treg = <0x4 0>;
\t\tstatus = "disabled";
\t};
};
"""
BOARD = """\
&spmi { status = "disabled"; };
&mt6363 { status = "disabled"; };
&mt6368 { status = "disabled"; };
&mt6685_mfd { status = "disabled"; };
&mt6685_rtc { status = "disabled"; };
"""
BINDING = """\
properties:
  compatible:
    const: mediatek,example
  status:
    const: disabled

required:
  - compatible
  - status
"""
FILES = {
    "arch/arm64/boot/dts/mediatek/mt6899.dtsi": DTSI,
    "arch/arm64/boot/dts/mediatek/mt6899-mt6363.dtsi": FRAG,
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts": BOARD,
    "Documentation/devicetree/bindings/spmi/"
    "mediatek,mt6899-spmi.yaml": BINDING,
    "Documentation/devicetree/bindings/mfd/"
    "mediatek,mt6363.yaml": BINDING,
    "Documentation/devicetree/bindings/mfd/"
    "mediatek,mt6368.yaml": BINDING,
    "Documentation/devicetree/bindings/mfd/"
    "mediatek,mt6685.yaml": BINDING,
}


class SpmiStatusProviders(unittest.TestCase):
    def setUp(self):
        self.files = dict(FILES)

    def fails(self):
        texts = {pathlib.Path(r).name: t for r, t in
                 self.files.items() if "/dts/" in r}
        bindings = {r: t for r, t in self.files.items()
                    if r.endswith(".yaml")}
        return mod.check_texts(texts, bindings)

    def mutate(self, rel, old, new):
        self.assertIn(old, self.files[rel])
        self.files[rel] = self.files[rel].replace(old, new, 1)

    def assert_rejected(self, needle):
        fails = self.fails()
        self.assertTrue(any(needle in f for f in fails),
                        f"{needle!r} not in {fails}")

    def test_baseline_passes(self):
        self.assertEqual(self.fails(), [])

    def test_board_override_spmi_okay_fails(self):
        self.mutate("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
                    '&spmi { status = "disabled"; };',
                    '&spmi { status = "okay"; };')
        self.assert_rejected("&spmi override")

    def test_board_override_mt6368_okay_fails(self):
        self.mutate("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
                    '&mt6368 { status = "disabled"; };',
                    '&mt6368 { status = "okay"; };')
        self.assert_rejected("&mt6368 override")

    def test_nested_okay_inside_override_fails(self):
        self.mutate("arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
                    '&spmi { status = "disabled"; };',
                    '&spmi { status = "disabled";\n'
                    '\tsecond-pmic@5 { status = "okay"; }; };')
        self.assert_rejected("&spmi override")

    def test_child_definition_okay_fails(self):
        self.mutate("arch/arm64/boot/dts/mediatek/mt6899.dtsi",
                    'compatible = "mediatek,mt6368";\n'
                    '\t\t\t\treg = <0x5 0>;\n'
                    '\t\t\t\tstatus = "disabled";',
                    'compatible = "mediatek,mt6368";\n'
                    '\t\t\t\treg = <0x5 0>;\n'
                    '\t\t\t\tstatus = "okay";')
        self.assert_rejected("mt6368")

    def test_bus_status_missing_fails(self):
        self.mutate("arch/arm64/boot/dts/mediatek/mt6899.dtsi",
                    'compatible = "mediatek,mt6899-spmi";\n'
                    '\t\t\tstatus = "disabled";',
                    'compatible = "mediatek,mt6899-spmi";')
        self.assert_rejected("spmi: spmi@1cc04000 head status")

    def test_binding_status_const_removed_fails(self):
        self.mutate("Documentation/devicetree/bindings/mfd/"
                    "mediatek,mt6685.yaml",
                    "  status:\n    const: disabled\n", "")
        self.assert_rejected("mt6685.yaml: status not const")

    def test_binding_required_status_removed_fails(self):
        self.mutate("Documentation/devicetree/bindings/mfd/"
                    "mediatek,mt6368.yaml",
                    "  - status\n", "")
        self.assert_rejected("mt6368.yaml: required lacks status")

    def test_duplicate_bus_definition_fails(self):
        rel = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
        self.files[rel] += ('\nspmi: spmi@1cc04000 {\n'
                            '\tstatus = "disabled";\n};\n')
        self.assert_rejected("defined 2x")


if __name__ == "__main__":
    unittest.main()
