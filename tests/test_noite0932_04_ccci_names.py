#!/usr/bin/env python3
"""noite-0932 lane04: ccif AP/MD reg+interrupt names pinned.

NAO-FLASHABLE, HW=0: source-level only.  The two CCIF windows
(AP 0x10209000, MD 0x1020a000) and SPIs (878, 879) must stay
named "ap", "md" in DTS and binding, so a future driver can
never silently map the MD window/IRQ as the AP one.  Nodes
stay disabled; nothing here arms the modem.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DTSI = ROOT / "arch/arm64/boot/dts/mediatek/mt6899-modem.dtsi"
YAML = (ROOT / "Documentation/devicetree/bindings/soc"
        / "mediatek,mt6899-ccci.yaml")


def node(text, label):
    m = re.search(rf"(?<![\w-]){label}\s*:\s*[\w@.-]+\s*\{{(.*?)\}};",
                  text, flags=re.S)
    assert m, label
    return m.group(1)


class TestCcciNames(unittest.TestCase):
    def test_ccif_names_ap_md(self):
        body = node(DTSI.read_text(), "ccifdriver")
        self.assertIn('reg-names = "ap", "md";', body)
        self.assertIn('interrupt-names = "ap", "md";', body)
        # order: AP window/IRQ first, MD second
        self.assertLess(body.index("0x10209000"),
                        body.index("0x1020a000"))
        self.assertLess(body.index("878"), body.index("879"))
        self.assertIn('status = "disabled";', body)

    def test_other_nodes_have_no_names(self):
        text = DTSI.read_text()
        for label in ("mddriver", "dpmaif"):
            body = node(text, label)
            self.assertNotIn("reg-names", body)
            self.assertNotIn("interrupt-names", body)

    def test_binding_pins_names(self):
        y = YAML.read_text()
        self.assertIn("reg-names:", y)
        self.assertIn("interrupt-names:", y)
        self.assertEqual(y.count("const: ap"), 2)
        self.assertEqual(y.count("const: md"), 2)
        self.assertIn("reg-names: false", y)
        self.assertIn("interrupt-names: false", y)


if __name__ == "__main__":
    unittest.main()
