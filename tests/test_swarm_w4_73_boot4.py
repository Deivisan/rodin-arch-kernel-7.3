"""Testes w4-73-boot4: recuperacao/diagnostico offline, fail-closed."""
import copy
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w4-73-boot4"
sys.path.insert(0, str(LANE))
import boot4  # noqa: E402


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
    def test_current_fail_honesto_46(self):
        errors, fails = boot4.check(load("manifest.current.json"))
        self.assertEqual(errors, [])
        self.assertEqual(len(fails), 46)  # 23 criterios + 23 bloqueios
        self.assertEqual(sum(f.startswith("F_CRITERION_OPEN") for f in fails), 23)
        self.assertEqual(sum(f.startswith("F_BLOCKER_PRESENT") for f in fails), 23)

    def test_example_pass_sintetico(self):
        m = load("manifest.example.json")
        self.assertEqual(boot4.check(m), ([], []))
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
                             ["w1-73-boot", "w2-73-boot2", "w3-73-boot3"], name)
            self.assertEqual(m["chain_order"],
                             ["Y1", "Y2", "Y3", "Y4", "Y5", "Y0"], name)

    def test_current_sem_retry_nenhum(self):
        r = load("manifest.current.json")["retry_policy"]
        self.assertEqual(r["max_attempts"], 0)
        self.assertEqual(r["backoff_ms"], [])
        self.assertEqual(r["total_backoff_ms"], 0)

    def test_retry_example_orcamento(self):
        r = load("manifest.example.json")["retry_policy"]
        self.assertLessEqual(r["max_attempts"], boot4.RETRY_MAX_ATTEMPTS)
        self.assertEqual(len(r["backoff_ms"]), r["max_attempts"])
        self.assertEqual(r["total_backoff_ms"], sum(r["backoff_ms"]))
        self.assertTrue(all(b > a for a, b in
                            zip(r["backoff_ms"], r["backoff_ms"][1:])))
        self.assertIs(r["deterministic_retry"], False)
        self.assertIs(r["unknown_retry"], False)
        self.assertIs(r["evidence_preserved_before_retry"], True)

    def test_decision_table_so_para(self):
        for name in ("manifest.current.json", "manifest.example.json"):
            dt = load(name)["decision_table"]
            self.assertEqual(dt, boot4.DECISION_TABLE, name)
            self.assertLessEqual({row["action"] for row in dt},
                                 boot4.ALLOWED_ACTIONS, name)
            unknown = next(r for r in dt if r["signature"] == "SIG-UNKNOWN")
            self.assertEqual(unknown["action"], "STOP_AND_ESCALATE", name)

    def test_cascata_y1_aberto_derruba_todos(self):
        m = load("manifest.example.json")
        y1 = next(g for g in m["gates"] if g["id"] == "Y1")
        y1["criteria"][0]["satisfied"] = False
        y1["criteria"][0]["evidence_ids"] = []
        y1["claimed"] = "fail"
        errors, _ = boot4.check(m)
        mism = {e.split()[1].split(":")[0] for e in errors
                if e.startswith("E_CLAIMED_MISMATCH")}
        self.assertEqual(mism, {"Y2", "Y3", "Y4", "Y5", "Y0"})

    def test_sem_evidencia_reutilizada_no_example(self):
        m = load("manifest.example.json")
        ids = [eid for g in m["gates"] for c in g["criteria"]
               for eid in c["evidence_ids"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 23)  # 1 por criterio

    def test_nao_dict_e_erro(self):
        errors, fails = boot4.check(["nao", "dict"])
        self.assertEqual([e.split()[0] for e in errors], ["E_TYPE"])
        self.assertEqual(fails, [])


class TestFixtures(unittest.TestCase):
    def test_fixtures_negativas(self):
        files = sorted((LANE / "fixtures").glob("neg-*.json"))
        self.assertGreaterEqual(len(files), 12)
        for f in files:
            with self.subTest(fixture=f.name):
                delta = json.loads(f.read_text(encoding="utf-8"))
                m = apply_delta(load(delta["base"]), delta)
                errors, _ = boot4.check(m)
                codes = {e.split()[0] for e in errors}
                self.assertIn(delta["expect"], codes,
                              f"{f.name}: {errors}")


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(LANE / "boot4.py"), *args],
            capture_output=True, text=True)

    def test_rc_example_0(self):
        r = self.run_cli(str(LANE / "manifest.example.json"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS errors=0 fails=0", r.stdout)
        self.assertIn("STOP_BEFORE_FLASH", r.stdout)

    def test_rc_current_1(self):
        r = self.run_cli(str(LANE / "manifest.current.json"))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FAIL errors=0 fails=46", r.stdout)

    def test_rc_uso_2(self):
        self.assertEqual(self.run_cli().returncode, 2)

    def test_rc_io_2(self):
        self.assertEqual(
            self.run_cli(str(LANE / "nao-existe.json")).returncode, 2)


if __name__ == "__main__":
    unittest.main()
