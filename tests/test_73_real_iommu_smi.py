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
        self.assertIn("board overrides status-only", r.stdout)
        self.assertIn("zero extra &label refs", r.stdout)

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

    # G2 (noite-0400 lane10): provider wiring staged inside a
    # still-disabled board override must fail, not wait for the
    # status flip.  clk26m is a real label in mt6899.dtsi.
    def test_board_override_power_domains_fails(self):
        r = self.mutated(FILES[1], "&disp_iommu {",
                         "&disp_iommu {\n\tpower-domains = <&clk26m>;")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("board override must be exactly", r.stderr)

    def test_board_override_clocks_fails(self):
        r = self.mutated(FILES[1], "&smi_larb0 {",
                         "&smi_larb0 {\n\tclocks = <&clk26m>;")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("board override must be exactly", r.stderr)

    # G2: a consumer phandle under a property name outside the
    # enumerated iommus/larb/smi-supply list is still an extra
    # &label reference and must fail closed.
    def test_generic_label_phandle_in_soc_fails(self):
        r = self.mutated(
            FILES[2], '#include "mt6899-iommu-smi.dtsi"',
            '#include "mt6899-iommu-smi.dtsi"\n'
            'foo { bar = <&smi_larb0 0>; };')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("&smi_larb0 referenced 1x, want 0", r.stderr)

    # Vigia-0348 lane5: provider wiring staged inside a fragment
    # node evaded the old allowlist (exactly three tabs + "=").
    # dtc accepts any indentation, boolean properties and several
    # properties per line; all must fail while still disabled.
    def test_fragment_clocks_wrong_indent_fails(self):
        r = self.mutated(FILES[0], "\t\t\t#iommu-cells = <1>;",
                         "\t\t\t#iommu-cells = <1>;\n"
                         "\t\tclocks = <&topckgen_clk 0>;\n"
                         "\t\tclock-names = \"mm\";")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("extra properties", r.stderr)

    def test_fragment_boolean_prop_fails(self):
        r = self.mutated(FILES[0], "\t\t\t#iommu-cells = <1>;",
                         "\t\t\t#iommu-cells = <1>;\n"
                         "\t\t\tdma-coherent;")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("extra properties", r.stderr)

    def test_fragment_same_line_clocks_fails(self):
        r = self.mutated(FILES[0], "\t\t\t#iommu-cells = <1>;",
                         "\t\t\t#iommu-cells = <1>; "
                         "clocks = <&topckgen_clk 0>;")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("extra properties", r.stderr)

    def test_fragment_child_bank_node_fails(self):
        r = self.mutated(FILES[0], "\t\t\t#iommu-cells = <1>;",
                         "\t\t\t#iommu-cells = <1>;\n"
                         "\t\t\tbank@0 { reg = <0 0>; "
                         "status = \"disabled\"; };")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("child node", r.stderr)

    def test_fragment_duplicate_status_fails(self):
        r = self.mutated(FILES[0], "\t\t\t#iommu-cells = <1>;",
                         "\t\t\t#iommu-cells = <1>;\n"
                         "\t\t\tstatus = \"disabled\";")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("duplicate properties", r.stderr)


if __name__ == "__main__":
    unittest.main()
