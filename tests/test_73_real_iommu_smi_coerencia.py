#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes do gate de coerencia IOMMU/SMI (issue #24, G2).

Cada mutante quebra UM lado do conjunto (binding, DTS,
of_match, probe, defconfig) e o checker tem que reprovar:
coerencia de tres lados nao pode depender de constante
duplicada em cada checker vizinho. HW=0, nenhum flip.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = "scripts/check-rodin-iommu-smi-coerencia.py"
FILES = (
    "Documentation/devicetree/bindings/iommu/"
    "mediatek,mt6899-iommu.yaml",
    "Documentation/devicetree/bindings/iommu/"
    "mediatek,mt6899-smi-common.yaml",
    "Documentation/devicetree/bindings/iommu/"
    "mediatek,mt6899-smi-larb.yaml",
    "arch/arm64/boot/dts/mediatek/mt6899-iommu-smi.dtsi",
    "drivers/iommu/mtk-iommu-smi-mt6899.c",
    "drivers/iommu/Kconfig.mt6899-iommu-smi",
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/rodin-73-iommu-ext.config",
    CHECKER,
)
DTSI, SRC = FILES[3], FILES[4]
DEFCONFIG = FILES[6]


def run(root):
    return subprocess.run(
        [sys.executable, str(root / CHECKER), "--root", str(root)],
        capture_output=True, text=True)


class Coerencia(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="iommu-coer-"))
        self.addCleanup(shutil.rmtree, self.tmp)
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dst)

    def mutated(self, rel, old, new):
        p = self.tmp / rel
        text = p.read_text()
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1))
        return run(self.tmp)

    def test_tree_passes(self):
        r = run(self.tmp)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("binding==DTS==of_match", r.stdout)
        self.assertIn("zero iommus/larb", r.stdout)

    def test_binding_enum_drop_fails(self):
        r = self.mutated(FILES[0],
                         "      - mediatek,mt6899-mdp-iommu\n", "")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("binding", r.stderr)

    def test_of_match_rename_fails(self):
        r = self.mutated(SRC, '"mediatek,mt6899-smi-larb"',
                         '"mediatek,mt6899-smi-larb-x"')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("of_match", r.stderr)

    def test_dts_okay_flip_fails(self):
        r = self.mutated(DTSI, 'status = "disabled";',
                         'status = "okay";')
        self.assertNotEqual(r.returncode, 0)

    def test_iommus_consumer_phandle_fails(self):
        r = self.mutated(
            DTSI, '#iommu-cells = <1>;\n\t\t\tstatus = "disabled";',
            '#iommu-cells = <1>;\n\t\t\tiommus = <&disp_iommu 0>;\n'
            '\t\t\tstatus = "disabled";')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("consumidor", r.stderr)

    def test_larb_cells_drift_fails(self):
        r = self.mutated(DTSI, "#mediatek,larb-cells = <1>;",
                         "#mediatek,larb-cells = <2>;")
        self.assertNotEqual(r.returncode, 0)

    def test_probe_success_fails(self):
        r = self.mutated(SRC,
                         "return mtk_iommu_smi_mt6899_probe_gate(&deps);",
                         "return 0;")
        self.assertNotEqual(r.returncode, 0)

    def test_defconfig_symbol_flip_fails(self):
        r = self.mutated(DEFCONFIG,
                         "# CONFIG_MTK_MT6899_IOMMU_SMI is not set",
                         "CONFIG_MTK_MT6899_IOMMU_SMI=y")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("MTK_MT6899_IOMMU_SMI", r.stderr)

    def test_defconfig_core_flip_fails(self):
        r = self.mutated(DEFCONFIG,
                         "# CONFIG_IOMMU_SUPPORT is not set",
                         "CONFIG_IOMMU_SUPPORT=y")
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
