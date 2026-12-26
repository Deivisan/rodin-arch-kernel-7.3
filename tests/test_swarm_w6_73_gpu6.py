#!/usr/bin/env python3
"""Testes da lane w6-73-gpu6 (NAO-FLASHABLE, offline). Stdlib apenas."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w6-73-gpu6"
CHECKER = LANE / "gpu6_check.py"
MANIFEST = LANE / "manifest.json"
DOC = ROOT / "docs" / "swarm" / "w6-73-gpu6.md"
EV = {"kind": "source", "ref": "lab/swarm/w6-73-gpu6/manifest.json",
      "rc": 0, "sha256": "a" * 64}
SUBS = ["tiling-layout", "framebuffer-compression",
        "color-format-support", "texture-compression-formats",
        "msaa-resolve-path", "depth-stencil-path",
        "bandwidth-budget-model", "display-scanout-coupling"]


def run_checker(*paths):
    return subprocess.run([sys.executable, str(CHECKER), *map(str, paths)],
                          capture_output=True, text=True)


def manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


class TestGpu6(unittest.TestCase):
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
            m["render"][s].update(status="verified-offline", evidence=[EV])
        m["score"]["offline_percent"] = round(
            nsubs / 8 * 60 + (ngates + 1) / 5 * 40)

    def decide(self, m, comp="optional-acceleration",
               fmt="open-formats-only", coup="coupled-scanout"):
        m["render_plan"].update(compression_policy=comp,
                                format_policy=fmt, coupling_policy=coup)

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
        self.assertEqual(sorted(m["render"]), sorted(SUBS))
        for name, sub in m["render"].items():
            self.assertEqual(sub["status"], "unknown", name)
            self.assertEqual(sub["numeric_claims"], [], name)
        self.assertEqual(m["render_plan"]["compression_policy"], "undecided")
        self.assertEqual(m["render_plan"]["format_policy"], "undecided")
        self.assertEqual(m["render_plan"]["coupling_policy"], "undecided")
        self.assertEqual(m["render_plan"]["render_status"], "unknown")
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
            m["render"]["bandwidth-budget-model"]["numeric_claims"] = [
                {"kind": "bandwidth-budget-mib-per-s", "value": 8000,
                 "unit": "mib-per-s"}]
        self.check_mutation(mut)

    def test_09_dependencias_do_plano_reprovam(self):
        # tiling+compressao verificados (G1 coerente) mas policy undecided
        self.check_mutation(lambda m: self.coherent(m, 1, 2))
        # formatos verificados mas format_policy undecided
        def fmt(m):
            self.coherent(m, 2, 4)
            self.decide(m, fmt="undecided")
        self.check_mutation(fmt)
        # banda/scanout verificados sob no-coupling-claim
        def coup(m):
            self.coherent(m, 4, 8)
            self.decide(m, coup="no-coupling-claim")
        self.check_mutation(coup)
        # render verificado sem G4/todos verificados
        def rend(m):
            self.decide(m)
            m["render_plan"].update(render_status="verified-offline",
                                    evidence=[EV])
        self.check_mutation(rend)

    def test_10_combinacoes_contraditorias(self):
        self.check_mutation(lambda m: m["render_plan"].update(
            compression_policy="required-for-scanout",
            coupling_policy="decoupled-composition"))
        def no_comp(m):
            self.coherent(m, 1, 2)
            self.decide(m, comp="no-compression-claim")
        self.check_mutation(no_comp)
        def no_fmt(m):
            self.coherent(m, 2, 4)
            self.decide(m, fmt="no-format-claim")
        self.check_mutation(no_fmt)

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
            f.write('{"lane": "w6-73-gpu6", "lane": "w6-73-gpu6"}')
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
            m["render"]["tiling-layout"]["evidence"] = [
                dict(EV, rc=1)]
        def sha(m):
            base(m)
            m["render"]["tiling-layout"]["evidence"] = [
                dict(EV, sha256="abc")]
        def pth(m):
            base(m)
            m["render"]["tiling-layout"]["evidence"] = [
                dict(EV, ref="../fora.md")]
        for mut in (rc, sha, pth):
            self.check_mutation(mut)

    def test_16_progresso_coerente_passa(self):
        # G1 pass + tiling/compressao verificados: 2/8, 2/5 -> 31%
        def mut(m):
            self.coherent(m, 1, 2)
            self.decide(m)
            m["render"]["tiling-layout"][
                "numeric_claims"] = [
                {"kind": "tile-width-pixels", "value": 16,
                 "unit": "pixels"}]
        self.check_mutation(mut, expect_pass=True)

    def test_17_completo_coerente_passa_mas_hw_zero(self):
        def mut(m):
            self.coherent(m, 4, 8)
            self.decide(m)
            m["render_plan"].update(render_status="verified-offline",
                                      evidence=[EV])
            m["gpu"]["driver_support_status"] = "verified-offline"
            m["score"]["offline_percent"] = 100
        r = self.check_mutation(mut, expect_pass=True)
        self.assertIn("hw=0%", r.stdout)
        self.assertIn("NAO-FLASHABLE", r.stdout)

    def test_18_doc_declara_nao_flashable(self):
        text = DOC.read_text(encoding="utf-8")
        self.assertIn("NAO-FLASHABLE", text)
        self.assertIn("w6-73-gpu6", text)
        self.assertNotIn("FLASHABLE.", text.replace("NAO-FLASHABLE.", ""))

    def test_19_run_sh_e_modulo_gpu6(self):
        run = LANE / "run.sh"
        self.assertTrue(run.exists())
        self.assertIn("NAO-FLASHABLE", run.read_text(encoding="utf-8"))
        mods = sorted(p.name for p in LANE.glob("*.py"))
        self.assertTrue(mods)
        self.assertTrue(all(n.startswith("gpu6_") for n in mods), mods)


if __name__ == "__main__":
    unittest.main(verbosity=2)
