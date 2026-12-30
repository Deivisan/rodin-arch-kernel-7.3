#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutants for the MT6899 IOMMU/SMI skeleton gate: tree passes;
probe success/swap, MMIO token, consumer-reference scan
or single-cell declaration guard removed, symbol flip, Kconfig
select/imply/def_tristate, Makefile obj-y side door, census
#undef/redefine and removed compile-only object wire each
fail.  Mutations run on a temp copy of the gated files,
never the real tree.  NAO-FLASHABLE, HW=0."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECK = ROOT / "scripts/check-rodin-iommu-smi-driver.py"
FILES = ["drivers/iommu/mtk-iommu-smi-mt6899.c",
         "drivers/iommu/mtk-iommu-smi-mt6899.h",
         "drivers/iommu/Kconfig.mt6899-iommu-smi",
         "drivers/iommu/Makefile.mt6899-iommu-smi",
         "scripts/ci/mini-build.sh",
         "scripts/ci/inject_mt6899_overlay.py",
         "scripts/check-rodin-iommu-estrangeiro.py",
         "arch/arm64/configs/rodin_defconfig",
         "arch/arm64/configs/seed-off.config",
         "arch/arm64/configs/rodin-73-iommu-ext.config"]


def run(root):
    return subprocess.run([sys.executable, str(CHECK),
                           "--root", str(root)],
                          capture_output=True, text=True)


