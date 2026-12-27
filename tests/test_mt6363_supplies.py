#!/usr/bin/env python3
"""Testes lane 38 em memoria (exec nao escreve nesta VM)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))

from check_mt6363_supplies import RAILS, check_binding, check_driver, check_dts
from emenda_mt6363 import transform

VENDOR_NAMES = [n.replace("vio0p75", "vio075").replace("vrf0p9", "vrf09")
                .replace("vrf-io18", "vrfio18") for n in RAILS]


def vendor_fixture():
    out = ['compatible = "mediatek,mt6363";']
    for n in VENDOR_NAMES + ["isink-load"]:
        label = "mt6363_" + n.replace("-", "_")
        out.append(f"\t\t\t{label}: {n} {{")
        out.append(f'\t\t\t\tregulator-compatible = "{n.upper()}";')
        out.append(f'\t\t\t\tregulator-name = "{label}";')
        if n != "isink-load":
            out.append("\t\t\t\tregulator-min-microvolt = <300000>;")
            out.append("\t\t\t\tregulator-max-microvolt = <1193750>;")
            out.append("\t\t\t\tregulator-enable-ramp-delay = <180>;")
            out.append("\t\t\t\tregulator-allowed-modes = <0 2>;")
        out.append("\t\t\t};")
    return "\n".join(out)


GOOD = transform(vendor_fixture())
BINDING = (Path(__file__).parent.parent /
           "Documentation/devicetree/bindings/mfd/"
           "mediatek,mt6363.yaml").read_text()
DRIVER = (".reg_bits = 16,\n.val_bits = 8,\n"
          "domain = irq_find_host(p);\nif (!domain) return -EPROBE_DEFER;\n"
          "fwspec.param_count = 3;\n")


class T(unittest.TestCase):
    def test_baseline(self):
        self.assertEqual(check_dts(GOOD), [])
        self.assertEqual(check_binding(BINDING), [])
        self.assertEqual(check_driver(DRIVER), [])

    def test_negatives_dts(self):
        cases = [
            GOOD.replace('status = "disabled";', 'status = "okay";', 1),
            GOOD.replace("vemc {", "vemc {\n\t\t\t\tregulator-always-on;"),
            GOOD.replace("#interrupt-cells = <3>", "#interrupt-cells = <2>"),
            GOOD.replace("regulators@30", "regulators"),
            GOOD.replace("reg = <0x30>;", ""),
            GOOD.replace("vio0p75", "vio075"),
            GOOD.replace("vs1-ldo1-supply = <&mt6363_vs1>",
                         "vs1-ldo1-supply = <&mt6363_vs2>"),
            GOOD.replace("vs3-ldo2-supply = <&mt6363_vs3>;",
                         "vs3-ldo2-supply = <&mt6363_vs3>;\n"
                         "\t\t\tvsys-vbuck1-supply = <&mt6363_vs1>;"),
            GOOD.replace("mt6363_vemc: vemc", "mt6363_vemc: vemcX"),
            GOOD + "\n&ufshci { vcc-supply = <&mt6363_vemc>; };\n",
        ]
        for i, c in enumerate(cases):
            self.assertTrue(check_dts(c), f"caso {i} devia falhar")

    def test_negatives_binding_driver(self):
        self.assertTrue(check_binding(BINDING.replace("const: 3", "const: 2")))
        self.assertTrue(check_driver(DRIVER.replace(".val_bits = 8",
                                                    ".val_bits = 16")))
        self.assertTrue(check_driver(DRIVER.replace("-EPROBE_DEFER", "-ENODEV")))
        self.assertTrue(check_driver(DRIVER.replace("param_count = 3",
                                                    "param_count = 2")))

    def test_matching_frouxo(self):
        # Substring casava prefixo numerico e comentario (lane
        # caca3b-07): cada mutante passava [] antes do fix.
        self.assertTrue(check_binding(
            BINDING.replace("const: 3", "const: 30")))
        self.assertTrue(check_binding(
            BINDING.replace("const: 1", "const: 10", 1)))
        self.assertTrue(check_driver(DRIVER.replace(
            ".val_bits = 8", ".val_bits = 80")))
        self.assertTrue(check_driver(DRIVER.replace(
            "param_count = 3", "param_count = 30")))
        self.assertTrue(check_driver(
            "/* .reg_bits = 16 .val_bits = 8 "
            "fwspec.param_count = 3 */\n"))
        self.assertTrue(check_dts(GOOD.replace(
            'compatible = "mediatek,mt6363";',
            '// compatible = "mediatek,mt6363";', 1)))
        self.assertTrue(check_dts(GOOD.replace(
            'status = "disabled";', '// status = "disabled";', 1)))

    def test_transform_fail_closed(self):
        with self.assertRaises(ValueError):
            transform('compatible = "mediatek,mt6363";')
        with self.assertRaises(ValueError):
            transform(vendor_fixture().replace("isink-load", "isink2"))
        with self.assertRaises(ValueError):
            transform(vendor_fixture().replace(
                "regulator-min-microvolt = <300000>;", "", 1))


if __name__ == "__main__":
    unittest.main()
