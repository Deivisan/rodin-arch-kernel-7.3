#!/usr/bin/env python3
"""Testes lane 46: fixture sintetica rotulada (23 rails gerados
pelo nome; prova real = run.sh sobre mt6899.dtsi local + dtc
deivihome). Negativos fail-closed: okay, always-on, supply,
cells=2, regulators@ inventado, interrupts mt6685 inventado,
RTC alongado, enum combinado, rail faltando, fonte com okay.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from check_mt6368_mt6685 import RAILS, check_all
from emenda_mt6368_mt6685 import emenda

HERE = (Path(__file__).parent.parent /
        "Documentation/devicetree/bindings/mfd")
B68 = (HERE / "mediatek,mt6368.yaml").read_text()
B85 = (HERE / "mediatek,mt6685.yaml").read_text()


def fixture():
    rails = "\n".join(
        f'\t\t\t\tmt6368_{n.replace("-", "_")}: {n} {{\n'
        f'\t\t\t\t\tregulator-compatible = "{n.upper()}";\n'
        f'\t\t\t\t\tregulator-name = "mt6368_{n}";\n'
        f'\t\t\t\t}};' for n in RAILS)
    return f"""
\tmt6685_mfd: mt6685@9 {{
\t\tcompatible = "mediatek,mt6685";
\t\treg = <0x9 0>;
\t\tmt6685_rtc: mt6685_rtc {{
\t\t\tcompatible = "mediatek,mt6685-rtc";
\t\t\tinterrupt-parent = <&mt6685_mfd>;
\t\t\tinterrupts = <0x9 0>;
\t\t\tbase = <0x580>;
\t\t\t#address-cells = <1>;
\t\t\t#size-cells = <1>;
\t\t\tstatus = "disabled";
\t\t\tfg_init: fg-init@0 {{ reg = <0 0x1>; status = "disabled"; }};
\t\t\tfg_soc: fg-soc@1 {{ reg = <1 0x1>; status = "disabled"; }};
\t\t\text_32k: ext-32k@2 {{ reg = <2 0x1>; bits = <6 1>; status = "disabled"; }};
\t\t}};
\t}};
\tmt6368: second-pmic@5 {{
\t\tcompatible = "mediatek,mt6368";
\t\treg = <0x5 0>;
\t\tregulators {{
{rails}
\t\t}};
\t}};
"""


GOOD = emenda(fixture())


class Lane46(unittest.TestCase):
    def errs(self, dts=GOOD, b68=B68, b85=B85):
        return check_all(dts, b68, b85)

    def test_good(self):
        self.assertEqual(self.errs(), [])

    def test_dts_negativos(self):
        casos = [
            GOOD.replace('status = "disabled";\n\n\t\t\tregulators',
                         'status = "okay";\n\n\t\t\tregulators'),
            GOOD.replace("regulator-name = \"mt6368_vusb\";",
                         "regulator-name = \"mt6368_vusb\";\n"
                         "\t\t\t\t\tregulator-always-on;"),
            GOOD.replace("regulator-name = \"mt6368_vusb\";",
                         "regulator-name = \"mt6368_vusb\";\n"
                         "\t\t\t\t\tvin-supply = <&mt6368_vbuck1>;"),
            GOOD.replace("#interrupt-cells = <3>;\n\t\t\tstatus = \"disabled\";\n\n\t\t\tregulators",
                         "#interrupt-cells = <2>;\n\t\t\tstatus = \"disabled\";\n\n\t\t\tregulators"),
            GOOD.replace("regulators {", "regulators@30 {"),
            GOOD.replace("interrupts = <0x9 0>;",
                         "interrupts = <0x9 0 0>;"),
            GOOD.replace("base = <0x580>;", "reg = <0x580>;"),
            GOOD.replace("mt6368_vtp: vtp {", "mt6368_vtpX: vtpX {"),
            "",
        ]
        for i, c in enumerate(casos):
            with self.subTest(caso=i):
                self.assertTrue(self.errs(c), f"caso {i} passou")

    def test_binding_negativos(self):
        casos = [
            (B68.replace("const: 3", "const: 2"), B85),
            (B68.replace("regulators:", "regulators@30:"), B85),
            (B68.replace("regulator-always-on: false",
                         "regulator-always-on: true"), B85),
            (B68, B85.replace("const: 3", "const: 2")),
            (B68, B85.replace("  mt6685_rtc:",
                              "  regulators:\n    type: object\n"
                              "  mt6685_rtc:")),
            (B68, B85.replace("  mt6685_rtc:",
                              "  interrupts:\n    maxItems: 1\n"
                              "  mt6685_rtc:")),
            (B68.replace("const: mediatek,mt6368",
                         "enum:\n      - mediatek,mt6363\n"
                         "      - mediatek,mt6368"), B85),
        ]
        for i, (b68, b85) in enumerate(casos):
            with self.subTest(caso=i):
                self.assertTrue(self.errs(GOOD, b68, b85))

    def test_emenda_fail_closed(self):
        for src in (fixture().replace("mt6368_vtp: vtp",
                                       "mt6368_vtp: vtp2"),
                    fixture().replace('status = "disabled";\n\t\t\tfg_init',
                                      'status = "okay";\n\t\t\tfg_init'),
                    "sem pmic nenhum"):
            with self.assertRaises(ValueError):
                emenda(src)


if __name__ == "__main__":
    unittest.main()