class IommuSmiDriverGate(unittest.TestCase):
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
        self.assertIn("compile-only", r.stdout)

    def test_probe_success_fails(self):
        r = self.mutated(FILES[0],
                         "return mtk_iommu_smi_mt6899_probe_gate(&deps);",
                         "return 0;")
        self.assertNotEqual(r.returncode, 0)

    def test_mmio_token_fails(self):
        r = self.mutated(FILES[0],
                         "return mtk_iommu_smi_mt6899_probe_gate(&deps);",
                         "writel(1, NULL);\n\treturn "
                         "mtk_iommu_smi_mt6899_probe_gate(&deps);")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("writel", r.stderr)

    def test_gate_domain_removed_fails(self):
        r = self.mutated(FILES[1], "deps->node_available & ~1", "0")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("header gate missing", r.stderr)

    def test_probe_claims_forced_fails(self):
        r = self.mutated(FILES[0],
                         "struct mtk_iommu_smi_mt6899_deps deps = { 0 };",
                         "struct mtk_iommu_smi_mt6899_deps deps = "
                         "{ 1, 1, 1, 1, 1, 1 };")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("all-zero", r.stderr)

    def test_dt_shape_guard_removed_fails(self):
        for old, new in (
                ("if (!mtk_iommu_smi_mt6899_dt_shape_ok(pdev)) {",
                 "if (0) {"),
                ("of_property_count_strings(np, \"compatible\") != 1",
                 "0"),
                ('"mediatek,larb-id"', '"mediatek,larb-xx"')):
            r = self.mutated(FILES[0], old, new)
            self.assertNotEqual(r.returncode, 0, old)
            self.assertIn("DT shape", r.stderr)

    def test_consumer_scan_removed_fails(self):
        for old, new in (
                ("return mtk_iommu_smi_mt6899_no_consumer(np);",
                 "return true;"),
                ('"iommus"', '"iommu"'),
                ('"mediatek,smi-supply"', '"mediatek,supply"'),
                ("for_each_of_allnodes(node)", "if (0)")):
            r = self.mutated(FILES[0], old, new)
            self.assertNotEqual(r.returncode, 0, old)
            self.assertIn("DT shape", r.stderr)

    def test_cells_arity_guard_removed_fails(self):
        # read_u32 alone would accept #iommu-cells = <1 7>:
        # dropping the exact-one-cell count must fail the gate.
        for old in ('of_property_count_u32_elems(np, '
                    '"#iommu-cells") != 1',
                    '"#mediatek,larb-cells") != 1'):
            r = self.mutated(FILES[0], old, "0")
            self.assertNotEqual(r.returncode, 0, old)
            self.assertIn("DT shape", r.stderr)

    def test_symbol_flip_fails(self):
        r = self.mutated(FILES[7],
                         "# CONFIG_MTK_MT6899_IOMMU_SMI is not set",
                         "CONFIG_MTK_MT6899_IOMMU_SMI=y")
        self.assertNotEqual(r.returncode, 0)

    def test_kconfig_select_fails(self):
        r = self.mutated(FILES[2], "\tdepends on OF\n",
                         "\tdepends on OF\n\tselect IOMMU_SUPPORT\n")
        self.assertNotEqual(r.returncode, 0)

    def test_header_census_drift_fails(self):
        r = self.mutated(FILES[1],
                         "#define MT6899_IOMMU_SMI_COMPAT_COUNT\t7",
                         "#define MT6899_IOMMU_SMI_COMPAT_COUNT\t8")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("header census drift", r.stderr)

    def test_static_assert_removed_fails(self):
        r = self.mutated(FILES[0],
                         "static_assert(sizeof(mtk_iommu_smi_"
                         "mt6899_of_match)",
                         "static_assert(1 || sizeof(mtk_iommu_smi_"
                         "mt6899_of_match)")
        self.assertNotEqual(r.returncode, 0)

    def test_makefile_obj_y_side_door_fails(self):
        r = self.mutated(FILES[3],
                         "obj-$(CONFIG_MTK_MT6899_IOMMU_SMI) += "
                         "mtk-iommu-smi-mt6899.o\n",
                         "obj-$(CONFIG_MTK_MT6899_IOMMU_SMI) += "
                         "mtk-iommu-smi-mt6899.o\n"
                         "obj-y += mtk-iommu-smi-mt6899.o\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("extra build line", r.stderr)

    def test_kconfig_imply_fails(self):
        r = self.mutated(FILES[2], "\tdepends on OF\n",
                         "\tdepends on OF\n\timply IOMMU_SUPPORT\n")
        self.assertNotEqual(r.returncode, 0)

    def test_kconfig_def_tristate_fails(self):
        r = self.mutated(FILES[2],
                         '\ttristate "MediaTek MT6899 IOMMU/SMI '
                         '(rodin, fail-closed skeleton)"\n',
                         "\tdef_tristate y\n")
        self.assertNotEqual(r.returncode, 0)

    def test_census_undef_redefine_fails(self):
        r = self.mutated(FILES[0],
                         "static_assert(sizeof(mtk_iommu_smi_"
                         "mt6899_of_match)",
                         "#undef MT6899_IOMMU_SMI_COMPAT_COUNT\n"
                         "#define MT6899_IOMMU_SMI_COMPAT_COUNT 8\n"
                         "static_assert(sizeof(mtk_iommu_smi_"
                         "mt6899_of_match)")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("census macro", r.stderr)

    def test_header_undef_redefine_fails(self):
        r = self.mutated(FILES[1], "#endif",
                         "#undef MT6899_IOMMU_SMI_COMPAT_COUNT\n"
                         "#define MT6899_IOMMU_SMI_COMPAT_COUNT 8\n"
                         "#endif")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("census", r.stderr)

    def test_probe_swapped_fails(self):
        r = self.mutated(FILES[0],
                         ".probe = mtk_iommu_smi_mt6899_probe,",
                         ".probe = outro_probe,")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(".probe", r.stderr)

    def test_latent_census_50_74_drift_fails(self):
        for old, new in (("latent_esperado_all=52",
                          "latent_esperado_all=49"),
                         ("checkpatch_esperado=76",
                          "checkpatch_esperado=75")):
            r = self.mutated(FILES[4], old, new)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("latent census", r.stderr)

    def test_object_wire_removed_fails(self):
        r = self.mutated(FILES[4],
                         "\tdrivers/iommu/mtk-iommu-smi-mt6899.o\n",
                         "")
        self.assertNotEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main()
