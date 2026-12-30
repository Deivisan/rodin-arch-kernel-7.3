#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutation tests for check-rodin-iommu-larb-ids.py (lane F3).

Builds a synthetic mediatek DTS dir from the pinned census, then
mutates one fact at a time; every mutation must fail the gate and
the unmutated tree (incl. a *-shape.dts consumer) must pass.
NAO-FLASHABLE, HW=0.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "check-rodin-iommu-larb-ids.py"
LARB_IDS = (0, 1, 2, 3, 4, 5, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17,
            18, 19, 20, 21, 22, 23, 25, 26, 27, 28, 29, 30, 32, 33,
            34, 35, 36, 37, 38)


def fragment():
    out = []
    for label, cid in (("smi_disp_common", 0), ("smi_mdp_common", 1),
                       ("smi_sysram_common", 2)):
        out.append(f'\t\t{label}: smi-x-comm@1000 {{\n'
                   f'\t\t\tmediatek,common-id = <{cid}>;\n'
                   f'\t\t\tstatus = "disabled";\n\t\t}};\n')
    for lid in LARB_IDS:
        out.append(f'\t\tsmi_larb{lid}: smi-larb{lid}@2000 {{\n'
                   f'\t\t\tmediatek,larb-id = <{lid}>;\n'
                   f'\t\t\t#mediatek,larb-cells = <1>;\n'
                   f'\t\t\tstatus = "disabled";\n\t\t}};\n')
    for label, spi in (("disp_iommu", 672), ("mdp_iommu", 667),
                       ("apu_iommu0", 302), ("apu_iommu1", 307)):
        out.append(f'\t\t{label}: iommu@3000 {{\n'
                   f'\t\t\tinterrupts = <0 {spi} 4>;\n'
                   f'\t\t\t#iommu-cells = <1>;\n'
                   f'\t\t\tstatus = "disabled";\n\t\t}};\n')
    return "".join(out)


