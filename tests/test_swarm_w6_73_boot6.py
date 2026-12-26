"""Testes w6-73-boot6: mapa de memoria/orcamento de regioes, fail-closed."""
import copy
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w6-73-boot6"
sys.path.insert(0, str(LANE))
import boot6_catalog  # noqa: E402
import boot6_checker  # noqa: E402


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


def codes(m):
    return {e.split()[0] for e in boot6_checker.check(m)[0]}


class TestManifests(unittest.TestCase):
    def test_current_fail_honesto_46(self):
        errors, fails = boot6_checker.check(load("manifest.current.json"))
        self.assertEqual(errors, [])
        self.assertEqual(len(fails), 46)  # 23 criterios + 23 bloqueios
        self.assertEqual(sum(f.startswith("F_CRITERION_OPEN") for f in fails), 23)
        self.assertEqual(sum(f.startswith("F_BLOCKER_PRESENT") for f in fails), 23)

    def test_example_pass_sintetico(self):
        m = load("manifest.example.json")
        self.assertEqual(boot6_checker.check(m), ([], []))
        self.assertTrue(m["synthetic"])
        self.assertIn("SYNTHETIC_NOT_AUTHORIZATION", m["note"])

    def test_invariantes_nos_dois(self):
        for name in ("manifest.current.json", "manifest.example.json"):
            m = load(name)
            self.assertIs(m["flashable"], False, name)
            self.assertIs(m["authorizes"], False, name)
            self.assertIs(m["stop_before_flash"], True, name)
            self.assertEqual(m["hw_proof"], 0, name)
            self.assertEqual(m["prior_layers"], boot6_catalog.PRIOR_LAYERS, name)
            self.assertEqual(m["chain_order"],
                             ["R1", "R2", "R3", "R4", "R5", "R0"], name)

    def test_current_nenhuma_regiao_mapeada(self):
        m = load("manifest.current.json")
        self.assertTrue(all(not r["mapped"] and r["offset_kib"] == 0
                            and r["size_kib"] == 0 and r["align_kib"] == 0
                            and r["writable_pre_kernel"] is False
                            for r in m["region_registry"]))
        self.assertEqual(m["region_totals"],
                         {"mapped_count": 0, "total_kib": 0, "span_kib": 0})

    def test_example_geometria_e_totais(self):
        m = load("manifest.example.json")
        self.assertEqual([r["id"] for r in m["region_registry"]],
                         boot6_catalog.REGION_IDS)
        self.assertTrue(all(r["mapped"] for r in m["region_registry"]))
        self.assertEqual(m["region_totals"],
                         boot6_checker.region_totals(m["region_registry"]))
        self.assertEqual(m["region_totals"]["mapped_count"], 8)
        self.assertEqual(m["region_totals"]["total_kib"], 260096)
        self.assertEqual(m["region_totals"]["span_kib"], 267264)
        offsets = [r["offset_kib"] for r in m["region_registry"]]
        self.assertEqual(offsets, sorted(offsets))

    def test_overlap_e_erro(self):
        m = load("manifest.example.json")
        m["region_registry"][2]["offset_kib"] = 4096  # dtb dentro do lk
        self.assertIn("E_REGION_OVERLAP", codes(m))

    def test_guard_gap_e_erro(self):
        m = load("manifest.example.json")
        m["region_registry"][2]["offset_kib"] = 10240  # encosta no lk
        self.assertIn("E_REGION_GUARD", codes(m))
        self.assertNotIn("E_REGION_OVERLAP", codes(m))

    def test_totais_recomputados_denunciam_troca(self):
        m = load("manifest.example.json")
        m["region_registry"][3]["size_kib"] = 32768  # sem atualizar totais
        self.assertIn("E_REGION_TOTALS", codes(m))

    def test_reservada_writable_e_erro(self):
        m = load("manifest.example.json")
        m["region_registry"][6]["writable_pre_kernel"] = True  # ramoops
        self.assertIn("E_REGION_WRITABLE", codes(m))

    def test_cascata_r1_aberto_derruba_todos(self):
        m = load("manifest.example.json")
        r1 = next(g for g in m["gates"] if g["id"] == "R1")
        r1["criteria"][0]["satisfied"] = False
        r1["criteria"][0]["evidence_ids"] = []
        r1["claimed"] = "fail"
        errors, _ = boot6_checker.check(m)
        mism = {e.split()[1].split(":")[0] for e in errors
                if e.startswith("E_CLAIMED_MISMATCH")}
        self.assertEqual(mism, {"R2", "R3", "R4", "R5", "R0"})

    def test_sem_evidencia_reutilizada_no_example(self):
        m = load("manifest.example.json")
        ids = [eid for g in m["gates"] for c in g["criteria"]
               for eid in c["evidence_ids"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 24)  # 23 criterios, no-overlap x2

    def test_nao_dict_e_erro(self):
        errors, fails = boot6_checker.check(["nao", "dict"])
        self.assertEqual([e.split()[0] for e in errors], ["E_TYPE"])
        self.assertEqual(fails, [])

    def test_modulos_prefixados(self):
        nomes = sorted(p.name for p in LANE.glob("*.py"))
        self.assertEqual(nomes, ["boot6_catalog.py", "boot6_checker.py"])


class TestFixtures(unittest.TestCase):
    def test_fixtures_negativas(self):
        files = sorted((LANE / "fixtures").glob("neg-*.json"))
        self.assertGreaterEqual(len(files), 12)
        for f in files:
            with self.subTest(fixture=f.name):
                delta = json.loads(f.read_text(encoding="utf-8"))
                m = apply_delta(load(delta["base"]), delta)
                self.assertIn(delta["expect"], codes(m),
                              f"{f.name}: {boot6_checker.check(m)[0]}")


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(LANE / "boot6_checker.py"), *args],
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
