#!/usr/bin/env python3
import copy, importlib.util, json, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w12-73-gpu12"
spec = importlib.util.spec_from_file_location("gpu12_check", LANE / "gpu12_check.py")
gpu12 = importlib.util.module_from_spec(spec); spec.loader.exec_module(gpu12)
BASE = json.loads((LANE / "manifest.json").read_text())

class Gpu12(unittest.TestCase):
    def mut(self, fn):
        m = copy.deepcopy(BASE); fn(m); return gpu12.validate(m)
    def test_01_base_passes(self): self.assertEqual(gpu12.validate(BASE), [])
    def test_02_nao_flashable(self):
        self.assertEqual(BASE["verdict"], "NAO-FLASHABLE")
        self.assertIs(BASE["flashable"], False)
        self.assertIs(BASE["authorizes_flash"], False)
    def test_03_hw_zero(self): self.assertEqual(BASE["hw_percent"], 0)
    def test_04_firmware_null(self): self.assertIsNone(BASE["firmware"])
    def test_05_firmware_string_fails(self):
        self.assertTrue(self.mut(lambda m: m.update(firmware="fw.bin")))
    def test_06_g720_reference_6_6_only(self):
        self.assertEqual(BASE["target"]["gpu_reference"], "Mali-G720")
        self.assertEqual(BASE["target"]["reference_kernel"], "6.6")
        self.assertTrue(self.mut(
            lambda m: m["target"].update(reference_kernel="7.3")))
    def test_07_panfrost_not_supported_claim(self):
        self.assertTrue(self.mut(lambda m: m["driver_design"].update(
            panfrost_status="verified-supported")))
    def test_08_panvk_not_supported_claim(self):
        self.assertTrue(self.mut(lambda m: m["driver_design"].update(
            panvk_status="verified-supported")))
    def test_09_applicability_undecided(self):
        self.assertEqual(BASE["driver_design"]["applicability"], "undecided")
        self.assertTrue(self.mut(lambda m: m["driver_design"].update(
            applicability="applicable-verified")))
    def test_10_g5_blocked(self):
        self.assertTrue(self.mut(
            lambda m: m["gates"][5].update(status="pass-offline")))
    def test_11_gate_skip_fails(self):
        self.assertTrue(self.mut(
            lambda m: m["gates"][2].update(status="pass-offline")))
    def test_12_score_recomputed(self):
        self.assertEqual(BASE["offline_percent"], 8)
        self.assertTrue(self.mut(lambda m: m.update(offline_percent=99)))
    def test_13_numeric_unverified_fails(self):
        self.assertTrue(self.mut(lambda m: m["subsystems"][2].update(
            numeric_claims=[{"kind": "gpu-generation", "value": 10,
                             "unit": "gen"}])))
    def test_14_lock_removed_fails(self):
        self.assertTrue(self.mut(
            lambda m: m["locks"].update(firmware_null=False)))
    def test_15_unknown_field_fails(self):
        self.assertTrue(self.mut(lambda m: m.update(extra=1)))
    def test_16_all_fixtures(self):
        files = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(files), 13)
        for f in files:
            errs = gpu12.validate(json.loads(f.read_text()))
            if f.name.startswith("pass-"): self.assertEqual(errs, [], f.name)
            else: self.assertTrue(errs, f.name)
    def test_17_negative_fixture_count(self):
        neg = [f for f in (LANE / "fixtures").glob("fail-*.json")]
        self.assertGreaterEqual(len(neg), 12)

if __name__ == "__main__":
    unittest.main(verbosity=2)
