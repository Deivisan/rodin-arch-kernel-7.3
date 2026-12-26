#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane1774: IOMMU/SMI fail-closed gate must pass on the tree and
fail on a flipped fragment status / armed defconfig (mutations on
a temp copy of the four gated files, never the real tree).
NAO-FLASHABLE, HW=0."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECK = ROOT / "scripts/check-rodin-iommu-smi-disabled.py"
FILES = ["arch/arm64/boot/dts/mediatek/mt6899-iommu-smi.dtsi",
         "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
         "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
         "arch/arm64/configs/rodin_defconfig"]


def run(root):
    return subprocess.run([sys.executable, str(CHECK), "--root", str(root)],
                          capture_output=True, text=True)


class IommuSmiGate(unittest.TestCase):
    def mutated(self, rel, old, new):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for f in FILES:
            (tmp / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / f, tmp / f)
        p = tmp / rel
        text = p.read_text()
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1))
        return run(tmp)

    def test_tree_passes(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("42 nodes disabled x2", r.stdout)

    def test_fragment_flip_fails(self):
        r = self.mutated(FILES[0], 'status = "disabled";',
                         'status = "okay";')
        self.assertNotEqual(r.returncode, 0)

    def test_board_override_removed_fails(self):
        r = self.mutated(FILES[1], "&disp_iommu {", "&disp_iommu_x {")
        self.assertNotEqual(r.returncode, 0)

    def test_iommus_phandle_fails(self):
        r = self.mutated(FILES[1], "&mdp_iommu {",
                         "&mdp_iommu {\n\tiommus = <&disp_iommu 0>;")
        self.assertNotEqual(r.returncode, 0)

    def test_mtk_iommu_builtin_fails(self):
        r = self.mutated(FILES[3], "# CONFIG_MTK_IOMMU is not set",
                         "CONFIG_MTK_IOMMU=y")
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
