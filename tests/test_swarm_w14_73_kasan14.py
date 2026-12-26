"""Testes lane w14-73-kasan14 KASAN/debug desenho, fail-closed.

NAO-FLASHABLE, HW=0, authorizes=false: so valida descritor em memoria
e CLI em fixture; nenhum teste flasheia/reboota/toca UFS.
"""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w14-73-kasan14"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


checker = _load("kasan14_checker", LANE / "kasan14_checker.py")
matriz = _load("kasan14_matriz", LANE / "kasan14_matriz.py")


class Kasan14Test(unittest.TestCase):
    def setUp(self):
        self.doc = matriz.build_doc()

    def assertFails(self, mutate):
        d = copy.deepcopy(self.doc)
        mutate(d)
        self.assertTrue(checker.check(d), "deveria reprovar (fail-closed)")

    def test_canonical_passes(self):
        self.assertEqual(checker.check(self.doc), [])

    def test_matriz_espelha_checker(self):
        self.assertEqual(matriz.FEATURES, checker.FEATURES)
        self.assertEqual(matriz.REQUIRED_PAIRS, checker.REQUIRED_PAIRS)
        self.assertEqual(len(matriz.FEATURES), 8)
        self.assertEqual(len(matriz.REQUIRED_PAIRS), 6)

    def test_presence_null_todas(self):
        for f in self.doc["features"]:
            self.assertIsNone(f["presence"])

    def test_presence_qualquer_valor_reprova(self):
        for bad in (True, False, "y", "m", "n", 0, 1, "", []):
            self.assertFails(
                lambda d, b=bad: d["features"][0].update(presence=b))

    def test_sem_relatorio_alegado(self):
        self.assertIs(self.doc["report"]["claim_report"], False)
        self.assertIsNone(self.doc["report"]["report_count"])
        self.assertIsNone(self.doc["report"]["last_report"])
        for bad in (0, 1, "0", False):
            self.assertFails(
                lambda d, b=bad: d["report"].update(report_count=b))
        self.assertFails(lambda d: d["report"].update(claim_report=True))
        self.assertFails(lambda d: d["report"].update(claim_report=0))
        self.assertFails(lambda d: d["features"][0].update(
            report_claimed=True))

    def test_custo_ram_null(self):
        ram = self.doc["ram_cost"]
        for k in ("shadow_bytes", "overhead_bytes", "overhead_percent"):
            self.assertIsNone(ram[k])
        for k in ("shadow_bytes", "overhead_bytes", "overhead_percent"):
            for bad in (0, 1, 12.5, "0"):
                self.assertFails(
                    lambda d, k=k, b=bad: d["ram_cost"].update({k: b}))
        self.assertFails(lambda d: d["ram_cost"].update(claim_ram_cost=True))
        self.assertFails(lambda d: d["features"][0].update(ram_cost_bytes=0))

    def test_dt_total_declarado_12(self):
        self.assertEqual(self.doc["ram_cost"]["dt_total_gib"], 12)
        for bad in (8, 16, "12", True, None, 12.0):
            self.assertFails(
                lambda d, b=bad: d["ram_cost"].update(dt_total_gib=b))

    def test_topo_nao_flashable(self):
        self.assertIs(self.doc["flashable"], False)
        self.assertIs(self.doc["authorizes"], False)
        self.assertEqual(self.doc["hw_evidence"], 0)
        for key, bad in (("flashable", True), ("flashable", "false"),
                         ("authorizes", True), ("authorizes", 0),
                         ("hw_evidence", 1), ("hw_evidence", False),
                         ("lane", "w14-73-mm14"), ("kernel", "6.6"),
                         ("soc", "MT6897"), ("verdict", "GO")):
            self.assertFails(lambda d, k=key, b=bad: d.update({k: b}))

    def test_chaves_exatas(self):
        self.assertFails(lambda d: d.update(extra=1))
        self.assertFails(lambda d: d.pop("report"))
        self.assertFails(lambda d: d["report"].update(extra=1))
        self.assertFails(lambda d: d["features"][0].pop("presence"))
        self.assertFails(lambda d: d["relations"][0].update(extra=1))
        self.assertTrue(checker.check(None))
        self.assertTrue(checker.check([]))
        self.assertTrue(checker.check({}))

    def test_features_exatas_e_config(self):
        self.assertFails(lambda d: d["features"].pop())
        self.assertFails(lambda d: d["features"].append(
            copy.deepcopy(d["features"][0])))
        self.assertFails(lambda d: d["features"][0].update(
            config="CONFIG_KASAN_SW_TAGS"))
        self.assertFails(lambda d: d["features"][0].update(name="kasan"))
        self.assertFails(lambda d: d["features"][0].update(status="enabled"))
        d = copy.deepcopy(self.doc)
        d["features"].reverse()
        self.assertEqual(checker.check(d), [])

    def test_relacoes_exatas(self):
        self.assertFails(lambda d: d["relations"].pop())
        self.assertFails(lambda d: d["relations"].append(
            {"from": "kfence", "to": "kasan-generic",
             "kind": "must-not-coenable"}))
        self.assertFails(lambda d: d["relations"].append(
            copy.deepcopy(d["relations"][0])))
        self.assertFails(lambda d: d["relations"][0].update(kind="compatible"))
        self.assertFails(lambda d: d["relations"][0].update(
            **{"from": d["relations"][0]["to"]}))
        d = copy.deepcopy(self.doc)
        for r in d["relations"]:
            r["from"], r["to"] = r["to"], r["from"]
        self.assertEqual(checker.check(d), [])

    def test_classify_pair(self):
        self.assertEqual(matriz.classify_pair("kasan-generic", "kcsan"),
                         "must-not-coenable")
        self.assertEqual(matriz.classify_pair("kfence", "kasan-generic"),
                         "unknown-not-claimed")
        self.assertEqual(matriz.classify_pair("ubsan", "lockdep"),
                         "unknown-not-claimed")

    def test_build_doc_copia_profunda(self):
        d = matriz.build_doc()
        d["features"][0]["presence"] = True
        self.assertIsNone(matriz.build_doc()["features"][0]["presence"])

    def test_fixtures_pass_fail(self):
        files = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(files), 12)
        for p in files:
            doc = json.loads(p.read_text(encoding="utf-8"))
            errs = checker.check(doc)
            if p.name.startswith("pass-"):
                self.assertEqual(errs, [], p.name)
            else:
                self.assertTrue(p.name.startswith("fail-"), p.name)
                self.assertTrue(errs, p.name)

    def test_cli_pass_fail_matriz(self):
        exe = [sys.executable, "-B", str(LANE / "kasan14_checker.py")]
        r = subprocess.run(exe + ["check", "--manifest",
                                  str(LANE / "fixtures/pass-minimo.json")],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("PASS-DESENHO-NAO-FLASHABLE", r.stdout)
        r = subprocess.run(
            exe + ["check", "--manifest",
                   str(LANE / "fixtures/fail-presence-true.json")],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 2)
        self.assertIn("FAIL NAO-FLASHABLE", r.stderr)
        r = subprocess.run(exe + ["matriz"], capture_output=True,
                           text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertIsNone(data["presence"])
        self.assertIsNone(data["ram_cost"])
        self.assertIs(data["authorizes"], False)

    def test_cli_ausente_e_json_invalido(self):
        exe = [sys.executable, "-B", str(LANE / "kasan14_checker.py")]
        r = subprocess.run(exe + ["check", "--manifest",
                                  str(LANE / "fixtures/nada.json")],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
