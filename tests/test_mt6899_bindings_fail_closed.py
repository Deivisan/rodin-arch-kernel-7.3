#!/usr/bin/env python3
"""Lane01 bindings: 5 YAMLs fail-closed, compatibles exist in DTS.

NAO-FLASHABLE HW=0: bindings describe disabled nodes only; this
test enables nothing. dt_binding_check needs dt-schema (absent in
this VM) -- YAML parse + unevaluatedProperties + compatible
presence is the offline gate.
"""
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
B = ROOT / "Documentation/devicetree/bindings"
FILES = {
    "power/mediatek,mt6899-power-controller.yaml": [
        "mediatek,mt6899-power-controller",
        "mediatek,mt6899-hfrp-power-controller"],
    "soc/mediatek,mt6899-hw-ccf.yaml": [
        "mediatek,mt6899-hw_ccf", "mediatek,mt6899-mm_hw_ccf"],
    "cpufreq/mediatek,cpufreq-hybrid.yaml": [
        "mediatek,cpufreq-hybrid", "mediatek,fdvfs"],
    "mfd/mediatek,mt6363.yaml": ["mediatek,mt6363"],
    "mfd/mediatek,mt6368.yaml": ["mediatek,mt6368"],
    "mfd/mediatek,mt6685.yaml": ["mediatek,mt6685"],
    "mfd/mediatek,mt6375.yaml": ["mediatek,mt6375"],
}


class Bindings(unittest.TestCase):
    def test_yaml_fail_closed(self):
        for rel in FILES:
            doc = yaml.safe_load((B / rel).read_text())
            self.assertTrue(
                doc.get("unevaluatedProperties") is False
                or doc.get("additionalProperties") is False, rel)
            self.assertTrue(doc.get("properties"), rel)

    def test_compatibles_in_dts_and_binding(self):
        dts = "\n".join(
            p.read_text() for p in
            (ROOT / "arch/arm64/boot/dts/mediatek").glob("mt6899*.dts*"))
        for rel, compats in FILES.items():
            text = (B / rel).read_text()
            for c in compats:
                self.assertIn(c, text, (rel, c))
                self.assertIn(f'"{c}"', dts, c)


if __name__ == "__main__":
    unittest.main()
