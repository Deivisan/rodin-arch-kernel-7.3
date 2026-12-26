"""Testes w11-73-regmap11: desenho regmap cache/volatile (offline)."""
import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE_DIR = os.path.join(ROOT, "lab", "swarm", "w11-73-regmap11")
sys.path.insert(0, LANE_DIR)

import regmap11_checker as checker  # noqa: E402
import regmap11_model as model  # noqa: E402


def load(name):
    with open(os.path.join(LANE_DIR, name), encoding="utf-8") as fh:
        return model.load_strict(fh.read())


def fixture_names(prefix):
    return sorted(os.path.basename(p) for p in
                  glob.glob(os.path.join(LANE_DIR, "fixtures",
                                         prefix + "_*.json")))


class TestRegmap11(unittest.TestCase):
    def test_matriz_canonica_null_honesto(self):
        doc = load("matriz.json")
        self.assertIn("NAO_EXTRAIDO", checker.validate(doc))
        self.assertIsNone(doc["config"])
        self.assertIsNone(doc["registers"])
        self.assertIsNone(doc["expected"])
        self.assertIs(doc["authorizes"], False)
        self.assertEqual(doc["hw_executado"], 0)

    def test_pass_fixtures(self):
        names = fixture_names("pass")
        self.assertGreaterEqual(len(names), 3)
        for name in names:
            with self.subTest(name=name):
                self.assertIn("PASS", checker.validate(
                    load(os.path.join("fixtures", name))))

    def test_fail_fixtures_um_motivo_cada(self):
        names = fixture_names("fail")
        self.assertGreaterEqual(len(names), 12)
        for name in names:
            with self.subTest(name=name):
                with self.assertRaises(checker.Fail):
                    checker.validate(load(os.path.join("fixtures", name)))

    def test_sem_fixtures_orfas(self):
        on_disk = set(fixture_names("pass")) | set(fixture_names("fail"))
        self.assertEqual(len(on_disk), 33)

    def test_derivado_flat_exato(self):
        doc = load("fixtures/pass_desenho_flat.json")
        self.assertEqual(model.derive(doc["config"], doc["registers"]),
                         doc["expected"])
        self.assertEqual(doc["expected"]["cacheable_regs"], 29)
        self.assertEqual(doc["expected"]["flat_entries"], 32)

    def test_rbtree_sem_flat_entries(self):
        doc = load("fixtures/pass_desenho_rbtree.json")
        self.assertIsNone(doc["expected"]["flat_entries"])

    def test_cache_none_sem_volatile(self):
        doc = load("fixtures/pass_desenho_none.json")
        self.assertEqual(doc["expected"]["volatile_regs"], 0)
        doc["registers"]["precious"] = [{"min": 0x20, "max": 0x20}]
        with self.assertRaises(checker.Fail):
            checker.validate(doc)

    def test_mutacoes_fail_closed(self):
        base = load("fixtures/pass_desenho_flat.json")
        muts = [
            lambda d: d.update(authorizes=0),
            lambda d: d.update(flashable="false"),
            lambda d: d.update(hw_executado=-1),
            lambda d: d["config"].update(reg_bits=12),
            lambda d: d["config"].update(reg_stride=0),
            lambda d: d["config"].update(max_register=0x3f),
            lambda d: d["registers"].update(
                volatile=[{"min": 0x12, "max": 0x10}]),
            lambda d: d["expected"].update(flat_entries=None),
            lambda d: d["gates"].pop("ok_explicito_hw"),
            lambda d: d.update(estado="EXTRAIDO"),
        ]
        for i, mut in enumerate(muts):
            doc = copy.deepcopy(base)
            mut(doc)
            with self.subTest(mut=i):
                with self.assertRaises(checker.Fail):
                    checker.validate(doc)

    def test_json_estrito(self):
        for text in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":1.5}',
                     '{"a":Infinity}'):
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    model.load_strict(text)

    def test_volatile_subset_e_precious_disjunto(self):
        self.assertTrue(checker.subset(
            [{"min": 4, "max": 6}], [{"min": 0, "max": 10}]))
        self.assertFalse(checker.subset(
            [{"min": 4, "max": 12}], [{"min": 0, "max": 10}]))
        self.assertTrue(checker.overlaps(
            [{"min": 4, "max": 6}], [{"min": 6, "max": 8}]))
        self.assertFalse(checker.overlaps(
            [{"min": 4, "max": 6}], [{"min": 8, "max": 8}]))

    def test_count_regs_stride(self):
        self.assertEqual(model.count_regs(
            [{"min": 0, "max": 0x3e}], 2), 32)
        self.assertEqual(model.count_regs(
            [{"min": 0, "max": 0xe}, {"min": 0x14, "max": 0x3e}], 2), 30)

    def test_claims_e_gates_travados(self):
        doc = load("fixtures/pass_desenho_flat.json")
        for claim in doc["claims"]:
            mut = copy.deepcopy(doc)
            mut["claims"][claim] = True
            with self.subTest(claim=claim):
                with self.assertRaises(checker.Fail):
                    checker.validate(mut)

    def test_cli_exit_codes(self):
        script = os.path.join(LANE_DIR, "regmap11_checker.py")
        ok = subprocess.run([sys.executable, script,
                             os.path.join(LANE_DIR, "matriz.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0)
        bad = subprocess.run([sys.executable, script, os.path.join(
            LANE_DIR, "fixtures", "fail_cache_morto.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        io = subprocess.run([sys.executable, script, "/nonexistent.json"],
                            capture_output=True, text=True)
        self.assertEqual(io.returncode, 2)

    def test_matriz_igual_fixture_pass(self):
        self.assertEqual(load("matriz.json"),
                         load("fixtures/pass_nao_extraido.json"))
        with open(os.path.join(LANE_DIR, "matriz.json"),
                  encoding="utf-8") as fh:
            json.loads(fh.read())  # JSON comum tambem le


if __name__ == "__main__":
    unittest.main()
