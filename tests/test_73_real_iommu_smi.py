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
DTS = "arch/arm64/boot/dts/mediatek"
FILES = [f"{DTS}/mt6899-iommu-smi.dtsi",
         f"{DTS}/mt6899-rodin.dts",
         f"{DTS}/mt6899.dtsi",
         "arch/arm64/configs/rodin_defconfig"]
CAMERA = f"{DTS}/mt6899-camera.dtsi"
GPU = f"{DTS}/mt6899-gpu.dtsi"
USB = f"{DTS}/mt6899-usb.dtsi"
SHAPE = f"{DTS}/mt6899-rodin-display-ports-shape.dts"


def run(root):
    return subprocess.run([sys.executable, str(CHECK), "--root", str(root)],
                          capture_output=True, text=True)


class IommuSmiGate(unittest.TestCase):
    def _copy_tree(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        # Lane7: checker censuses every mt6899 DTS + Makefile.
        for f in sorted((ROOT / DTS).glob("mt6899*.dts*")):
            (tmp / DTS).mkdir(parents=True, exist_ok=True)
            shutil.copy(f, tmp / DTS / f.name)
        shutil.copy(ROOT / DTS / "Makefile.rodin",
                    tmp / DTS / "Makefile.rodin")
        (tmp / FILES[3]).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / FILES[3], tmp / FILES[3])
        return tmp

    def mutated(self, rel, old, new):
        tmp = self._copy_tree()
        p = tmp / rel
        text = p.read_text()
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1))
        return run(tmp)

    def appended(self, rel, extra):
        tmp = self._copy_tree()
        with open(tmp / rel, "a") as fh:
            fh.write(extra)
        return run(tmp)

    def test_tree_passes(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("42 nodes disabled x2", r.stdout)
        self.assertIn("board overrides status-only", r.stdout)
        self.assertIn("zero extra &label refs", r.stdout)
        self.assertIn("reachable DTS", r.stdout)
        self.assertIn("shape pinned unreachable", r.stdout)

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


    # Lane7 (produtividade-1941, base 5ba6784): consumer phandle
    # invented in an included fragment outside the old 3-file
    # census passed rc=0.  Every reachable DTS is now charged.
    def test_iommus_in_camera_fragment_fails(self):
        r = self.appended(CAMERA, "\nfoo { iommus = <&mdp_iommu 3>; };\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("mt6899-camera.dtsi: forbidden consumer", r.stderr)

    def test_larb_in_gpu_fragment_fails(self):
        r = self.appended(GPU, "\nfoo { mediatek,larb = <&smi_larb11 0>; };\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("mt6899-gpu.dtsi: forbidden consumer", r.stderr)

    def test_flip_in_late_fragment_fails(self):
        r = self.appended(USB, '\n&disp_iommu { status = "okay"; };\n')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("&disp_iommu referenced 1x, want 0", r.stderr)

    def test_decoy_label_definition_fails(self):
        r = self.appended(CAMERA, '\ndisp_iommu: iommu { status = "disabled"; };\n')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("disp_iommu: defined 1x, want 0", r.stderr)

    # Anti-decoy: quoted/commented phandle is not a phandle, and
    # a quoted override does not satisfy the disabled charge.
    def test_comment_and_string_decoys_pass(self):
        r = self.appended(CAMERA, "\n/* iommus = <&mdp_iommu 3>; */\n"
                                  'foo { bar = "mediatek,larb = <&smi_larb0 0>"; };\n')
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_string_decoy_override_fails(self):
        r = self.mutated(FILES[1],
                         '&disp_iommu {\n\tstatus = "disabled";\n};',
                         'foo { bar = "&disp_iommu { status = \\"disabled\\"; };"; };')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("board override must be exactly", r.stderr)

    # Shape staging file: pinned IDs, unreachable, not in build.
    def test_shape_growth_fails(self):
        r = self.mutated(SHAPE, "mediatek,larb = <&smi_larb0 1>, <&smi_larb1 32>;",
                         "mediatek,larb = <&smi_larb0 1>, <&smi_larb1 32>, <&smi_larb2 0>;")
        self.assertNotEqual(r.returncode, 0)

    def test_shape_included_fails(self):
        r = self.appended(FILES[1],
                          '\n#include "mt6899-rodin-display-ports-shape.dts"\n')
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("staging shape became reachable", r.stderr)

    def test_orphan_staging_phandle_fails(self):
        tmp = self._copy_tree()
        (tmp / DTS / "mt6899-orfao.dtsi").write_text(
            "foo { iommus = <&disp_iommu 9>; };\n")
        r = run(tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("mt6899-orfao.dtsi: forbidden consumer", r.stderr)

    # Lane3: unlabelled merge node in the fragment merges into
    # disp_iommu in the DTB, staging clocks while disabled; and
    # interrupts= belongs only to IOMMU nodes, never to a LARB.
    def test_fragment_unlabelled_merge_node_fails(self):
        r = self.appended(
            FILES[0],
            "\n\tiommu@1e816000 {\n\t\tclocks = <&clk26m 0>;\n\t};\n")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("content outside the 42 labelled", r.stderr)

    def test_fragment_interrupts_on_larb_fails(self):
        r = self.mutated(FILES[0], "mediatek,larb-id = <0>;",
                         "interrupts = <0 999 4>;\n"
                         "\t\t\tmediatek,larb-id = <0>;")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("exact DT form drift", r.stderr)


if __name__ == "__main__":
    unittest.main()
