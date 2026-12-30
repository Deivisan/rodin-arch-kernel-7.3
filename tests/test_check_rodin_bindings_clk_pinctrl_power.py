# SPDX-License-Identifier: GPL-2.0-only
"""Tests for scripts/check-rodin-bindings-clk-pinctrl-power.py."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

SCRIPT = (Path(__file__).resolve().parents[1] / "scripts" /
          "check-rodin-bindings-clk-pinctrl-power.py")
spec = importlib.util.spec_from_file_location("checker", SCRIPT)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def make_tree(tmp_path, dts_text, drop_binding=None):
    dts = tmp_path / "arch/arm64/boot/dts/mediatek"
    dts.mkdir(parents=True)
    (dts / "mt6899-test.dtsi").write_text(dts_text)
    bindings = tmp_path / "Documentation/devicetree/bindings"
    for compat, rel in checker.COVERAGE.items():
        if rel == drop_binding:
            continue
        path = bindings / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a") as fh:
            fh.write(f"compatible:\n  enum:\n    - {compat}\n")
    return tmp_path


class BindingsClkPinctrlPower(unittest.TestCase):
    def test_covered_tree_passes(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        tmp_path = Path(tmp.name)
        root = make_tree(tmp_path, 'x { compatible = "mediatek,mt6899-topckgen";'
                                   ' status = "disabled"; };')
        self.assertEqual(checker.check(root), [])


    def test_uncovered_clk_compatible_fails(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        tmp_path = Path(tmp.name)
        root = make_tree(tmp_path, 'x { compatible = "mediatek,mt6899-vlp-clk";'
                                   ' status = "disabled"; };')
        errors = checker.check(root)
        self.assertTrue(any("mt6899-vlp-clk" in e for e in errors))


    def test_missing_binding_file_fails(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        tmp_path = Path(tmp.name)
        root = make_tree(tmp_path, 'x { compatible = "mediatek,mt6899-pinctrl"; };',
                         drop_binding="pinctrl/mediatek,mt6899-pinctrl.yaml")
        errors = checker.check(root)
        self.assertTrue(any("binding missing" in e for e in errors))


    def test_upstream_allowlist_passes(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        tmp_path = Path(tmp.name)
        root = make_tree(tmp_path, 'x { compatible = "fixed-clock"; };'
                                   'y { compatible = "mediatek,mt6363-regulator"; };')
        self.assertEqual(checker.check(root), [])


if __name__ == "__main__":
    unittest.main()
