#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane F6: IOMMU/SMI binding gate passes on the tree and fails
on mutations (temp copy of gated files, never the real tree).
Anti-skip: missing file is a failure, not a skip.
NAO-FLASHABLE, HW=0."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECK = ROOT / "scripts/check-rodin-iommu-binding.py"
FILES = ["arch/arm64/boot/dts/mediatek/mt6899-iommu-smi.dtsi",
         "Documentation/devicetree/bindings/iommu/mediatek,mt6899-iommu.yaml",
         "Documentation/devicetree/bindings/iommu/mediatek,mt6899-smi-common.yaml",
         "Documentation/devicetree/bindings/iommu/mediatek,mt6899-smi-larb.yaml"]


def run(root):
    return subprocess.run([sys.executable, str(CHECK), "--root", str(root)],
                          capture_output=True, text=True)


class IommuBindingGate(unittest.TestCase):
    def mutated(self, rel, old, new):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for f in FILES:
            (tmp / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / f, tmp / f)
        if old is None:  # delete file
            (tmp / rel).unlink()
        else:
            p = tmp / rel
            text = p.read_text()
            self.assertIn(old, text)
            p.write_text(text.replace(old, new, 1))
        return run(tmp)

    def test_tree_passes(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("4 bindings, 8 compatibles, 42 nos", r.stdout)

    def test_binding_removed_fails(self):
        self.assertNotEqual(self.mutated(FILES[1], None, None).returncode, 0)

    def test_status_okay_binding_fails(self):
        r = self.mutated(FILES[1], "const: disabled", "const: okay")
        self.assertNotEqual(r.returncode, 0)

    def test_additional_props_open_fails(self):
        r = self.mutated(FILES[3], "additionalProperties: false",
                         "additionalProperties: true")
        self.assertNotEqual(r.returncode, 0)

    def test_fallback_compatible_fails(self):
        r = self.mutated(FILES[0], '"mediatek,mt6899-disp-iommu";',
                         '"mediatek,mt6899-disp-iommu", "mediatek,mtk-iommu";')
        self.assertNotEqual(r.returncode, 0)

    def test_foreign_compatible_binding_fails(self):
        r = self.mutated(FILES[1], "- mediatek,mt6899-mdp-iommu",
                         "- mediatek,mt6899-mdp-iommu\n      - mediatek,mtk-iommu")
        self.assertNotEqual(r.returncode, 0)

    def test_larb_id_gap_fails(self):
        r = self.mutated(FILES[0], "mediatek,larb-id = <5>;",
                         "mediatek,larb-id = <6>;")
        self.assertNotEqual(r.returncode, 0)

    def test_dt_status_flip_fails(self):
        r = self.mutated(FILES[0], 'status = "disabled";',
                         'status = "okay";')
        self.assertNotEqual(r.returncode, 0)

    def test_required_dropped_fails(self):
        r = self.mutated(FILES[2], "  - mediatek,common-id\n", "")
        self.assertNotEqual(r.returncode, 0)

    def test_larb_cells_flip_fails(self):
        r = self.mutated(FILES[0], "#mediatek,larb-cells = <1>;",
                         "#mediatek,larb-cells = <2>;")
        self.assertNotEqual(r.returncode, 0)

    def test_larb_cells_required_dropped_fails(self):
        r = self.mutated(FILES[3], '  - "#mediatek,larb-cells"\n', "")
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
