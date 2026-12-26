#!/usr/bin/env python3
"""Testes da lane w3-73-gpu3 (NAO-FLASHABLE, offline). Stdlib apenas."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w3-73-gpu3"
CHECKER = LANE / "check_gpu3.py"
MANIFEST = LANE / "manifest.json"
DOC = ROOT / "docs" / "swarm" / "w3-73-gpu3.md"
EV = {"kind": "source", "ref": "lab/swarm/w3-73-gpu3/manifest.json",
      "rc": 0, "sha256": "a" * 64}
SUBS = ["probe-order", "power-clock-reset", "firmware-load-sequence",
        "mmu-fault-handling", "job-scheduling-watchdog",
        "display-composition-handoff", "perf-counters-tracing",
        "recovery-reset-escalation"]


def run_checker(*paths):
    return subprocess.run([sys.executable, str(CHECKER), *map(str, paths)],
                          capture_output=True, text=True)


def manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


class TestGpu3(unittest.TestCase):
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
        self.assertEqual(sorted(m["bringup"]), sorted(SUBS))
        for name, sub in m["bringup"].items():
            self.assertEqual(sub["status"], "unknown", name)
            self.assertEqual(sub["numeric_claims"], [], name)
        self.assertEqual(m["bringup_plan"]["firmware_requirement"], "unknown")
        self.assertEqual(m["bringup_plan"]["reset_policy"], "undecided")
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

    def test_08_timeout_inventado_reprova(self):
        def mut(m):
            m["bringup"]["power-clock-reset"]["numeric_claims"] = [
                {"kind": "timeout-ms", "value": 10, "unit": "ms"}]
        self.check_mutation(mut)

    def test_09_dependencias_do_plano_reprovam(self):
        # firmware verificado (G1+G2 coerentes) mas requisito unknown
        def fw(m):
            for i in (1, 2):
                m["gates"][i].update(status="pass-offline", evidence=[EV])
            for s in SUBS[:4]:
                m["bringup"][s].update(status="verified-offline", evidence=[EV])
            m["score"]["offline_percent"] = round(4 / 8 * 60 + 3 / 5 * 40)
        self.check_mutation(fw)
        # sequencia verificada sem G4/todos verificados
        self.check_mutation(lambda m: m["bringup_plan"].update(
            sequence_status="verified-offline", evidence=[EV],
            firmware_requirement="required", reset_policy="soft-reset"))

    def test_10_gate_pulado_reprova(self):
        def mut(m):
            m["gates"][3].update(status="pass-offline", evidence=[EV])
        self.check_mutation(mut)

    def test_11_tipos_estritos(self):
        self.check_mutation(lambda m: m.update(flashable=0))
        self.check_mutation(lambda m: m["score"].update(hw_percent=False))
        self.check_mutation(lambda m: m["gates"][0]["evidence"][0].update(
            rc=False))

    def test_12_campo_desconhecido_e_duplicado(self):
        self.check_mutation(lambda m: m.update(extra=1))
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as f:
            f.write('{"lane": "w3-73-gpu3", "lane": "w3-73-gpu3"}')
            path = f.name
        try:
            self.assertEqual(run_checker(path).returncode, 1)
        finally:
            Path(path).unlink()

    def test_13_json_invalido_e_ausente_sem_traceback(self):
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

    def test_14_progresso_coerente_passa(self):
        # G1 pass + probe/power verificados: 2/8, 2/5 -> 31%
        def mut(m):
            m["gates"][1].update(status="pass-offline", evidence=[EV])
            for name in ("probe-order", "power-clock-reset"):
                m["bringup"][name].update(status="verified-offline",
                                          evidence=[EV])
            m["bringup"]["power-clock-reset"]["numeric_claims"] = [
                {"kind": "timeout-ms", "value": 10, "unit": "ms"}]
            m["score"]["offline_percent"] = round(2 / 8 * 60 + 2 / 5 * 40)
        self.check_mutation(mut, expect_pass=True)

    def test_15_completo_coerente_passa_mas_hw_zero(self):
        def mut(m):
            for i in (1, 2, 3, 4):
                m["gates"][i].update(status="pass-offline", evidence=[EV])
            for s in SUBS:
                m["bringup"][s].update(status="verified-offline", evidence=[EV])
            m["bringup_plan"].update(
                sequence_status="verified-offline", evidence=[EV],
                firmware_requirement="required", reset_policy="soft-reset")
            m["gpu"]["driver_support_status"] = "verified-offline"
            m["score"]["offline_percent"] = 100
        r = self.check_mutation(mut, expect_pass=True)
        self.assertIn("hw=0%", r.stdout)
        self.assertIn("NAO-FLASHABLE", r.stdout)

    def test_16_doc_declara_nao_flashable(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("NAO-FLASHABLE", text)
        self.assertIn("w3-73-gpu3", text)
        self.assertNotIn("FLASHABLE.", text.replace("NAO-FLASHABLE.", ""))

    def test_17_run_sh_executavel(self):
        run = LANE / "run.sh"
        self.assertTrue(run.exists())
        self.assertIn("NAO-FLASHABLE", run.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
