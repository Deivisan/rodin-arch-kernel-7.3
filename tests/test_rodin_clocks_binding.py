#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Mutantes do checker clocks:binding: GREEN na arvore, RED em
cada enfraquecimento (required, clocks, status, schema aberto,
fallback, outputs truncados, no DTS habilitado/com clocks)."""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/ci/check-rodin-clocks-binding.py"
BINDING = ROOT / ("Documentation/devicetree/bindings/clock/"
                  "mediatek,mt6899-clock.yaml")
DTSI = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"


def run(binding_text=None, dtsi_text=None):
    with tempfile.TemporaryDirectory() as td:
        b = pathlib.Path(td) / "binding.yaml"
        d = pathlib.Path(td) / "clocks.dtsi"
        b.write_text(binding_text if binding_text is not None
                     else BINDING.read_text())
        d.write_text(dtsi_text if dtsi_text is not None
                     else DTSI.read_text())
        return subprocess.run(
            [sys.executable, str(CHECKER), "--binding", str(b),
             "--dtsi", str(d)], capture_output=True, text=True)


class ClocksBinding(unittest.TestCase):
    def test_green(self):
        r = run()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_mutantes_binding(self):
        orig = BINDING.read_text()
        muts = {
            "sem required status": orig.replace("  - status\n", ""),
            "sem required clock-cells":
                orig.replace('  - "#clock-cells"\n', ""),
            "clocks liberado": orig.replace("clocks: false",
                                            "clocks: true"),
            "schema aberto": orig.replace(
                "unevaluatedProperties: false",
                "unevaluatedProperties: true"),
            "status okay": orig.replace("const: disabled",
                                        "const: okay"),
            "fallback livre": orig.replace(
                "      - mediatek,mt6899-pericfg_ao\n",
                "      - mediatek,mt6899-pericfg_ao\n"
                "      - syscon\n"),
            "outputs truncaveis": orig.replace(
                "      - const: tvdpll\n", ""),
            "exemplo sem pericfg": orig.replace(
                'compatible = "mediatek,mt6899-pericfg_ao"',
                'compatible = "mediatek,mt6899-topckgen"'),
            "clocks duplicado": orig.replace(
                "  clocks: false\n",
                "  clocks: false\n  clocks: true\n"),
            "allOf voter invertido": orig.replace(
                "          not:\n            contains:\n"
                "              enum:",
                "          contains:\n            enum:"),
            "exemplo com clocks": orig.replace(
                '            #clock-cells = <1>;\n'
                '            status = "disabled";\n        };\n'
                "\n        pericfg:",
                '            #clock-cells = <1>;\n'
                "            clocks = <&infra 0>;\n"
                '            status = "disabled";\n        };\n'
                "\n        pericfg:"),
        }
        for nome, texto in muts.items():
            with self.subTest(mutante=nome):
                self.assertNotEqual(texto, orig, "mutante nao aplicou")
                self.assertEqual(run(binding_text=texto).returncode, 1)

    def test_mutantes_dtsi(self):
        orig = DTSI.read_text()
        muts = {
            "no habilitado": orig.replace(
                'status = "disabled";', 'status = "okay";', 1),
            "no com clocks": orig.replace(
                "#clock-cells = <1>;",
                "#clock-cells = <1>;\n\t\t\tclocks = <&apmixedsys_clk 0>;",
                1),
            "voter no pericfg": orig.replace(
                'compatible = "mediatek,mt6899-pericfg_ao";',
                'compatible = "mediatek,mt6899-pericfg_ao";\n'
                "\t\t\tmediatek,hardware-voter = <&hw_ccf>;", 1),
            "no com clock-names": orig.replace(
                "#clock-cells = <1>;",
                '#clock-cells = <1>;\n\t\t\tclock-names = "x";', 1),
            "no com prop extra": orig.replace(
                "#clock-cells = <1>;",
                "#clock-cells = <1>;\n\t\t\tinterrupts = <0 1 4>;",
                1),
        }
        for nome, texto in muts.items():
            with self.subTest(mutante=nome):
                self.assertNotEqual(texto, orig, "mutante nao aplicou")
                self.assertEqual(run(dtsi_text=texto).returncode, 1)


if __name__ == "__main__":
    unittest.main()
