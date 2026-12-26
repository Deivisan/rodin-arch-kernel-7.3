#!/usr/bin/env python3
"""Testes da lane w4-73-gpu4 (NAO-FLASHABLE, offline). Stdlib apenas."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w4-73-gpu4"
CHECKER = LANE / "check_gpu4.py"
MANIFEST = LANE / "manifest.json"
DOC = ROOT / "docs" / "swarm" / "w4-73-gpu4.md"
EV = {"kind": "source", "ref": "lab/swarm/w4-73-gpu4/manifest.json",
      "rc": 0, "sha256": "a" * 64}
SUBS = ["mesa-driver-selection", "shader-compiler-pipeline",
        "vulkan-feature-conformance", "opengl-gles-conformance",
        "fence-syncobj-semantics", "dma-buf-gbm-sharing",
        "memory-allocation-budget", "crash-dump-capture"]


def run_checker(*paths):
    return subprocess.run([sys.executable, str(CHECKER), *map(str, paths)],
                          capture_output=True, text=True)


def manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


class TestGpu4(unittest.TestCase):
    def check_mutation(self, mutate, expect_pass=False):
        m = copy.deepcopy(manifest())
        mutate(m)
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as f:
            json.dump(m, f)
            path = f.name
        try:
            r = run_checker(path)
        finally:
            Path(path).unlink()
        if expect_pass:
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        else:
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("FAIL", r.stdout)
        return r

    def coherent(self, m, ngates, nsubs):
        for i in range(1, ngates + 1):
            m["gates"][i].update(status="pass-offline", evidence=[EV])
        for s in SUBS[:nsubs]:
            m["userspace"][s].update(status="verified-offline", evidence=[EV])
        m["score"]["offline_percent"] = round(
            nsubs / 8 * 60 + (ngates + 1) / 5 * 40)

    def test_01_manifest_passes_nao_flashable(self):
        r = run_checker(MANIFEST)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("NAO-FLASHABLE", r.stdout)
        self.assertIn("offline=8%", r.stdout)
        self.assertIn("hw=0%", r.stdout)

    def test_02_pass_fixtures_pass(self):
        passes = sorted((LANE / "fixtures").glob("pass-*.json"))
        self.assertGreaterEqual(len(passes), 1)
        self.assertEqual(run_checker(*passes).returncode, 0)

    def test_03_at_least_12_fail_fixtures_all_rejected(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(fixture=f.name):
                self.assertEqual(run_checker(f).returncode, 1)

    def test_04_travas_e_veredito(self):
        m = manifest()
        self.assertIs(m["flashable"], False)
        self.assertIs(m["authorizes_flash"], False)
        self.assertIs(m["executes_hardware"], False)
        self.assertEqual(m["claimed_verdict"], "NAO-FLASHABLE")
        self.assertIn("dl0-playback", m["forbidden_actions"])

    def test_05_estado_honesto_sem_numeros(self):
        m = manifest()
        self.assertEqual(sorted(m["userspace"]), sorted(SUBS))
        for name, sub in m["userspace"].items():
            self.assertEqual(sub["status"], "unknown", name)
            self.assertEqual(sub["numeric_claims"], [], name)
        self.assertEqual(m["userspace_plan"]["api_target"], "undecided")
        self.assertEqual(m["userspace_plan"]["conformance_policy"],
                         "undecided")
        self.assertEqual(m["userspace_plan"]["mesa_driver_candidate"],
                         "undecided")
        self.assertEqual(m["gpu"]["driver_support_status"], "unverified")

    def test_06_gates_ordem_e_g5_bloqueado(self):
        gates = manifest()["gates"]
        self.assertEqual([g["id"] for g in gates],
                         ["G0", "G1", "G2", "G3", "G4", "G5"])
        self.assertEqual(gates[0]["status"], "pass-offline")
        self.assertEqual(gates[5]["status"], "blocked")

    def test_07_score_formula(self):
        self.assertEqual(manifest()["score"],
                         {"offline_percent": 8, "hw_percent": 0})
        self.check_mutation(lambda m: m["score"].update(offline_percent=9))

    def test_08_numero_inventado_reprova(self):
        def mut(m):
            m["userspace"]["vulkan-feature-conformance"][
                "numeric_claims"] = [
                {"kind": "extension-count", "value": 99, "unit": "count"}]
        self.check_mutation(mut)

    def test_09_dependencias_do_plano_reprovam(self):
        # mesa+shader verificados (G1 coerente) mas candidato undecided
        self.check_mutation(lambda m: self.coherent(m, 1, 2))
        # vulkan/gles verificados mas api_target undecided
        def api(m):
            self.coherent(m, 2, 4)
            m["userspace_plan"]["mesa_driver_candidate"] = "panvk+panfrost"
        self.check_mutation(api)
        # stack verificada sem G4/todos verificados
        self.check_mutation(lambda m: m["userspace_plan"].update(
            stack_status="verified-offline", evidence=[EV],
            api_target="vulkan+opengl-gles",
            conformance_policy="cts-required",
            mesa_driver_candidate="panvk+panfrost"))

    def test_10_coerencia_kernel_userspace(self):
        self.check_mutation(lambda m: (
            m["gpu"].update(kernel_driver_candidate="vendor-kbase"),
            m["userspace_plan"].update(mesa_driver_candidate="panvk")))
        self.check_mutation(lambda m: m["userspace_plan"].update(
            mesa_driver_candidate="vendor-blob"))

    def test_11_gate_pulado_reprova(self):
        def mut(m):
            m["gates"][3].update(status="pass-offline", evidence=[EV])
        self.check_mutation(mut)

    def test_12_tipos_estritos(self):
        self.check_mutation(lambda m: m.update(flashable=0))
        self.check_mutation(lambda m: m["score"].update(hw_percent=False))
        self.check_mutation(lambda m: m["gates"][0]["evidence"][0].update(
            rc=False))

    def test_13_campo_desconhecido_e_duplicado(self):
        self.check_mutation(lambda m: m.update(extra=1))
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as f:
            f.write('{"lane": "w4-73-gpu4", "lane": "w4-73-gpu4"}')
            path = f.name
        try:
            self.assertEqual(run_checker(path).returncode, 1)
        finally:
            Path(path).unlink()

    def test_14_json_invalido_e_ausente_sem_traceback(self):
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as f:
            f.write("{nao-json")
            path = f.name
        try:
            r = run_checker(path, ROOT / "nao-existe.json")
        finally:
            Path(path).unlink()
        self.assertEqual(r.returncode, 1)
        self.assertNotIn("Traceback", r.stdout + r.stderr)

    def test_15_progresso_coerente_passa(self):
        # G1 pass + mesa/shader verificados: 2/8, 2/5 -> 31%
        def mut(m):
            self.coherent(m, 1, 2)
            m["userspace_plan"]["mesa_driver_candidate"] = "panvk+panfrost"
            m["userspace"]["shader-compiler-pipeline"][
                "numeric_claims"] = [
                {"kind": "shader-stage-count", "value": 5, "unit": "count"}]
        self.check_mutation(mut, expect_pass=True)

    def test_16_completo_coerente_passa_mas_hw_zero(self):
        def mut(m):
            self.coherent(m, 4, 8)
            m["userspace_plan"].update(
                stack_status="verified-offline", evidence=[EV],
                api_target="vulkan+opengl-gles",
                conformance_policy="cts-required",
                mesa_driver_candidate="panvk+panfrost")
            m["gpu"]["driver_support_status"] = "verified-offline"
            m["score"]["offline_percent"] = 100
        r = self.check_mutation(mut, expect_pass=True)
        self.assertIn("hw=0%", r.stdout)
        self.assertIn("NAO-FLASHABLE", r.stdout)

    def test_17_doc_declara_nao_flashable(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("NAO-FLASHABLE", text)
        self.assertIn("w4-73-gpu4", text)
        self.assertNotIn("FLASHABLE.", text.replace("NAO-FLASHABLE.", ""))

    def test_18_run_sh_executavel(self):
        run = LANE / "run.sh"
        self.assertTrue(run.exists())
        self.assertIn("NAO-FLASHABLE", run.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
