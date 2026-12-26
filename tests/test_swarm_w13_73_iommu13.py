#!/usr/bin/env python3
"""Testes w13-73-iommu13 — desenho IOMMU, GIC sem ITS, MSI proibido."""
import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE_DIR = os.path.join(ROOT, "lab", "swarm", "w13-73-iommu13")
sys.path.insert(0, LANE_DIR)
import iommu13_checker as chk  # noqa: E402


def load(name):
    with open(os.path.join(LANE_DIR, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


class TestIommu13(unittest.TestCase):
    def base(self):
        return load("pass-01-base.json")

    def assertFails(self, doc):
        self.assertTrue(chk.validate(doc), "deveria reprovar (fail-closed)")

    # --- positivos ---
    def test_pass_fixtures(self):
        for path in sorted(glob.glob(os.path.join(LANE_DIR, "fixtures", "pass-*.json"))):
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(chk.validate(json.load(fh)), [], path)

    def test_fail_fixtures(self):
        paths = sorted(glob.glob(os.path.join(LANE_DIR, "fixtures", "fail-*.json")))
        self.assertGreaterEqual(len(paths), 12)
        for path in paths:
            with open(path, encoding="utf-8") as fh:
                self.assertTrue(chk.validate(json.load(fh)), path)

    # --- negativos: eixo GIC sem ITS / MSI via ITS proibido ---
    def test_neg_its_present(self):
        d = self.base(); d["gic"]["its_present"] = True; self.assertFails(d)

    def test_neg_msi_via_its(self):
        d = self.base(); d["gic"]["msi_via_its"] = True; self.assertFails(d)

    def test_neg_lpi_supported(self):
        d = self.base(); d["gic"]["lpi_supported"] = True; self.assertFails(d)

    def test_neg_fault_irq_msi(self):
        d = self.base(); d["iommu"]["fault_irq"]["type"] = "msi"; self.assertFails(d)

    def test_neg_consumer_lpi(self):
        d = self.base()
        d["consumers"][0]["interrupts"][0]["type"] = "lpi"; self.assertFails(d)

    def test_neg_msi_parent(self):
        d = self.base(); d["consumers"][0]["msi_parent"] = "its0"; self.assertFails(d)

    def test_neg_doorbell(self):
        d = self.base(); d["iommu"]["doorbell"] = 0x1000; self.assertFails(d)

    def test_neg_msi_vectors(self):
        d = self.base(); d["consumers"][0]["msi_vectors"] = 1; self.assertFails(d)

    def test_neg_uses_its(self):
        d = self.base(); d["consumers"][0]["uses_its"] = True; self.assertFails(d)

    def test_neg_translates_msi(self):
        d = self.base(); d["iommu"]["translates_msi"] = True; self.assertFails(d)

    def test_neg_design_policy(self):
        d = self.base(); d["design"]["msi_policy"] = "allowed_via_its"
        self.assertFails(d)

    def test_neg_spi_duplicado_com_fault(self):
        d = self.base()
        d["consumers"][0]["interrupts"][0]["spi"] = d["iommu"]["fault_irq"]["spi"]
        self.assertFails(d)

    def test_neg_spi_ppi_e_especial(self):
        for spi in (0, 27, 31, 1020, 1023, -1):
            d = self.base()
            d["consumers"][0]["interrupts"][0]["spi"] = spi
            self.assertFails(d)

    # --- negativos: envelope / tipos estritos ---
    def test_neg_envelope(self):
        for key, val in (("flashable", True), ("authorizes", True),
                         ("hw_evidence", 1), ("hw_evidence", False),
                         ("lane", "w13-73-outra"), ("kernel", "6.6")):
            d = self.base(); d[key] = val; self.assertFails(d)

    def test_neg_tipos_estritos(self):
        d = self.base(); d["authorizes"] = "false"; self.assertFails(d)
        d = self.base(); d["consumers"][0]["msi_vectors"] = False
        self.assertFails(d)
        d = self.base(); d["consumers"][0]["interrupts"][0]["spi"] = True
        self.assertFails(d)

    def test_neg_vazio_e_chaves(self):
        self.assertFails({})
        self.assertFails([])
        self.assertFails(None)
        d = self.base(); del d["gic"]; self.assertFails(d)
        d = self.base(); d["its"] = {}; self.assertFails(d)
        d = self.base(); d["consumers"] = []; self.assertFails(d)

    def test_neg_trigger_e_range(self):
        d = self.base(); d["iommu"]["fault_irq"]["trigger"] = "both"
        self.assertFails(d)
        d = self.base(); d["gic"]["spi_range"] = [511, 32]; self.assertFails(d)

    # --- CLI rc ---
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, os.path.join(LANE_DIR, "iommu13_checker.py"), *args],
            capture_output=True, text=True)

    def test_cli_rc(self):
        ok = self.run_cli(os.path.join(LANE_DIR, "fixtures", "pass-01-base.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = self.run_cli(os.path.join(LANE_DIR, "fixtures", "fail-01-its-present.json"))
        self.assertEqual(bad.returncode, 1)
        self.assertNotEqual(self.run_cli("/nao/existe.json").returncode, 0)
        self.assertNotEqual(self.run_cli().returncode, 0)


if __name__ == "__main__":
    unittest.main()
