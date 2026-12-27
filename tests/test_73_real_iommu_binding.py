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
         "Documentation/devicetree/bindings/iommu/mediatek,mt6899-smi-larb.yaml",
         "Documentation/devicetree/bindings/iommu/mediatek,rv-apummu-mt6899.yaml"]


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

    def test_unevaluated_props_open_fails(self):
        r = self.mutated(FILES[3], "unevaluatedProperties: false",
                         "unevaluatedProperties: true")
        self.assertNotEqual(r.returncode, 0)

    # lane02 noite-0753: regressao p/ forma fraca nao volta
    def test_additional_props_regression_fails(self):
        r = self.mutated(FILES[3], "unevaluatedProperties: false",
                         "additionalProperties: false")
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

    # lane04 coord-0015: passavam no gate regex (rc=0 medido)
    def test_larb_id_ref_sem_description_fails(self):
        r = self.mutated(
            FILES[3],
            "    description: SMI LARB id "
            "(vendor enumeration, gaps unlisted).\n", "")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("description", r.stderr)

    def test_larb_cells_const_dois_no_schema_fails(self):
        r = self.mutated(FILES[3], "const: 1\n    description: |",
                         "const: 2\n    description: |")
        self.assertNotEqual(r.returncode, 0)

    def test_larb_id_enum_gap_seis_fails(self):
        r = self.mutated(FILES[3], "32, 33, 34, 35, 36, 37, 38]",
                         "32, 33, 34, 35, 36, 37, 38, 6]")
        self.assertNotEqual(r.returncode, 0)

    def test_common_id_acoplamento_trocado_fails(self):
        r = self.mutated(FILES[2], "const: 2", "const: 0")
        self.assertNotEqual(r.returncode, 0)

    def test_prop_extra_no_schema_fails(self):
        r = self.mutated(FILES[3], "  status:\n    const: disabled",
                         "  clocks:\n    maxItems: 1\n"
                         "  status:\n    const: disabled")
        self.assertNotEqual(r.returncode, 0)

    def test_example_okay_fails(self):
        r = self.mutated(FILES[3], 'status = "disabled";',
                         'status = "okay";')
        self.assertNotEqual(r.returncode, 0)

    def test_larb_cells_required_dropped_fails(self):
        r = self.mutated(FILES[3], '  - "#mediatek,larb-cells"\n', "")
        self.assertNotEqual(r.returncode, 0)

    # lane02 noite-0753: reg pinado por id/compatible
    def test_larb_reg_pin_trocado_fails(self):
        r = self.mutated(FILES[3], "{const: 0x1440c000}",
                         "{const: 0x1440d000}")
        self.assertNotEqual(r.returncode, 0)

    def test_common_reg_pin_trocado_fails(self):
        r = self.mutated(FILES[2], "{const: 0x1e801000}",
                         "{const: 0x1e809000}")
        self.assertNotEqual(r.returncode, 0)

    def test_iommu_irq_pin_trocado_fails(self):
        r = self.mutated(FILES[1], "const: 672", "const: 667")
        self.assertNotEqual(r.returncode, 0)

    def test_reg_minitems_removido_fails(self):
        r = self.mutated(FILES[3], "  reg:\n    minItems: 1\n",
                         "  reg:\n")
        self.assertNotEqual(r.returncode, 0)

    def test_dt_larb_reg_trocado_fails(self):
        r = self.mutated(FILES[0], "reg = <0x0 0x1440c000",
                         "reg = <0x0 0x1440d000")
        self.assertNotEqual(r.returncode, 0)

    def test_dt_common_reg_trocado_fails(self):
        r = self.mutated(FILES[0], "reg = <0x0 0x1e806000",
                         "reg = <0x0 0x1e801000")
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
