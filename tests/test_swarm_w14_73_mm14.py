"""Testes lane w14-73-mm14: desenho MM CMA/ION-dmaheap (offline)."""
import copy
import glob
import importlib.util
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab/swarm/w14-73-mm14")


def load_mod(name):
    spec = importlib.util.spec_from_file_location(
        name, os.path.join(LANE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


checker = load_mod("mm14_checker")
matriz = load_mod("mm14_matriz")


def fixture(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


class TestMm14(unittest.TestCase):
    def base(self):
        return matriz.build_doc()

    def test_fixtures_pass(self):
        paths = glob.glob(os.path.join(LANE, "fixtures/pass-*.json"))
        self.assertGreaterEqual(len(paths), 3)
        for path in paths:
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(checker.check(json.load(fh)), [], path)

    def test_fixtures_fail_ao_menos_12(self):
        paths = glob.glob(os.path.join(LANE, "fixtures/fail-*.json"))
        self.assertGreaterEqual(len(paths), 12)
        for path in paths:
            with open(path, encoding="utf-8") as fh:
                self.assertTrue(checker.check(json.load(fh)), path)

    def test_matriz_json_igual_build_doc_e_passa(self):
        with open(os.path.join(LANE, "matriz.json"), encoding="utf-8") as fh:
            doc = json.load(fh)
        self.assertEqual(doc, self.base())
        self.assertEqual(checker.check(doc), [])

    def test_matriz_espelho_checker(self):
        self.assertEqual(matriz.ALLOWED, checker.ALLOWED)
        self.assertEqual(matriz.classify("cma", "dmaheap-cma", "backs"),
                         "allowed")
        self.assertEqual(matriz.classify("ion-legacy", "dmaheap-cma",
                                         "backs"), "denied")
        self.assertEqual(matriz.classify("heap", "cma", "backs"), "denied")

    def test_page_size_null_obrigatorio(self):
        for val in (4096, 16384, "4096", 0, False):
            doc = self.base(); doc["page_size_bytes"] = val
            self.assertTrue(checker.check(doc), val)
        doc = self.base(); doc["page_size_source"] = "sintetico"
        self.assertTrue(checker.check(doc))

    def test_sem_memoria_livre_ou_medida(self):
        for key in ("free_bytes", "measured_bytes", "available_bytes"):
            doc = self.base(); doc["memory"][key] = 1
            self.assertTrue(checker.check(doc), key)
        for key in ("claim_free", "claim_measured"):
            doc = self.base(); doc["memory"][key] = True
            self.assertTrue(checker.check(doc), key)

    def test_dt_total_12_estrito(self):
        for val in ("12", 12.0, True, 8, -12, None):
            doc = self.base(); doc["memory"]["dt_total_gib"] = val
            self.assertTrue(checker.check(doc), val)

    def test_envelope_fail_closed(self):
        for key, val in (("flashable", True), ("flashable", "false"),
                         ("authorizes", 1), ("hw_evidence", False),
                         ("hw_evidence", -1), ("lane", "w9-73-zram9"),
                         ("kernel", "6.6"), ("verdict", "GO")):
            doc = self.base(); doc[key] = val
            self.assertTrue(checker.check(doc), (key, val))

    def test_vazio_e_nao_objeto(self):
        for doc in ({}, [], None, "false", 0):
            self.assertTrue(checker.check(doc), doc)

    def test_chaves_exatas_todos_niveis(self):
        doc = self.base(); doc["extra"] = 1
        self.assertTrue(checker.check(doc))
        doc = self.base(); del doc["memory"]["free_bytes"]
        self.assertTrue(checker.check(doc))
        doc = self.base(); doc["regions"][0]["extra"] = 1
        self.assertTrue(checker.check(doc))
        doc = self.base(); doc["relations"][0]["extra"] = 1
        self.assertTrue(checker.check(doc))

    def test_tamanho_pool_null(self):
        doc = self.base(); doc["regions"][0]["size_bytes"] = 4096
        self.assertTrue(checker.check(doc))
        doc = self.base(); doc["regions"][0]["source"] = "sintetico"
        self.assertTrue(checker.check(doc))

    def test_backs_exclusivo_1_para_1(self):
        doc = self.base(); doc["relations"][0]["exclusive"] = False
        self.assertTrue(checker.check(doc))
        self.assertTrue(checker.check(
            fixture("fail-pool-dupla-contagem.json")))

    def test_backed_by_coerente_com_relacao(self):
        doc = self.base(); doc["regions"][4]["backed_by"] = "heap_system"
        self.assertTrue(checker.check(doc))
        doc = self.base(); doc["relations"] = [
            r for r in doc["relations"] if r["kind"] != "backs"]
        self.assertTrue(checker.check(doc))

    def test_ion_so_migra(self):
        self.assertTrue(checker.check(fixture("fail-ion-sem-migracao.json")))
        self.assertTrue(checker.check(fixture("fail-ion-backa-heap.json")))
        self.assertTrue(checker.check(fixture("fail-shares-pool-ion.json")))
        doc = self.base(); doc["regions"][2]["status"] = "designed"
        self.assertTrue(checker.check(doc))

    def test_must_not_overlap_cobertura(self):
        self.assertTrue(checker.check(
            fixture("fail-sem-must-not-overlap.json")))
        doc = fixture("pass-dois-pools.json")
        doc["relations"] = [r for r in doc["relations"] if not (
            r["kind"] == "must-not-overlap"
            and {r["from"], r["to"]} == {"pool_cma_camera",
                                         "pool_cma_display"})]
        self.assertTrue(checker.check(doc))

    def test_contiguidade_por_kind(self):
        doc = self.base(); doc["regions"][3]["contiguous"] = True
        self.assertTrue(checker.check(doc))
        doc = self.base(); doc["regions"][0]["contiguous"] = False
        self.assertTrue(checker.check(doc))
        doc = self.base(); doc["regions"][4]["contiguous"] = 1
        self.assertTrue(checker.check(doc))

    def test_zram_fora_de_escopo(self):
        doc = self.base(); doc["zram_scope"] = "in-scope"
        self.assertTrue(checker.check(doc))
        self.assertTrue(checker.check(fixture("fail-regiao-zram.json")))

    def test_build_doc_copia_profunda(self):
        doc = self.base(); doc["regions"][0]["name"] = "mutado"
        self.assertEqual(self.base()["regions"][0]["name"],
                         "pool_cma_camera")

    def test_cli_rc(self):
        script = os.path.join(LANE, "mm14_checker.py")
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
        ok = subprocess.run(
            [sys.executable, script,
             os.path.join(LANE, "fixtures/pass-minimo.json")],
            capture_output=True, text=True, env=env)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(
            [sys.executable, script,
             os.path.join(LANE, "fixtures/fail-page-size-4096.json")],
            capture_output=True, text=True, env=env)
        self.assertEqual(bad.returncode, 1)
        uso = subprocess.run([sys.executable, script],
                             capture_output=True, text=True, env=env)
        self.assertEqual(uso.returncode, 2)
        ausente = subprocess.run(
            [sys.executable, script, os.path.join(LANE, "nada.json")],
            capture_output=True, text=True, env=env)
        self.assertNotEqual(ausente.returncode, 0)


if __name__ == "__main__":
    unittest.main()
