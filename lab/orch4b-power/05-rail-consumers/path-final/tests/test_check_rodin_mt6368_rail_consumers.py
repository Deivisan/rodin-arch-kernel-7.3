#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Tests for check-rodin-mt6368-rail-consumers.py (fail-closed).

Positive: real tree + staged map doc passes.  Negatives mutate a
throwaway copy: unproven always-on/boot-on, rail without decision,
dangling label, extra rail, spmi/mt6368 flipped okay.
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
        for f in MEDIATEK.glob("mt6899*.dts*"):
            shutil.copy2(f, dst / f.name)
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

    def test_comment_always_on_ignored(self):
        self.rodin.write_text(self.rodin.read_text() +
                              "\n/* regulator-always-on proibido sem prova */\n")
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


    # --- mutantes orch4b-checkers (fail-open cacados) ---

    def test_override_okay_depois_rejected(self):
        self.rodin.write_text(self.rodin.read_text() +
                              '\n&mt6368 { status = "okay"; };\n')
        self.assert_rejected("override okay depois do disabled")

    def test_always_on_com_valor_rejected(self):
        self.rodin.write_text(
            self.rodin.read_text() +
            "\n&mt6368_vio28 { regulator-always-on = <1>; };\n")
        self.assert_rejected("always-on com valor")

    def test_self_supply_nao_e_consumidor(self):
        lines = [l for l in self.doc.read_text().splitlines()
                 if not l.startswith("| mt6368_vefuse |")]
        self.doc.write_text("\n".join(lines) + "\n")
        self.rodin.write_text(
            self.rodin.read_text() +
            "\n&mt6368_vefuse { x-supply = <&mt6368_vefuse>; };\n")
        self.assert_rejected("self-supply sem decisao")

    def test_future_consumer_vazio_rejected(self):
        import re
        t = re.sub(r"(\| mt6368_vefuse \|[^|]*\| decision: )"
                   r"[a-z0-9_:-]+", r"\1future-consumer:",
                   self.doc.read_text())
        self.doc.write_text(t)
        self.assert_rejected("future-consumer sem nome")

if __name__ == "__main__":
    unittest.main()
