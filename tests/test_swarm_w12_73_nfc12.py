import copy, glob, json, os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = os.path.join(ROOT, "lab", "swarm", "w12-73-nfc12")
sys.path.insert(0, LANE)
from nfc12_checker import validate          # noqa: E402
from nfc12_model import baseline            # noqa: E402

def mut(fn):
    d = baseline(); fn(d); return d

class TestNfc12(unittest.TestCase):
    def assertBad(self, doc): self.assertTrue(validate(doc), doc)
    def assertOk(self, doc): self.assertEqual(validate(doc), [])

    def test_01_baseline_pass(self): self.assertOk(baseline())
    def test_02_fixtures(self):
        files = sorted(glob.glob(os.path.join(LANE, "fixtures", "*.json")))
        self.assertGreaterEqual(len(files), 30)
        for path in files:
            with open(path, encoding="utf-8") as fh: doc = json.load(fh)
            name = os.path.basename(path)
            if name.startswith("pass-"): self.assertOk(doc)
            else: self.assertBad(doc)
    def test_03_vazio_e_tipos(self):
        for bad in ({}, [], None, "x", 0, True): self.assertBad(bad)
    def test_04_envelope(self):
        self.assertBad(mut(lambda d: d.update(flashable=True)))
        self.assertBad(mut(lambda d: d.update(authorizes="false")))
        self.assertBad(mut(lambda d: d.update(hw_evidence=False)))
        self.assertBad(mut(lambda d: d.pop("registry")))
    def test_05_ese_fora(self):
        self.assertBad(mut(lambda d: d.update(ese_present="false")))
        self.assertBad(mut(lambda d: d.update(nfcee=["host", "ese"])))
        self.assertBad(mut(lambda d: d["registry"][2].update(name="nfc12_ese_x")))
    def test_06_referencia_so_66(self):
        self.assertBad(mut(lambda d: d["reference"].update(reference_only=False)))
        self.assertBad(mut(lambda d: d["reference"].update(kernel_ref="7.3")))
        self.assertBad(mut(lambda d: d["reference"].update(node_ref="/dev/nfc0")))
    def test_07_header_bits(self):
        self.assertBad(mut(lambda d: d["header"]["fields"][0].update(width=2)))
        self.assertBad(mut(lambda d: d["header"]["fields"][2].update(shift=1)))
        self.assertBad(mut(lambda d: d["header"]["fields"].append(
            {"name": "mt", "byte": 1, "shift": 6, "width": 2})))
    def test_08_segmentacao(self):
        self.assertBad(mut(lambda d: d["segmentation"].update(max_segments=1)))
        self.assertBad(mut(lambda d: d["segmentation"].update(
            reassembly_timeout_ms=-1)))
        self.assertBad(mut(lambda d: d["segmentation"].update(
            discard_partial_on_timeout=False)))
        self.assertBad(mut(lambda d: d["segmentation"].update(
            intermediate_must_be_full=False)))
    def test_09_pareamento(self):
        self.assertBad(mut(lambda d: d["pairing"].update(cmd_requires_rsp=False)))
        self.assertBad(mut(lambda d: d["pairing"].update(
            rsp_must_match_gid_oid=False)))
        self.assertBad(mut(lambda d: d["pairing"].update(max_retries=4)))
        self.assertBad(mut(lambda d: d["pairing"]["mt"].update(ntf=3.0)))
    def test_10_creditos(self):
        self.assertBad(mut(lambda d: d["credits"].update(send_without_credit=True)))
        self.assertBad(mut(lambda d: d["credits"].update(max_credits=0)))
        self.assertBad(mut(lambda d: d["credits"].update(initial_credits=True)))
    def test_11_registry(self):
        self.assertBad(mut(lambda d: d.update(registry=[])))
        self.assertBad(mut(lambda d: d["registry"][0].update(timeout_ms=0)))
        self.assertBad(mut(lambda d: d["registry"][3].update(retryable=True)))
        self.assertBad(mut(lambda d: d["registry"][2].update(kind="rsp")))
    def test_12_retry_sem_retryable(self):
        def f(d):
            for e in d["registry"]: e["retryable"] = False
        self.assertBad(mut(f))  # max_retries=1 sem cmd retryable
    def test_13_cli_rc(self):
        cli = os.path.join(LANE, "nfc12_cli.py")
        ok = os.path.join(LANE, "fixtures", "pass-baseline.json")
        bad = os.path.join(LANE, "fixtures", "fail-ese-presente.json")
        run = lambda *a: subprocess.run([sys.executable, cli, *a],
                                        capture_output=True, text=True)
        self.assertEqual(run(ok).returncode, 0)
        self.assertEqual(run(bad).returncode, 1)
        self.assertEqual(run().returncode, 2)
        self.assertNotEqual(run(ok + ".ausente").returncode, 0)
    def test_14_copia_profunda_nao_vaza(self):
        d = baseline(); d["registry"][0]["gid"] = 9
        self.assertOk(baseline()); self.assertBad(d)

if __name__ == "__main__":
    unittest.main()
