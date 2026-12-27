#!/usr/bin/env python3
"""F-BND bindings so USB: positive on real tree, negatives fail.

UFS fora: binding+checker proprios ja na main (double-count).

Mutations are in-memory (validate() over texts): no tree is
touched and no temporary directory is needed.
"""
import importlib.util
import os
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "chk", ROOT / "scripts/check-rodin-usb-bindings.py")
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

# In staging the DTS lives in ../base (copied from c05b172);
# once applied it is ROOT itself.
BASES = [Path(os.environ["RODIN73_REPO"])] if os.environ.get(
    "RODIN73_REPO") else [ROOT, ROOT.parent / "base"]
FILES = list(chk.SCHEMAS) + [chk.USB_DTSI]


def load_texts():
    texts = {}
    for rel in FILES:
        for base in BASES:
            if (base / rel).is_file():
                texts[rel] = (base / rel).read_text()
                break
    return texts


class UsbBindings(unittest.TestCase):
    def mutated(self, rel, old, new):
        texts = load_texts()
        self.assertIn(rel, texts, f"missing {rel}")
        self.assertIn(old, texts[rel], f"anchor missing in {rel}")
        texts[rel] = texts[rel].replace(old, new, 1)
        return chk.validate(texts)

    def test_real_tree_passes(self):
        self.assertEqual(chk.validate(load_texts()), [])

    def test_usb_okay_fails(self):
        errs = self.mutated(chk.USB_DTSI, 'maximum-speed = "high-speed";\n'
                            '\t\t\tstatus = "disabled";',
                            'maximum-speed = "high-speed";\n'
                            '\t\t\tstatus = "okay";')
        self.assertTrue(any("okay" in e for e in errs), errs)



    def test_dwc3_fails(self):
        errs = self.mutated(chk.USB_DTSI, '"mediatek,mtk-xhci"',
                            '"snps,dwc3"')
        self.assertTrue(any("DWC3" in e or "compatible" in e
                            for e in errs), errs)

    def test_vendor_prop_fails(self):
        errs = self.mutated(chk.USB_DTSI, 'dr_mode = "otg";',
                            'dr_mode = "otg";\n\t\t\tbootmode = <1>;')
        self.assertTrue(any("props" in e for e in errs), errs)

    def test_provider_ref_on_disabled_fails(self):
        errs = self.mutated(chk.USB_DTSI, 'dr_mode = "otg";',
                            'dr_mode = "otg";\n\t\t\tclocks = <&x 1>;')
        self.assertTrue(any("props" in e for e in errs), errs)

    def test_duplicate_prop_fails(self):
        errs = self.mutated(chk.USB_DTSI,
                            'interrupts = <0 698 4>;',
                            'interrupts = <0 698 4>;\n\t\t\t\t'
                            'interrupts = <0 699 4>;')
        self.assertTrue(any("duplicate" in e for e in errs), errs)

    def test_wrong_reg_irq_fail(self):
        errs = self.mutated(chk.USB_DTSI, "0x11201000 0 0x2e00",
                            "0x11201000 0 0x1000")
        self.assertTrue(any("reg" in e for e in errs), errs)
        errs = self.mutated(chk.USB_DTSI, "interrupts = <0 697 4>;",
                            "interrupts = <0 696 4>;")
        self.assertTrue(any("interrupts" in e for e in errs), errs)

    def test_schema_gate_removed_fails(self):
        rel = f"{chk.B}/usb/mediatek,mt6899-mtu3.yaml"
        errs = self.mutated(rel, "unevaluatedProperties: false",
                            "unevaluatedProperties: true")
        self.assertTrue(any("unevaluatedProperties" in e
                            for e in errs), errs)

    def test_schema_example_okay_fails(self):
        rel = f"{chk.B}/usb/mediatek,mt6899-mtu3.yaml"
        errs = self.mutated(rel, 'status = "disabled";',
                            'status = "okay";')
        self.assertTrue(any("example" in e for e in errs), errs)

    def test_child_pattern_mismatch_fails(self):
        # noite-0453/05: ^xhci@ / ^usb[23]-phy@ matched no real
        # child (xhci0@, usb2-phy0@, usb3-phy0@); reverting the
        # fixed patterns must fail, not pass green.
        rel = f"{chk.B}/usb/mediatek,mt6899-mtu3.yaml"
        errs = self.mutated(rel, '"^xhci0@[0-9a-f]+$"',
                            '"^xhci@[0-9a-f]+$"')
        self.assertTrue(any("patternProperties" in e
                            for e in errs), errs)
        rel = f"{chk.B}/phy/mediatek,mt6899-xsphy.yaml"
        errs = self.mutated(rel, '"^usb[23]-phy0@[0-9a-f]+$"',
                            '"^usb[23]-phy@[0-9a-f]+$"')
        self.assertTrue(any("patternProperties" in e
                            for e in errs), errs)

    def test_missing_schema_fails(self):
        texts = load_texts()
        del texts[f"{chk.B}/phy/mediatek,mt6899-xsphy.yaml"]
        errs = chk.validate(texts)
        self.assertTrue(any("missing schema" in e for e in errs), errs)

    def test_xsphy_nodename_fora_do_pattern_fails(self):
        # Regressao caca2/08: usb2-phy0@ nao casa pattern
        # local nem upstream; disabled mascarava.
        rel = f"{chk.B}/phy/mediatek,mt6899-xsphy.yaml"
        errs = self.mutated(rel, "usb-phy@11c90000",
                            "usb2-phy0@11c90000")
        self.assertTrue(any("nodename" in e or "child" in e
                            for e in errs), errs)
        errs = self.mutated(chk.USB_DTSI, "usb-phy@11c93400",
                            "usb3-phy0@11c93400")
        self.assertTrue(any("nodename" in e for e in errs), errs)


if __name__ == "__main__":
    unittest.main()
