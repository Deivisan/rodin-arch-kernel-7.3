"""Testes da lane w1-73-boot (matriz gate x evidencia, fail-closed)."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w1-73-boot"
spec = importlib.util.spec_from_file_location("w1_73_boot", LANE / "boot.py")
boot = importlib.util.module_from_spec(spec)
spec.loader.exec_module(boot)


def load(name):
    return json.loads((LANE / name).read_text(encoding="utf-8"))


def apply_delta(base, delta):
    m = copy.deepcopy(base)
    for path, value in delta.get("set", []):
        node = m
        for key in path[:-1]:
            node = node[key]
        node[path[-1]] = value
    for path in delta.get("delete", []):
        node = m
        for key in path[:-1]:
            node = node[key]
        del node[path[-1]]
    return m


class TestManifestos(unittest.TestCase):
    def test_current_fail_honesto(self):
        errors, fails = boot.check(load("manifest.current.json"))
        self.assertEqual(errors, [])
        # 20 criterios abertos + 19 bloqueios, nenhum gate passa
        self.assertEqual(len(fails), 39)
        self.assertEqual(sum(f.startswith("F_CRITERION_OPEN") for f in fails), 20)
        self.assertEqual(sum(f.startswith("F_BLOCKER_PRESENT") for f in fails), 19)

    def test_example_sintetico_pass(self):
        m = load("manifest.example.json")
        self.assertTrue(m["synthetic"])
        self.assertIn("SYNTHETIC_NOT_AUTHORIZATION", m["note"])
        self.assertEqual(boot.check(m), ([], []))

    def test_invariantes_nos_dois(self):
        for name in ("manifest.current.json", "manifest.example.json"):
            m = load(name)
            self.assertIs(m["flashable"], False)
            self.assertIs(m["authorizes"], False)
            self.assertIs(m["stop_before_flash"], True)
            self.assertEqual(m["hw_proof"], 0)

    def test_matriz_current(self):
        matrix = load("manifest.current.json")["matrix"]
        self.assertEqual({g: r["blockers"] for g, r in matrix.items()},
                         {"G0": 2, "G1": 3, "G2": 7, "G3": 2, "G4": 3, "G5": 2})
        self.assertTrue(all(r["derived"] == "fail" for r in matrix.values()))
        self.assertTrue(all(r["criteria_satisfied"] == 0
                            for r in matrix.values()))
        self.assertEqual(sum(r["criteria_total"] for r in matrix.values()), 20)

    def test_escada_de_evidencia(self):
        s = boot.KIND_STRENGTH
        self.assertLess(s["doc"], s["paper_audit"])
        self.assertLess(s["static_check"], s["qemu"])
        self.assertLess(s["qemu"], s["bench_ro"])  # QEMU nunca fecha bancada
        self.assertLess(s["bench_ro"], s["hw_log"])
        self.assertLess(s["hw_log"], s["human_ok"])


class TestFixturesNegativas(unittest.TestCase):
    def test_todas_reprovam_com_codigo_esperado(self):
        fixtures = sorted((LANE / "fixtures").glob("neg-*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for path in fixtures:
            delta = json.loads(path.read_text(encoding="utf-8"))
            with self.subTest(fixture=path.name):
                m = apply_delta(load(delta["base"]), delta)
                errors, _ = boot.check(m)
                codes = [e.split(" ", 1)[0] for e in errors]
                self.assertIn(delta["expect"], codes,
                              f"{path.name}: {errors}")


class TestFailClosedExtra(unittest.TestCase):
    def setUp(self):
        self.example = load("manifest.example.json")

    def codes(self, m):
        return [e.split(" ", 1)[0] for e in boot.check(m)[0]]

    def test_nao_objeto_e_vazio(self):
        self.assertIn("E_TYPE", self.codes([]))
        self.assertIn("E_KEYS", self.codes({}))

    def test_ref_privada(self):
        m = copy.deepcopy(self.example)
        m["evidence_registry"][0]["ref"] = "log em /home/alguem/x.txt"
        self.assertIn("E_PRIVATE", self.codes(m))

    def test_hw_log_nao_sintetico(self):
        m = copy.deepcopy(self.example)
        m["synthetic"] = False
        m["note"] = "real"
        for ev in m["evidence_registry"]:
            if ev["kind"] == "bench_ro":
                ev["kind"] = "hw_log"
        self.assertIn("E_HW_LOG_UNVERIFIED", self.codes(m))

    def test_cascata_dependencia(self):
        # G1 aberto derruba G3/G2/G0/G4/G5 mesmo com claimed ajustado so no G1:
        # claimed=pass nos dependentes vira mismatch, nao passe silencioso.
        m = copy.deepcopy(self.example)
        g1 = next(g for g in m["gates"] if g["id"] == "G1")
        g1["claimed"] = "fail"
        g1["criteria"][0]["satisfied"] = False
        g1["criteria"][0]["evidence_ids"] = []
        errors, fails = boot.check(m)
        self.assertTrue(any("E_CLAIMED_MISMATCH" in e and "G5" in e
                            for e in errors), errors)
        self.assertTrue(any("F_CRITERION_OPEN" in f for f in fails))

    def test_satisfied_tipo_errado(self):
        m = copy.deepcopy(self.example)
        m["gates"][0]["criteria"][0]["satisfied"] = "false"
        self.assertIn("E_SATISFIED_TYPE", self.codes(m))


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(LANE / "boot.py"), *args],
            capture_output=True, text=True, timeout=30)

    def test_rc_current_example_ausente(self):
        r = self.run_cli(str(LANE / "manifest.current.json"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAIL errors=0 fails=39", r.stdout)
        r = self.run_cli(str(LANE / "manifest.example.json"))
        self.assertEqual(r.returncode, 0)
        self.assertIn("PASS", r.stdout)
        self.assertIn("STOP_BEFORE_FLASH", r.stdout)
        self.assertEqual(self.run_cli(str(LANE / "nada.json")).returncode, 2)
        self.assertEqual(self.run_cli().returncode, 2)


if __name__ == "__main__":
    unittest.main()
