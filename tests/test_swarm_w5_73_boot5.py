"""Testes w5-73-boot5: proveniencia/coerencia de artefatos, fail-closed."""
import copy
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w5-73-boot5"
sys.path.insert(0, str(LANE))
import boot5_catalog  # noqa: E402
import boot5_checker  # noqa: E402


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
    def test_current_fail_honesto_48(self):
        errors, fails = boot5_checker.check(load("manifest.current.json"))
        self.assertEqual(errors, [])
        self.assertEqual(len(fails), 48)  # 24 criterios + 24 bloqueios
        self.assertEqual(sum(f.startswith("F_CRITERION_OPEN") for f in fails), 24)
        self.assertEqual(sum(f.startswith("F_BLOCKER_PRESENT") for f in fails), 24)

    def test_example_pass_sintetico(self):
        m = load("manifest.example.json")
        self.assertEqual(boot5_checker.check(m), ([], []))
        self.assertTrue(m["synthetic"])
        self.assertIn("SYNTHETIC_NOT_AUTHORIZATION", m["note"])

    def test_invariantes_nos_dois(self):
        for name in ("manifest.current.json", "manifest.example.json"):
            m = load(name)
            self.assertIs(m["flashable"], False, name)
            self.assertIs(m["authorizes"], False, name)
            self.assertIs(m["stop_before_flash"], True, name)
            self.assertEqual(m["hw_proof"], 0, name)
            self.assertEqual(m["prior_layers"], boot5_catalog.PRIOR_LAYERS, name)
            self.assertEqual(m["chain_order"],
                             ["Z1", "Z2", "Z3", "Z4", "Z5", "Z0"], name)

    def test_current_bundle_vazio(self):
        m = load("manifest.current.json")
        self.assertTrue(all(not a["present"] and a["generation"] == 0
                            and a["sha256"] == ""
                            for a in m["artifact_registry"]))
        self.assertTrue(all(b["status"] == "unbound"
                            for b in m["binding_table"]))
        self.assertEqual(m["bundle_fingerprint"], "")

    def test_example_geracao_unica_e_fingerprint(self):
        m = load("manifest.example.json")
        self.assertEqual({a["generation"] for a in m["artifact_registry"]}, {1})
        self.assertEqual([a["id"] for a in m["artifact_registry"]],
                         boot5_catalog.ARTIFACTS)
        self.assertTrue(all(b["status"] == "bound" for b in m["binding_table"]))
        self.assertEqual(m["bundle_fingerprint"],
                         boot5_checker.bundle_fingerprint(m["artifact_registry"]))

    def test_mistura_stale_e_erro(self):
        m = load("manifest.example.json")
        m["artifact_registry"][3]["generation"] = 2
        codes = {e.split()[0] for e in boot5_checker.check(m)[0]}
        self.assertIn("E_ARTIFACT_STALE_MIX", codes)
        self.assertIn("E_BINDING_STATUS", codes)  # bindings do initramfs caem

    def test_fingerprint_muda_com_sha(self):
        m = load("manifest.example.json")
        antes = m["bundle_fingerprint"]
        m["artifact_registry"][0]["sha256"] = "0" * 64
        codes = {e.split()[0] for e in boot5_checker.check(m)[0]}
        self.assertIn("E_BUNDLE_FINGERPRINT", codes)
        self.assertNotEqual(antes, boot5_checker.bundle_fingerprint(
            m["artifact_registry"]))

    def test_cascata_z1_aberto_derruba_todos(self):
        m = load("manifest.example.json")
        z1 = next(g for g in m["gates"] if g["id"] == "Z1")
        z1["criteria"][0]["satisfied"] = False
        z1["criteria"][0]["evidence_ids"] = []
        z1["claimed"] = "fail"
        errors, _ = boot5_checker.check(m)
        mism = {e.split()[1].split(":")[0] for e in errors
                if e.startswith("E_CLAIMED_MISMATCH")}
        self.assertEqual(mism, {"Z2", "Z3", "Z4", "Z5", "Z0"})

    def test_sem_evidencia_reutilizada_no_example(self):
        m = load("manifest.example.json")
        ids = [eid for g in m["gates"] for c in g["criteria"]
               for eid in c["evidence_ids"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 25)  # 24 criterios, kernel-dtb x2

    def test_nao_dict_e_erro(self):
        errors, fails = boot5_checker.check(["nao", "dict"])
        self.assertEqual([e.split()[0] for e in errors], ["E_TYPE"])
        self.assertEqual(fails, [])

    def test_modulos_prefixados(self):
        nomes = sorted(p.name for p in LANE.glob("*.py"))
        self.assertEqual(nomes, ["boot5_catalog.py", "boot5_checker.py"])


class TestFixtures(unittest.TestCase):
    def test_fixtures_negativas(self):
        files = sorted((LANE / "fixtures").glob("neg-*.json"))
        self.assertGreaterEqual(len(files), 12)
        for f in files:
            with self.subTest(fixture=f.name):
                delta = json.loads(f.read_text(encoding="utf-8"))
                m = apply_delta(load(delta["base"]), delta)
                errors, _ = boot5_checker.check(m)
                codes = {e.split()[0] for e in errors}
                self.assertIn(delta["expect"], codes,
                              f"{f.name}: {errors}")


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(LANE / "boot5_checker.py"), *args],
            capture_output=True, text=True)

    def test_rc_example_0(self):
        r = self.run_cli(str(LANE / "manifest.example.json"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS errors=0 fails=0", r.stdout)
        self.assertIn("STOP_BEFORE_FLASH", r.stdout)

    def test_rc_current_1(self):
        r = self.run_cli(str(LANE / "manifest.current.json"))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("FAIL errors=0 fails=48", r.stdout)

    def test_rc_uso_2(self):
        self.assertEqual(self.run_cli().returncode, 2)

    def test_rc_io_2(self):
        self.assertEqual(
            self.run_cli(str(LANE / "nao-existe.json")).returncode, 2)


if __name__ == "__main__":
    unittest.main()
