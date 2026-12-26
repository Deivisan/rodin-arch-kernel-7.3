#!/usr/bin/env python3
"""Testes da lane w5-73-gpu5 (NAO-FLASHABLE, offline). Stdlib apenas."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w5-73-gpu5"
CHECKER = LANE / "gpu5_check.py"
MANIFEST = LANE / "manifest.json"
DOC = ROOT / "docs" / "swarm" / "w5-73-gpu5.md"
EV = {"kind": "source", "ref": "lab/swarm/w5-73-gpu5/manifest.json",
      "rc": 0, "sha256": "a" * 64}
SUBS = ["address-space-isolation", "untrusted-shader-sandbox",
        "firmware-signature-verification", "secure-context-policy",
        "job-preemption-priority", "cache-partitioning-sidechannel",
        "debug-access-gating", "fault-audit-logging"]


def run_checker(*paths):
    return subprocess.run([sys.executable, str(CHECKER), *map(str, paths)],
                          capture_output=True, text=True)


def manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


class TestGpu5(unittest.TestCase):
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
            m["security"][s].update(status="verified-offline", evidence=[EV])
        m["score"]["offline_percent"] = round(
            nsubs / 8 * 60 + (ngates + 1) / 5 * 40)

    def decide(self, m, trust="kernel-rooted", debug="gated-authenticated",
               tenancy="multi-tenant-isolated"):
        m["security_plan"].update(trust_model=trust, debug_policy=debug,
                                  tenancy_policy=tenancy)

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
        self.assertEqual(sorted(m["security"]), sorted(SUBS))
        for name, sub in m["security"].items():
            self.assertEqual(sub["status"], "unknown", name)
            self.assertEqual(sub["numeric_claims"], [], name)
        self.assertEqual(m["security_plan"]["trust_model"], "undecided")
        self.assertEqual(m["security_plan"]["debug_policy"], "undecided")
        self.assertEqual(m["security_plan"]["tenancy_policy"], "undecided")
        self.assertEqual(m["security_plan"]["isolation_status"], "unknown")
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
        self.check_mutation(lambda m: m["score"].update(hw_percent=1))

    def test_08_numero_inventado_reprova(self):
        def mut(m):
            m["security"]["cache-partitioning-sidechannel"][
                "numeric_claims"] = [
                {"kind": "cache-partition-count", "value": 4,
                 "unit": "count"}]
        self.check_mutation(mut)

    def test_09_dependencias_do_plano_reprovam(self):
        # address+sandbox verificados (G1 coerente) mas tenancy undecided
        self.check_mutation(lambda m: self.coherent(m, 1, 2))
        # firmware/secure verificados mas trust undecided
        def trust(m):
            self.coherent(m, 2, 4)
            m["security_plan"].update(
                tenancy_policy="multi-tenant-isolated")
        self.check_mutation(trust)
        # cache verificado sob single-tenant-only
        def cache(m):
            self.coherent(m, 3, 6)
            self.decide(m, tenancy="single-tenant-only")
        self.check_mutation(cache)
        # isolamento verificado sem G4/todos verificados
        def isol(m):
            self.decide(m)
            m["security_plan"].update(isolation_status="verified-offline",
                                      evidence=[EV])
        self.check_mutation(isol)

    def test_10_combinacoes_contraditorias(self):
        self.check_mutation(lambda m: m["security_plan"].update(
            debug_policy="open-debug",
            tenancy_policy="multi-tenant-isolated"))
        def secure_open(m):
            self.coherent(m, 2, 4)
            self.decide(m, debug="open-debug",
                        tenancy="single-tenant-only")
        self.check_mutation(secure_open)
        def no_trust(m):
            self.coherent(m, 2, 4)
            self.decide(m, trust="no-trust-claim")
        self.check_mutation(no_trust)

    def test_11_gate_pulado_e_g5(self):
        self.check_mutation(lambda m: m["gates"][3].update(
            status="pass-offline", evidence=[EV]))
        self.check_mutation(lambda m: m["gates"][5].update(
            status="pass-offline", evidence=[EV]))

    def test_12_tipos_estritos(self):
        self.check_mutation(lambda m: m.update(flashable=0))
        self.check_mutation(lambda m: m.update(authorizes_flash="false"))
        self.check_mutation(lambda m: m["score"].update(hw_percent=False))
        self.check_mutation(lambda m: m["gates"][0]["evidence"][0].update(
            rc=False))
        self.check_mutation(lambda m: m["score"].update(
            offline_percent=-8))

    def test_13_campo_desconhecido_e_duplicado(self):
        self.check_mutation(lambda m: m.update(extra=1))
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as f:
            f.write('{"lane": "w5-73-gpu5", "lane": "w5-73-gpu5"}')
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

    def test_15_evidencia_rc_sha_path(self):
        def base(m):
            self.coherent(m, 1, 2)
            self.decide(m)
        def rc(m):
            base(m)
            m["security"]["address-space-isolation"]["evidence"] = [
                dict(EV, rc=1)]
        def sha(m):
            base(m)
            m["security"]["address-space-isolation"]["evidence"] = [
                dict(EV, sha256="abc")]
        def pth(m):
            base(m)
            m["security"]["address-space-isolation"]["evidence"] = [
                dict(EV, ref="../fora.md")]
        for mut in (rc, sha, pth):
            self.check_mutation(mut)

    def test_16_progresso_coerente_passa(self):
        # G1 pass + address/sandbox verificados: 2/8, 2/5 -> 31%
        def mut(m):
            self.coherent(m, 1, 2)
            self.decide(m)
            m["security"]["address-space-isolation"][
                "numeric_claims"] = [
                {"kind": "address-space-count", "value": 8,
                 "unit": "count"}]
        self.check_mutation(mut, expect_pass=True)

    def test_17_completo_coerente_passa_mas_hw_zero(self):
        def mut(m):
            self.coherent(m, 4, 8)
            self.decide(m)
            m["security_plan"].update(isolation_status="verified-offline",
                                      evidence=[EV])
            m["gpu"]["driver_support_status"] = "verified-offline"
            m["score"]["offline_percent"] = 100
        r = self.check_mutation(mut, expect_pass=True)
        self.assertIn("hw=0%", r.stdout)
        self.assertIn("NAO-FLASHABLE", r.stdout)

    def test_18_doc_declara_nao_flashable(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("NAO-FLASHABLE", text)
        self.assertIn("w5-73-gpu5", text)
        self.assertNotIn("FLASHABLE.", text.replace("NAO-FLASHABLE.", ""))

    def test_19_run_sh_e_modulo_gpu5(self):
        run = LANE / "run.sh"
        self.assertTrue(run.exists())
        self.assertIn("NAO-FLASHABLE", run.read_text(encoding="utf-8"))
        mods = sorted(p.name for p in LANE.glob("*.py"))
        self.assertTrue(mods)
        self.assertTrue(all(n.startswith("gpu5_") for n in mods), mods)


if __name__ == "__main__":
    unittest.main(verbosity=2)