class F3(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="f3-iommu-"))
        self.dts = self.tmp / "arch/arm64/boot/dts/mediatek"
        self.dts.mkdir(parents=True)
        (self.dts / "mt6899-iommu-smi.dtsi").write_text(fragment())
        (self.dts / "mt6899-rodin.dts").write_text(
            '#include "mt6899.dtsi"\n')
        (self.dts / "mt6899.dtsi").write_text(
            '#include "mt6899-iommu-smi.dtsi"\n')
        # Shape staging file with a consumer: allowed while unincluded.
        (self.dts / "mt6899-x-shape.dts").write_text(
            "/dts-v1/; / { c { iommus = <&disp_iommu 1>; }; };\n")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_gate(self):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--root", str(self.tmp)],
            capture_output=True, text=True).returncode

    def mutate_frag(self, old, new):
        p = self.dts / "mt6899-iommu-smi.dtsi"
        text = p.read_text()
        assert old in text, old
        p.write_text(text.replace(old, new, 1))

    def test_base_passes(self):
        self.assertEqual(self.run_gate(), 0)

    def test_larb_cells_missing_fails(self):
        self.mutate_frag("#mediatek,larb-cells = <1>;", "")
        self.assertEqual(self.run_gate(), 1)

    def test_larb_id_swap_fails(self):
        self.mutate_frag("mediatek,larb-id = <0>;",
                         "mediatek,larb-id = <1>;")
        self.assertEqual(self.run_gate(), 1)

    def test_direct_larb_node_fails(self):
        p = self.dts / "mt6899-iommu-smi.dtsi"
        p.write_text(p.read_text() +
                     '\t\tsmi_larb6: smi-larb6@2000 {\n'
                     '\t\t\tmediatek,larb-id = <6>;\n'
                     '\t\t\tstatus = "disabled";\n\t\t};\n')
        self.assertEqual(self.run_gate(), 1)

    def test_common_id_dup_fails(self):
        self.mutate_frag("mediatek,common-id = <2>;",
                         "mediatek,common-id = <1>;")
        self.assertEqual(self.run_gate(), 1)

    def test_iommu_spi_and_cells_fail(self):
        self.mutate_frag("interrupts = <0 672 4>;",
                         "interrupts = <0 673 4>;")
        self.assertEqual(self.run_gate(), 1)
        self.setUp()
        self.mutate_frag("#iommu-cells = <1>;", "#iommu-cells = <2>;")
        self.assertEqual(self.run_gate(), 1)

    def test_consumer_in_other_fragment_fails(self):
        (self.dts / "mt6899-camera.dtsi").write_text(
            '\t\tcam: cam@0 { iommus = <&mdp_iommu 3>; };\n')
        self.assertEqual(self.run_gate(), 1)

    def test_shape_include_fails(self):
        (self.dts / "mt6899-rodin.dts").write_text(
            '#include "mt6899.dtsi"\n#include "mt6899-x-shape.dts"\n')
        self.assertEqual(self.run_gate(), 1)

    # G3 (noite-0942 caca7 lane04): arm/wire from another fragment
    # without an enumerated consumer property must fail closed.
    def test_path_redefine_okay_fails(self):
        (self.dts / "mt6899-camera.dtsi").write_text(
            '\tsoc { iommu@1e816000 { status = "okay"; }; };\n')
        self.assertEqual(self.run_gate(), 1)

    def test_generic_phandle_other_fragment_fails(self):
        (self.dts / "mt6899-camera.dtsi").write_text(
            '\tcam: cam@0 { foo = <&disp_iommu 0>; };\n')
        self.assertEqual(self.run_gate(), 1)

    def test_iommu_map_fails(self):
        (self.dts / "mt6899-pcie.dtsi").write_text(
            '\tpcie: pcie@0 { iommu-map = <0 &disp_iommu 0 0x100>; };\n')
        self.assertEqual(self.run_gate(), 1)

    def test_dtso_overlay_fails(self):
        (self.dts / "mt6899-iommu-arm.dtso").write_text(
            '/dts-v1/; /plugin/; / { fragment@0 { '
            'target = <&disp_iommu>; __overlay__ { '
            'status = "okay"; }; }; };\n')
        self.assertEqual(self.run_gate(), 1)

    # Lote 0453: path reference, duplicated non-literal property,
    # duplicated one-line node, string-masked consumer, transitive
    # shape include and consumer in an included header must fail.
    def test_path_reference_okay_fails(self):
        (self.dts / "mt6899-camera.dtsi").write_text(
            '&{/soc/iommu@1e816000} { status = "okay"; };\n')
        self.assertEqual(self.run_gate(), 1)

    def test_duplicate_expr_larb_id_fails(self):
        self.mutate_frag("mediatek,larb-id = <0>;",
                         "mediatek,larb-id = <0>;\n"
                         "\t\t\tmediatek,larb-id = <(99)>;")
        self.assertEqual(self.run_gate(), 1)

    def test_duplicate_oneline_node_fails(self):
        p = self.dts / "mt6899-iommu-smi.dtsi"
        p.write_text(p.read_text() +
                     '\t\tsmi_larb0: smi-larb0@1440c000 { '
                     'mediatek,larb-id = <99>; };\n')
        self.assertEqual(self.run_gate(), 1)

    def test_string_masked_consumer_fails(self):
        (self.dts / "mt6899-camera.dtsi").write_text(
            '\tcam: cam@0 { model = "/*"; '
            'iommus = <&disp_iommu 0>; nota = "*/"; };\n')
        self.assertEqual(self.run_gate(), 1)

    def test_shape_transitive_include_fails(self):
        (self.dts / "mt6899-camera.dtsi").write_text(
            '#include "mt6899-x-shape.dts"\n')
        self.assertEqual(self.run_gate(), 1)

    def test_consumer_in_header_fails(self):
        (self.dts / "rodin-consumer.h").write_text(
            '\tcam: cam@0 { iommus = <&disp_iommu 0>; };\n')
        (self.dts / "mt6899-camera.dtsi").write_text(
            '#include "rodin-consumer.h"\n')
        self.assertEqual(self.run_gate(), 1)

    def test_missing_fragment_fails(self):
        (self.dts / "mt6899-iommu-smi.dtsi").unlink()
        self.assertEqual(self.run_gate(), 1)


if __name__ == "__main__":
    unittest.main()
