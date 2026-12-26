"""Testes da lane w1-73-vpu: checker VPU fail-closed (offline)."""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w1-73-vpu"
spec = importlib.util.spec_from_file_location("w1_73_vpu_check", LANE_DIR / "check_vpu.py")
check = importlib.util.module_from_spec(spec); spec.loader.exec_module(check)
MANIFEST = json.loads((LANE_DIR / "manifest.json").read_text(encoding="utf-8"))

class FixturesTest(unittest.TestCase):
    def test_fixtures_minimo_12(self):
        self.assertGreaterEqual(len(list((LANE_DIR/"fixtures").glob("*.json"))), 12)
    def test_pass_e_fail_por_prefixo(self):
        for p in sorted((LANE_DIR/"fixtures").glob("*.json")):
            errs = check.validate(json.loads(p.read_text(encoding="utf-8")))
            if p.name.startswith("pass-"): self.assertEqual(errs, [], f"{p.name}: {errs}")
            else:
                self.assertTrue(p.name.startswith("fail-"), p.name)
                self.assertNotEqual(errs, [], f"{p.name} devia reprovar")
    def test_manifesto_nao_flashable(self):
        self.assertEqual(check.validate(MANIFEST), [])
        self.assertEqual(MANIFEST["claimed_verdict"], "NAO-FLASHABLE")
        self.assertIs(MANIFEST["flashable"], False)
        self.assertIs(MANIFEST["authorizes_flash"], False)
        self.assertIs(MANIFEST["executes_hardware"], False)
        self.assertEqual(MANIFEST["score"], {"offline_percent": 8, "hw_percent": 0})
        self.assertEqual(MANIFEST["gates"][5]["status"], "blocked")
    def test_nada_inventado_no_manifesto(self):
        v = MANIFEST["vpu"]
        self.assertEqual((v["block_model"], v["encoder_status"], v["decoder_status"]),
                         ("unknown", "unknown", "unknown"))
        self.assertEqual((v["compatible"], v["codec_profiles"]), ([], []))
        self.assertEqual((v["max_width"], v["max_height"], v["instance_count"]),
                         (None, None, None))

class FailClosedTest(unittest.TestCase):
    def mutate(self, fn):
        d = copy.deepcopy(MANIFEST); fn(d); return check.validate(d)
    def test_vazio_e_tipos(self):
        for bad in ({}, [], None, "x", 1): self.assertNotEqual(check.validate(bad), [])
        self.assertNotEqual(self.mutate(lambda d: d.update(flashable="false")), [])
        self.assertNotEqual(self.mutate(lambda d: d.update(flashable=0)), [])
        self.assertNotEqual(self.mutate(lambda d: d["score"].update(offline_percent=True)), [])
        self.assertNotEqual(self.mutate(lambda d: d["score"].update(offline_percent="8")), [])
    def test_afirmacao_sem_fonte(self):
        self.assertNotEqual(self.mutate(lambda d: d["vpu"].update(compatible=["mediatek,mt6899-vpu"])), [])
        self.assertNotEqual(self.mutate(lambda d: d["vpu"].update(codec_profiles=["av1:decode"])), [])
        self.assertNotEqual(self.mutate(lambda d: d["vpu"].update(max_width=3840)), [])
        self.assertNotEqual(self.mutate(lambda d: d["vpu"].update(
            driver_candidate="v4l2-m2m", driver_support_status="verified-primary-source")), [])
    def test_decode_nao_prova_encode(self):
        def enc(d):
            d["vpu"].update(codec_profiles=["h264:encode"],
                            codec_status="verified-primary-source",
                            decoder_status="present-verified",
                            driver_candidate="v4l2-m2m",
                            driver_support_status="verified-primary-source")
        self.assertNotEqual(self.mutate(enc), [])
    def test_evidencia_fraca(self):
        self.assertNotEqual(self.mutate(lambda d: d["gates"][0].update(evidence=[
            {"kind":"test","ref":"tests/x.py","sha256":None,"rc":2}])), [])
        self.assertNotEqual(self.mutate(lambda d: d["gates"][0].update(evidence=[
            {"kind":"dts","ref":"lab/x.dts","sha256":"zz","rc":0}])), [])
        self.assertNotEqual(self.mutate(lambda d: d["gates"][0].update(evidence=[
            {"kind":"doc","ref":"../fora.md","sha256":None,"rc":0}])), [])
        self.assertNotEqual(self.mutate(lambda d: d["gates"][0].update(evidence=[
            {"kind":"doc","ref":"docs/192.168.0.1.md","sha256":None,"rc":0}])), [])
    def test_g5_e_score(self):
        self.assertNotEqual(self.mutate(lambda d: d["gates"][5].update(status="pending")), [])
        self.assertNotEqual(self.mutate(lambda d: d["score"].update(offline_percent=100)), [])
        self.assertNotEqual(self.mutate(lambda d: d["score"].update(hw_percent=1)), [])
        self.assertNotEqual(self.mutate(lambda d: d.update(forbidden_actions=["flash"])), [])

class CliTest(unittest.TestCase):
    def run_cli(self, *a):
        return subprocess.run([sys.executable, str(LANE_DIR/"check_vpu.py"), *a],
                              capture_output=True, text=True, timeout=30)
    def test_cli(self):
        ok = self.run_cli(str(LANE_DIR/"manifest.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout+ok.stderr)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        self.assertNotEqual(self.run_cli(str(LANE_DIR/"fixtures"/"fail-flashable-true.json")).returncode, 0)
        self.assertNotEqual(self.run_cli(str(LANE_DIR/"nao-existe.json")).returncode, 0)
        self.assertNotEqual(self.run_cli().returncode, 0)

if __name__ == "__main__":
    unittest.main()
