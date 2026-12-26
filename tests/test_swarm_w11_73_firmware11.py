import json, pathlib, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "lab/swarm/w11-73-firmware11"))
from firmware11_validate import validate, FLASHABLE, HW, AUTHORIZES
FIX = ROOT / "lab/swarm/w11-73-firmware11/fixtures"
def load(n): return json.loads((FIX / n).read_text())
class TestFirmware11(unittest.TestCase):
    def test_flags(self):
        self.assertFalse(FLASHABLE); self.assertEqual(HW, 0); self.assertFalse(AUTHORIZES)
    def test_pass_gpu_async(self): self.assertEqual(validate(load("pass-gpu-async.json")), [])
    def test_pass_multi(self): self.assertEqual(validate(load("pass-multi-subsistemas.json")), [])
    def test_pass_defer(self): self.assertEqual(validate(load("pass-fallback-defer.json")), [])
    def test_neg_flashable(self): self.assertTrue(validate(load("fail-flashable-true.json")))
    def test_neg_hw(self): self.assertTrue(validate(load("fail-hw-um.json")))
    def test_neg_authorizes(self): self.assertTrue(validate(load("fail-authorizes-true.json")))
    def test_neg_blobs(self): self.assertTrue(validate(load("fail-blobs-presente.json")))
    def test_neg_license_claim(self): self.assertTrue(validate(load("fail-license-claim.json")))
    def test_neg_blob_request(self): self.assertTrue(validate(load("fail-blob-no-request.json")))
    def test_neg_url(self): self.assertTrue(validate(load("fail-url-download.json")))
    def test_neg_license_request(self): self.assertTrue(validate(load("fail-license-no-request.json")))
    def test_neg_traversal(self): self.assertTrue(validate(load("fail-traversal.json")))
    def test_neg_absoluto(self): self.assertTrue(validate(load("fail-nome-absoluto.json")))
    def test_neg_subsystem(self): self.assertTrue(validate(load("fail-subsystem-invalido.json")))
    def test_neg_present(self): self.assertTrue(validate(load("fail-present-alegado.json")))
    def test_neg_fallback(self): self.assertTrue(validate(load("fail-fallback-aberto.json")))
    def test_neg_duplicado(self): self.assertTrue(validate(load("fail-duplicado.json")))
    def test_neg_vazio(self): self.assertTrue(validate(load("fail-requests-vazio.json")))
    def test_neg_async(self): self.assertTrue(validate(load("fail-async-string.json")))
    def test_neg_nao_objeto(self): self.assertTrue(validate("x"))
if __name__ == "__main__":
    unittest.main()
