#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for check-rodin-mt6368-rail-consumers.py (fail-closed).

Positive: real tree + staged map doc passes; proven always-on with
an enabled consumer passes.  Negatives mutate a throwaway copy:
unproven always-on/boot-on, stray always-on masked by an attributed
one, disabled-node consumer, trivial proof, rail without decision,
duplicate/unknown/empty-future decision, dangling label, extra or
duplicate rail, later spmi/mt6368 okay override (DTS last-wins),
/delete-property/ status, always-on in a non-mt6899 file.
Run: python3 -m unittest -v test_check_rodin_mt6368_rail_consumers
Env RODIN_TREE overrides the source tree (staging runs).
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = Path(os.environ.get("RODIN_TREE", HERE.parent))
CHECKER = HERE.parent / "scripts" / "check-rodin-mt6368-rail-consumers.py"
DOC = HERE.parent / "docs" / "power" / "mt6368-rail-consumers.md"
MEDIATEK = SRC / "arch/arm64/boot/dts/mediatek"


class CheckerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="orch4b-05-rails-"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        dst = self.tmp / "arch/arm64/boot/dts/mediatek"
        dst.mkdir(parents=True)
        for pat in ("*.dts", "*.dtsi", "*.dtso"):
            for f in MEDIATEK.glob(pat):
                shutil.copy2(f, dst / f.name)
        for name in ("Makefile", "Makefile.rodin"):
            if (MEDIATEK / name).is_file():
                shutil.copy2(MEDIATEK / name, dst / name)
        doc = self.tmp / "docs/power"
        doc.mkdir(parents=True)
        shutil.copy2(DOC, doc / DOC.name)
        self.rodin = dst / "mt6899-rodin.dts"
        self.doc = doc / DOC.name

    def run_checker(self):
        return subprocess.run([sys.executable, str(CHECKER), str(self.tmp)],
                              capture_output=True, text=True, timeout=60)

    def assert_rejected(self, why):
        r = self.run_checker()
        self.assertNotEqual(r.returncode, 0, f"{why}: passed\n{r.stdout}")
        self.assertIn("FAIL", r.stdout, f"{why}: no FAIL\n{r.stdout}")

    def mutate(self, path, old, new):
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new, 1))

    def test_real_tree_passes(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("rails=23 consumers=0", r.stdout)
        self.assertIn("PASS", r.stdout)

    def test_unproven_always_on_rejected(self):
        self.mutate(self.rodin, "&mt6368_vio28 {\n",
                    "&mt6368_vio28 {\n\tregulator-always-on;\n")
        self.assert_rejected("always-on sem prova")

    def test_unproven_boot_on_rejected(self):
        self.mutate(self.rodin, "&mt6368_vibr {\n",
                    "&mt6368_vibr {\n\tregulator-boot-on;\n")
        self.assert_rejected("boot-on sem prova")

    def test_rail_without_decision_rejected(self):
        lines = [l for l in self.doc.read_text().splitlines()
                 if not l.startswith("| mt6368_vefuse |")]
        self.doc.write_text("\n".join(lines) + "\n")
        self.assert_rejected("vefuse sem decisão registrada")

    def test_dangling_label_rejected(self):
        self.rodin.write_text(self.rodin.read_text() +
                              "\n&mt6368_vnonexistent { status = \"disabled\"; };\n")
        self.assert_rejected("label inexistente")

    def test_extra_rail_rejected(self):
        soc = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
        self.mutate(soc, "mt6368_vbuck1: vbuck1 {",
                    "mt6368_vbuck9: vbuck9 {\n\t\t\t\t\tregulator-name = \"x\";\n"
                    "\t\t\t\t};\n\t\t\t\tmt6368_vbuck1: vbuck1 {")
        self.assert_rejected("24o rail não mapeado")

    def test_mt6368_okay_rejected(self):
        self.mutate(self.rodin, "&mt6368 {\n\tstatus = \"disabled\";",
                    "&mt6368 {\n\tstatus = \"okay\";")
        self.assert_rejected("mt6368 okay sem driver/consumidores")

    def append_rodin(self, text):
        self.rodin.write_text(self.rodin.read_text() + text)

    def append_doc(self, text):
        self.doc.write_text(self.doc.read_text() + text)

    def test_later_mt6368_okay_override_rejected(self):
        # DTS: a later override wins over the disabled block above.
        self.append_rodin('\n&mt6368 { status = "okay"; };\n')
        self.assert_rejected("override okay tardio do mt6368")

    def test_later_spmi_okay_in_other_file_rejected(self):
        other = self.rodin.parent / "mt6899-usb.dtsi"
        other.write_text(other.read_text() +
                         '\n&spmi { status = "okay"; };\n')
        self.assert_rejected("spmi okay em outro arquivo")

    def test_delete_property_status_rejected(self):
        self.append_rodin("\n&mt6368 { /delete-property/ status; };\n")
        self.assert_rejected("delete-property status")

    def test_stray_always_on_masked_rejected(self):
        self.append_rodin(
            "\n&mt6368_vio28 { regulator-always-on; };\n"
            "foo { regulator-always-on; };\n"
            "bar { x-supply = <&mt6368_vio28>; };\n")
        self.append_doc("\nalways-on-proof: mt6368_vio28 medido no "
                        "vendor com osciloscopio\n")
        self.assert_rejected("stray always-on mascarado")

    def test_disabled_consumer_does_not_satisfy_always_on(self):
        self.append_rodin(
            "\n&mt6368_vio28 { regulator-always-on; };\n"
            'bar { status = "disabled";'
            " x-supply = <&mt6368_vio28>; };\n")
        self.append_doc("\nalways-on-proof: mt6368_vio28 medido no "
                        "vendor com osciloscopio\n")
        self.assert_rejected("consumidor disabled nao probe")

    def test_trivial_proof_rejected(self):
        self.append_rodin(
            "\n&mt6368_vio28 { regulator-always-on; };\n"
            "bar { x-supply = <&mt6368_vio28>; };\n")
        self.append_doc("\nalways-on-proof: mt6368_vio28 x\n")
        self.assert_rejected("prova trivial")

    def test_proven_always_on_enabled_consumer_passes(self):
        self.append_rodin(
            "\n&mt6368_vio28 { regulator-always-on; };\n"
            "bar { x-supply = <&mt6368_vio28>; };\n")
        self.append_doc("\nalways-on-proof: mt6368_vio28 medido no "
                        "vendor com osciloscopio\n")
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("consumers=1", r.stdout)

    def test_duplicate_decision_rejected(self):
        self.append_doc("\n| mt6368_vefuse | dup | decision: "
                        "keep-disabled-no-consumer | x |\n")
        self.assert_rejected("decisao duplicada")

    def test_unknown_rail_decision_rejected(self):
        self.append_doc("\n| mt6368_vnope | x | decision: "
                        "keep-disabled-no-consumer | x |\n")
        self.assert_rejected("decisao de rail desconhecido")

    def test_empty_future_consumer_rejected(self):
        self.mutate(self.doc, "decision: future-consumer:fingerprint",
                    "decision: future-consumer:")
        self.assert_rejected("future-consumer vazio")

    def test_duplicate_rail_definition_rejected(self):
        self.append_rodin(
            "\n/ { mt6368_vefuse: vefuse2 {"
            ' regulator-name = "mt6368_vefuse"; }; };\n')
        self.assert_rejected("rail definido 2x")

    def test_always_on_in_non_mt6899_file_rejected(self):
        extra = self.rodin.parent / "rodin-extra.dtsi"
        extra.write_text("&mt6368_vefuse { regulator-always-on; };\n")
        self.assert_rejected("always-on fora do glob mt6899*")

    def test_min_above_max_rejected(self):
        # board override block: min>max must fail even w/o consumer
        self.mutate(self.rodin, "regulator-min-microvolt = <1800000>;",
                    "regulator-min-microvolt = <3300000>;")
        self.assert_rejected("min > max")

    # *-shape.dts: standalone dtc staging (stub labels, disabled panel
    # consumers) is a separate translation unit, not a duplicate rail
    # definition -- but it must never mask a real always-on/consumer.
    SHAPE = "mt6899-rodin-panel-o10-shape.dts"

    def shape_path(self):
        return self.rodin.parent / self.SHAPE

    def test_always_on_in_shape_stub_rejected(self):
        # Even with proof + enabled series consumer: shape never rides in.
        self.mutate(self.shape_path(),
                    'mt6368_vio28: regulator-vio28'
                    ' { regulator-name = "mt6368_vio28"; };',
                    "mt6368_vio28: regulator-vio28"
                    ' { regulator-name = "mt6368_vio28";'
                    " regulator-always-on; };")
        self.append_rodin("\nbar { x-supply = <&mt6368_vio28>; };\n")
        self.append_doc("\nalways-on-proof: mt6368_vio28 medido no "
                        "vendor com osciloscopio\n")
        self.assert_rejected("always-on em stub de shape")

    def test_shape_enabled_consumer_does_not_satisfy_always_on(self):
        self.mutate(self.shape_path(),
                    '\t\tstatus = "disabled";\n\n\t\tports {',
                    '\t\tstatus = "okay";\n\n\t\tports {')
        self.mutate(self.shape_path(),
                    'vibr30-supply = <&mt6368_vibr>;\n\t\t\tstatus = "disabled";',
                    'vibr30-supply = <&mt6368_vibr>;\n\t\t\tstatus = "okay";')
        self.append_rodin("\n&mt6368_vibr { regulator-always-on; };\n")
        self.append_doc("\nalways-on-proof: mt6368_vibr medido no "
                        "vendor com osciloscopio\n")
        self.assert_rejected("consumidor enabled so no shape nao conta")

    def test_duplicate_stub_in_same_shape_rejected(self):
        p = self.shape_path()
        p.write_text(p.read_text() +
                     "\n/ { mt6368_vibr: regulator-vibr2 { }; };\n")
        self.assert_rejected("stub duplicado no mesmo shape")

    def test_unknown_rail_stub_in_shape_rejected(self):
        p = self.shape_path()
        p.write_text(p.read_text() +
                     "\n/ { mt6368_vbuck9: regulator-vbuck9 { }; };\n")
        self.assert_rejected("stub de rail desconhecido no shape")

    def test_dangling_ref_in_shape_rejected(self):
        p = self.shape_path()
        p.write_text(p.read_text() +
                     "\n/ { foo { x-supply = <&mt6368_vefuse>; }; };\n")
        self.assert_rejected("ref sem stub no proprio shape")

    def test_included_shape_is_series_again(self):
        # Including a shape makes its stubs duplicate series rails.
        self.append_rodin(f'\n#include "{self.SHAPE}"\n')
        self.assert_rejected("shape incluido volta a ser serie")

    def test_split_override_max_below_min_rejected(self):
        # vio28 def is 1200000..3500000; a lone override max below
        # the definition min inverted the merged range and passed
        # the old per-block check.
        self.append_rodin(
            "\n&mt6368_vio28 { regulator-max-microvolt = <1000000>; };\n")
        self.assert_rejected("override max abaixo do min da definicao")

    def test_hex_min_above_max_rejected(self):
        # 0x4C4B40 = 5000000 > vio28 max 3500000; the old
        # decimal-only regex skipped hex values entirely.
        self.append_rodin(
            "\n&mt6368_vio28 { regulator-min-microvolt = <0x4C4B40>; };\n")
        self.assert_rejected("min hex acima do max")

    def test_expression_min_rejected(self):
        self.append_rodin(
            "\n&mt6368_vio28 { regulator-min-microvolt = <(5000000)>; };\n")
        self.assert_rejected("min em expressao nao parseavel")

    def test_delete_property_max_rejected(self):
        self.append_rodin(
            "\n&mt6368_vio28 { /delete-property/ "
            "regulator-max-microvolt; };\n")
        self.assert_rejected("delete-property max")

    def test_comment_always_on_ignored(self):
        self.rodin.write_text(self.rodin.read_text() +
                              "\n/* regulator-always-on proibido sem prova */\n")
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
