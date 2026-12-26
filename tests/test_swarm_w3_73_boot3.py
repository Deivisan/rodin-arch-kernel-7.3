"""Testes w3-73-boot3: transicoes temporais/modos de falha, fail-closed."""
import copy
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w3-73-boot3"
sys.path.insert(0, str(LANE))
import boot3  # noqa: E402


def load(name):
    return json.loads((LANE / name).read_text(encoding="utf-8"))


def apply_delta(base, delta):
    m = copy.deepcopy(base)
    for path, value in delta["set"]:
        cur = m
        for key in path[:-1]:
            cur = cur[key]
        cur[path[-1]] = value
    for path in delta["delete"]:
        cur = m
        for key in path[:-1]:
            cur = cur[key]
        del cur[path[-1]]
    return m


class TestManifests(unittest.TestCase):
    def test_current_fail_honesto_44(self):
        errors, fails = boot3.check(load("manifest.current.json"))
        self.assertEqual(errors, [])
        self.assertEqual(len(fails), 44)  # 22 criterios + 22 bloqueios
        self.assertEqual(sum(f.startswith("F_CRITERION_OPEN") for f in fails), 22)
        self.assertEqual(sum(f.startswith("F_BLOCKER_PRESENT") for f in fails), 22)

    def test_example_pass_sintetico(self):
        m = load("manifest.example.json")
        self.assertEqual(boot3.check(m), ([], []))
        self.assertTrue(m["synthetic"])
        self.assertIn("SYNTHETIC_NOT_AUTHORIZATION", m["note"])

    def test_invariantes_nos_dois(self):
        for name in ("manifest.current.json", "manifest.example.json"):
            m = load(name)
            self.assertIs(m["flashable"], False, name)
            self.assertIs(m["authorizes"], False, name)
            self.assertIs(m["stop_before_flash"], True, name)
            self.assertEqual(m["hw_proof"], 0, name)
            self.assertEqual(m["prior_layers"],
                             ["w1-73-boot", "w2-73-boot2"], name)
            self.assertEqual(m["chain_order"],
                             ["X1", "X2", "X3", "X4", "X5", "X0"], name)

    def test_timing_tetos_e_soma(self):
        for name in ("manifest.current.json", "manifest.example.json"):
            t = load(name)["timing_ms"]
            self.assertEqual(t["total"],
                             sum(v for k, v in t.items() if k != "total"))
            self.assertLessEqual(t["total"], 32000)
            for gid, cap in boot3.TIMING_CAPS_MS.items():
                self.assertGreater(t[gid], 0)
                self.assertLessEqual(t[gid], cap)
            normal = sum(t[g] for g in ("X1", "X2", "X3", "X4", "X5"))
            self.assertLess(t["X0"] * 2, normal)

    def test_cascata_x1_aberto_derruba_todos(self):
        m = load("manifest.example.json")
        x1 = next(g for g in m["gates"] if g["id"] == "X1")
        x1["criteria"][0]["satisfied"] = False
        x1["criteria"][0]["evidence_ids"] = []
        x1["claimed"] = "fail"
        errors, _ = boot3.check(m)
        mism = {e.split()[1].split(":")[0] for e in errors
                if e.startswith("E_CLAIMED_MISMATCH")}
        # X2..X5 e X0 seguem claimed=pass mas derivam fail pela cascata
        self.assertEqual(mism, {"X2", "X3", "X4", "X5", "X0"})

    def test_sem_evidencia_reutilizada_no_example(self):
        m = load("manifest.example.json")
        ids = [eid for g in m["gates"] for c in g["criteria"]
               for eid in c["evidence_ids"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 23)  # 22 criterios, handoff-time x2


class TestFixtures(unittest.TestCase):
    def test_fixtures_negativas(self):
        files = sorted((LANE / "fixtures").glob("neg-*.json"))
        self.assertGreaterEqual(len(files), 12)
        for f in files:
            with self.subTest(fixture=f.name):
                delta = json.loads(f.read_text(encoding="utf-8"))
                m = apply_delta(load(delta["base"]), delta)
                errors, _ = boot3.check(m)
                codes = {e.split()[0] for e in errors}
                self.assertIn(delta["expect"], codes,
                              f"{f.name}: {errors}")


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(LANE / "boot3.py"), *args],
            capture_output=True, text=True)

    def test_rc_example_0_current_1(self):
        r = self.run_cli(str(LANE / "manifest.example.json"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS errors=0 fails=0", r.stdout)
        self.assertIn("STOP_BEFORE_FLASH", r.stdout)
        r = self.run_cli(str(LANE / "manifest.current.json"))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FAIL errors=0 fails=44", r.stdout)

    def test_rc_uso_e_io_2(self):
        self.assertEqual(self.run_cli().returncode, 2)
        self.assertEqual(
            self.run_cli(str(LANE / "nao-existe.json")).returncode, 2)


if __name__ == "__main__":
    unittest.main()
