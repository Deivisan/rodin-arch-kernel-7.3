#!/usr/bin/env python3
"""Bindings mt6899-i2c/spi: positive on real tree, negatives fail-closed."""
import importlib.util
import os
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "chk", ROOT / "scripts/check-rodin-i2c-spi-bindings.py")
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

# In staging the DTS lives in the base repo; once applied it is ROOT.
BASE = Path(os.environ.get(
    "RODIN73_REPO",
    ROOT if (ROOT / chk.DTS).is_dir()
    else Path.home() / "workspace/kernel/73-consolidado-local/repo"))
FILES = [chk.I2C_YAML, chk.SPI_YAML,
         f"{chk.DTS}/mt6899-i2c-spi.dtsi",
         f"{chk.DTS}/mt6899-fingerprint.dtsi"]


def make_tree(tmp):
    for rel in FILES:
        src = ROOT / rel if (ROOT / rel).is_file() else BASE / rel
        dst = Path(tmp) / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    return Path(tmp)


class I2cSpiBindings(unittest.TestCase):
    def mutated(self, rel, old, new):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        root = make_tree(tmp)
        p = root / rel
        text = p.read_text()
        self.assertIn(old, text, f"mutation anchor missing in {rel}")
        p.write_text(text.replace(old, new, 1))
        return chk.check(root)

    def test_real_tree_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(chk.check(make_tree(tmp)), [])

    def test_status_okay_fails(self):
        errs = self.mutated(f"{chk.DTS}/mt6899-i2c-spi.dtsi",
                            'clock-div = <1>;\n\t\t\t#address-cells = <1>;\n'
                            '\t\t\t#size-cells = <0>;\n\t\t\tstatus = "disabled";',
                            'clock-div = <1>;\n\t\t\t#address-cells = <1>;\n'
                            '\t\t\t#size-cells = <0>;\n\t\t\tstatus = "okay";')
        self.assertTrue(any("status" in e for e in errs), errs)

    def test_status_removed_fails(self):
        errs = self.mutated(f"{chk.DTS}/mt6899-fingerprint.dtsi",
                            'interrupts = <GIC_SPI 754 IRQ_TYPE_LEVEL_HIGH>;\n'
                            '\t\t\t#address-cells = <1>;\n\t\t\t#size-cells = <0>;\n'
                            '\t\t\tstatus = "disabled";\n',
                            'interrupts = <GIC_SPI 754 IRQ_TYPE_LEVEL_HIGH>;\n'
                            '\t\t\t#address-cells = <1>;\n\t\t\t#size-cells = <0>;\n')
        self.assertTrue(any("status" in e for e in errs), errs)

    def test_fallback_mt6989_fails(self):
        errs = self.mutated(f"{chk.DTS}/mt6899-i2c-spi.dtsi",
                            'compatible = "mediatek,mt6899-i2c";',
                            'compatible = "mediatek,mt6899-i2c", '
                            '"mediatek,mt6989-i2c";')
        self.assertTrue(any("compatible" in e for e in errs), errs)

    def test_unknown_vendor_prop_fails(self):
        errs = self.mutated(f"{chk.DTS}/mt6899-i2c-spi.dtsi",
                            "clock-div = <1>;",
                            "clock-div = <1>;\n\t\t\tfifo-use-polling;")
        self.assertTrue(any("unknown props" in e for e in errs), errs)

    def test_wrong_reg_and_irq_fail(self):
        errs = self.mutated(f"{chk.DTS}/mt6899-i2c-spi.dtsi",
                            "0x11d00000", "0x11d01000")
        self.assertTrue(any("reg" in e for e in errs), errs)
        errs = self.mutated(f"{chk.DTS}/mt6899-i2c-spi.dtsi",
                            "interrupts = <0 753 4>;", "interrupts = <0 754 4>;")
        self.assertTrue(any("interrupts" in e for e in errs), errs)

    def test_spi3_gaining_tickdly_fails(self):
        errs = self.mutated(f"{chk.DTS}/mt6899-i2c-spi.dtsi",
                            'spi3: spi@11013800 {\n\t\t\tcompatible = '
                            '"mediatek,mt6899-spi";',
                            'spi3: spi@11013800 {\n\t\t\tcompatible = '
                            '"mediatek,mt6899-spi";\n'
                            "\t\t\tmediatek,tickdly = <1>, <0>;")
        self.assertTrue(any("spi3" in e for e in errs), errs)

    def test_open_binding_fails(self):
        errs = self.mutated(chk.I2C_YAML, "unevaluatedProperties: false",
                            "unevaluatedProperties: true")
        self.assertTrue(any("unevaluatedProperties" in e for e in errs), errs)

    def test_additional_properties_regression_fails(self):
        # additionalProperties cannot see the allOf $ref controller
        # schema, so it would reject its legitimate properties.
        errs = self.mutated(chk.SPI_YAML, "unevaluatedProperties: false",
                            "additionalProperties: false")
        self.assertTrue(any("additionalProperties" in e for e in errs), errs)

    def test_missing_binding_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(tmp)
            (root / chk.SPI_YAML).unlink()
            self.assertTrue(any("missing" in e for e in chk.check(root)))

    def test_duplicate_node_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_tree(tmp)
            p = root / chk.DTS / "mt6899-i2c-spi.dtsi"
            p.write_text(p.read_text() + '\nspi1: spi@11011800 {\n'
                         '\tcompatible = "mediatek,mt6899-spi";\n};\n')
            self.assertTrue(any("spi1" in e for e in chk.check(root)))


if __name__ == "__main__":
    unittest.main()
