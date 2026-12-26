import copy
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w8-73-ci8"
spec = importlib.util.spec_from_file_location("ci8_check", LANE / "ci8_check.py")
ci8 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci8)
MANIFEST = json.loads((LANE / "ci8_manifest.json").read_text())


class TestCi8(unittest.TestCase):
    def test_manifest_canonico_passa(self):
        self.assertEqual(ci8.check_manifest(copy.deepcopy(MANIFEST)), [])

    def test_fixtures_negativas_reprovam(self):
        fails = sorted((LANE / "fixtures").glob("fail_*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(f=f.name):
                self.assertNotEqual(
                    ci8.check_manifest(json.loads(f.read_text())), [])

    def test_fixture_pass_passa(self):
        m = json.loads((LANE / "fixtures/pass_canonico.json").read_text())
        self.assertEqual(ci8.check_manifest(m), [])

    def test_bool_nao_e_int(self):
        m = copy.deepcopy(MANIFEST)
        m["measured"]["test_files_current"] = True
        self.assertNotEqual(ci8.check_manifest(m), [])

    def test_json_estrito_dup_nan_float(self):
        for raw in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":1.5}'):
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "m.json"
                p.write_text(raw)
                with self.assertRaises(ValueError):
                    ci8.load_strict(p)

    def test_budget_pior_caso_ci5_estoura(self):
        b = ci8.budget(MANIFEST["measured"], MANIFEST["correction"])
        self.assertEqual(b["files_per_shard_max"], 36)
        self.assertEqual(b["worst_case_seconds"], 2160)
        self.assertEqual(b["job_budget_seconds"], 300)
        self.assertTrue(b["worst_over_budget"])
        self.assertTrue(b["global_deadline_fits"])
        self.assertEqual(b["jobs_per_commit_double_trigger"], 14)
        self.assertEqual(b["jobs_per_commit_after"], 7)

    def test_workflow_atual_mini_fail_open(self):
        text = (LANE / "fixtures/current_mini_build.yml").read_text()
        errs = ci8.audit_workflow_text("mini-build.yml", text)
        self.assertTrue(any("|| true" in e for e in errs))
        self.assertTrue(any("permissions" in e for e in errs))

    def test_workflow_atual_qemu_fake_ok(self):
        text = (LANE / "fixtures/current_qemu_smoke.yml").read_text()
        errs = ci8.audit_workflow_text("qemu-smoke.yml", text)
        self.assertTrue(any("fake OK" in e for e in errs))
        self.assertTrue(any("/dev/null" in e for e in errs))

    def test_proposta_ci5_self_audit_um_arquivo(self):
        text = (LANE / "fixtures/ci5_proposed_mini_build.yml").read_text()
        errs = ci8.audit_self_audit_scope(text)
        self.assertEqual(len(errs), 2)
        # proposta ci5 em si nao tem fail-open de rc
        self.assertFalse(any("|| true" in e for e in
                             ci8.audit_workflow_text("ci5", text)))

    def test_workflow_vazio_reprova(self):
        self.assertNotEqual(ci8.audit_workflow_text("x", ""), [])
        self.assertNotEqual(ci8.audit_workflow_text("x", None), [])
        self.assertNotEqual(ci8.audit_self_audit_scope(""), [])

    def test_residuos_nao_fecham_no_papel(self):
        for vid in ci8.RESIDUAL_OPEN:
            m = copy.deepcopy(MANIFEST)
            for v in m["vectors"]:
                if v["id"] == vid:
                    v["proposed"] = "closed"
            self.assertNotEqual(ci8.check_manifest(m), [], vid)

    def test_gates_e_score(self):
        self.assertEqual(MANIFEST["score"],
                         {"hw_percent": 0, "offline_percent": 59})
        gates = {g["id"]: g["status"] for g in MANIFEST["gates"]}
        self.assertEqual(gates["G4"], "blocked")
        self.assertEqual(gates["G5"], "blocked")
        self.assertFalse(MANIFEST["flashable"])
        self.assertFalse(MANIFEST["authorizes_flash"])

    def test_main_rc(self):
        self.assertEqual(ci8.main(["x", str(LANE / "ci8_manifest.json")]), 0)
        self.assertEqual(ci8.main(["x"]), 2)
        self.assertEqual(ci8.main(["x", "/nonexistent.json"]), 1)


if __name__ == "__main__":
    unittest.main()
