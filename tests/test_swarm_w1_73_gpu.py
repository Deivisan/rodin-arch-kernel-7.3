"""Testes da lane w1-73-gpu: checker Mali/Panthor fail-closed (offline)."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w1-73-gpu"

spec = importlib.util.spec_from_file_location(
    "w1_73_gpu_check", LANE_DIR / "check_gpu.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

MANIFEST = json.loads((LANE_DIR / "manifest.json").read_text(encoding="utf-8"))


class FixturesTest(unittest.TestCase):
    def test_fixtures_minimo_12(self):
        fixtures = sorted((LANE_DIR / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)

    def test_pass_e_fail_por_prefixo(self):
        for path in sorted((LANE_DIR / "fixtures").glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            errs = check.validate(data)
            if path.name.startswith("pass-"):
                self.assertEqual(errs, [], f"{path.name}: {errs}")
            else:
                self.assertTrue(path.name.startswith("fail-"), path.name)
                self.assertNotEqual(errs, [], f"{path.name} devia reprovar")

    def test_manifesto_atual_passa_e_e_nao_flashable(self):
        self.assertEqual(check.validate(MANIFEST), [])
        self.assertEqual(MANIFEST["claimed_verdict"], "NAO-FLASHABLE")
        self.assertIs(MANIFEST["flashable"], False)
        self.assertEqual(MANIFEST["score"]["hw_percent"], 0)


class FailClosedTest(unittest.TestCase):
    def mutate(self, fn):
        data = copy.deepcopy(MANIFEST)
        fn(data)
        return check.validate(data)

    def test_vazio_e_tipos_errados(self):
        self.assertNotEqual(check.validate({}), [])
        self.assertNotEqual(check.validate([]), [])
        self.assertNotEqual(check.validate(None), [])
        self.assertNotEqual(self.mutate(lambda d: d.update(flashable="false")), [])
        self.assertNotEqual(self.mutate(lambda d: d.update(flashable=0)), [])
        self.assertNotEqual(
            self.mutate(lambda d: d["score"].update(offline_percent=True)), [])
        self.assertNotEqual(
            self.mutate(lambda d: d["score"].update(offline_percent="8")), [])
        self.assertNotEqual(
            self.mutate(lambda d: d["score"].update(offline_percent=-1)), [])

    def test_afirmacao_sem_fonte_reprova(self):
        # Compatible/core_count/suporte Panthor nao se inventam.
        self.assertNotEqual(self.mutate(
            lambda d: d["gpu"].update(compatible=["mediatek,mt6899-mali"])), [])
        self.assertNotEqual(
            self.mutate(lambda d: d["gpu"].update(core_count=7)), [])
        self.assertNotEqual(self.mutate(
            lambda d: d["gpu"].update(
                driver_support_status="verified-primary-source")), [])

    def test_evidencia_fraca_reprova(self):
        self.assertNotEqual(self.mutate(lambda d: d["gates"][0].update(
            evidence=[{"kind": "test", "ref": "tests/x.py",
                       "sha256": None, "rc": 2}])), [])
        self.assertNotEqual(self.mutate(lambda d: d["gates"][0].update(
            evidence=[{"kind": "dts", "ref": "lab/x.dts",
                       "sha256": "zz", "rc": 0}])), [])
        self.assertNotEqual(self.mutate(lambda d: d["gates"][0].update(
            evidence=[{"kind": "doc", "ref": "../fora.md",
                       "sha256": None, "rc": 0}])), [])

    def test_g5_nunca_passa_e_score_nao_infla(self):
        self.assertNotEqual(self.mutate(
            lambda d: d["gates"][5].update(status="pending")), [])
        self.assertNotEqual(
            self.mutate(lambda d: d["score"].update(offline_percent=100)), [])
        self.assertNotEqual(
            self.mutate(lambda d: d["score"].update(hw_percent=1)), [])


class CliTest(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(LANE_DIR / "check_gpu.py"), *args],
            capture_output=True, text=True, timeout=30)

    def test_cli_pass_fail_e_ilegivel(self):
        ok = self.run_cli(str(LANE_DIR / "manifest.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        bad = self.run_cli(
            str(LANE_DIR / "fixtures" / "fail-flashable-true.json"))
        self.assertNotEqual(bad.returncode, 0)
        missing = self.run_cli(str(LANE_DIR / "nao-existe.json"))
        self.assertNotEqual(missing.returncode, 0)
        self.assertNotEqual(self.run_cli().returncode, 0)


if __name__ == "__main__":
    unittest.main()
