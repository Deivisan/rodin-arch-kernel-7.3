#!/usr/bin/env python3
"""Testes w8-73-import8: plano bijetivo/idempotente 7.3 (HW=0)."""
import copy
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = os.path.join(ROOT, "lab", "swarm", "w8-73-import8")
spec = importlib.util.spec_from_file_location(
    "import8_checker", os.path.join(LANE, "import8_checker.py"))
imp8 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(imp8)


def load(name):
    with open(os.path.join(LANE, name), encoding="utf-8") as fh:
        return json.load(fh)


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


class Import8Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example = load("evidence.example.json")
        cls.fixtures = load("fixtures.json")["fixtures"]
        cls.matriz = load("matriz.json")

    def variant(self, fn):
        ev = copy.deepcopy(self.example)
        fn(ev)
        return imp8.check(ev)

    def test_example_pass_nao_flashable(self):
        self.assertEqual(imp8.check(self.example), ("PASS", []))
        self.assertIs(self.example["flashable"], False)
        self.assertIs(self.example["authorizes"], False)
        self.assertEqual(self.example["hw_evidence"], 0)

    def test_conservacao_277(self):
        self.assertEqual(self.example["preserved_dirs"], 277)
        self.assertEqual(sum(self.example["waves"].values()), 277)
        self.assertGreaterEqual(self.example["waves"]["w8"], 1)

    def test_fixtures_all_and_negative_count(self):
        neg = [f for f in self.fixtures if f["expect"] == "BLOCK"]
        self.assertGreaterEqual(len(neg), 12)
        for fx in self.fixtures:
            self.assertEqual(imp8.check(fx["evidence"])[0], fx["expect"],
                             fx["name"])

    def test_generator_deterministic(self):
        names = ("fixtures.json", "matriz.json", "evidence.example.json")
        before = {n: open(os.path.join(LANE, n), "rb").read()
                  for n in names}
        subprocess.run([sys.executable,
                        os.path.join(LANE, "import8_gen_fixtures.py")],
                       check=True, capture_output=True,
                       env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        for n, blob in before.items():
            self.assertEqual(open(os.path.join(LANE, n), "rb").read(),
                             blob)

    def test_bijecao_duplicados_bloqueiam(self):
        for field in ("origem", "destino", "sha256"):
            verdict, bad = self.variant(
                lambda e, f=field: e["entries"][1].update(
                    **{f: e["entries"][0][f]}))
            self.assertEqual(verdict, "BLOCK", field)
            self.assertTrue(any("duplicad" in b for b in bad), bad)

    def test_idempotencia_skip_identico(self):
        # reimportar tudo ja presente identico = no-op valido
        def all_skip(e):
            for en in e["entries"]:
                en["acao"] = "skip_identico"
                en["destino_sha256"] = en["sha256"]
            e["totals"] = {"entradas": 4, "copiar": 0, "skip_identico": 4}
        self.assertEqual(self.variant(all_skip)[0], "PASS")

    def test_copiar_sobre_existente_bloqueia(self):
        for dsha in (self.example["entries"][0]["sha256"], sha("outro")):
            verdict, bad = self.variant(
                lambda e, d=dsha: e["entries"][0].update(
                    destino_sha256=d))
            self.assertEqual(verdict, "BLOCK")
            self.assertIn("entry[0]-copiar-sobre-existente", bad)

    def test_skip_divergente_ou_ausente_bloqueia(self):
        for dsha in (sha("outro"), None):
            self.assertEqual(self.variant(
                lambda e, d=dsha: e["entries"][3].update(
                    destino_sha256=d))[0], "BLOCK")

    def test_flags_estritas(self):
        for field, val in (("authorizes", True), ("authorizes", "false"),
                           ("authorizes", 0), ("flashable", True),
                           ("hw_evidence", 1), ("hw_evidence", True),
                           ("preserved_dirs", "277")):
            self.assertEqual(self.variant(
                lambda e, f=field, v=val: e.update(**{f: v}))[0],
                "BLOCK", (field, val))

    def test_waves_conservacao(self):
        for fn in (lambda e: e["waves"].update(w8=6),
                   lambda e: e["waves"].update(w7=-1, w8=23),
                   lambda e: e["waves"].update(w7=22, w8=0),
                   lambda e: e["waves"].pop("w8")):
            self.assertEqual(self.variant(fn)[0], "BLOCK")

    def test_paths_escape_e_fora_owns(self):
        for origem, destino in (("staging/../x.py", "tests/x.py"),
                                ("/abs/x.py", "tests/x.py"),
                                ("staging/x.py", "drivers/x.c"),
                                ("staging/x.py", "../tests/x.py")):
            self.assertEqual(self.variant(
                lambda e, o=origem, d=destino: e["entries"][0].update(
                    origem=o, destino=d))[0], "BLOCK", (origem, destino))

    def test_totals_e_chaves_exatas(self):
        self.assertEqual(self.variant(
            lambda e: e["totals"].update(copiar=2))[0], "BLOCK")
        self.assertEqual(self.variant(
            lambda e: e.update(extra=1))[0], "BLOCK")
        self.assertEqual(self.variant(
            lambda e: e["entries"][0].update(extra=1))[0], "BLOCK")
        self.assertEqual(self.variant(
            lambda e: e.pop("gate"))[0], "BLOCK")

    def test_token_execucao_bloqueia(self):
        cmd = "git " + "push origin main"
        self.assertEqual(self.variant(
            lambda e: e.update(method=cmd))[0], "BLOCK")
        home = "/" + "ho" + "me" + "/alguem/x"
        self.assertEqual(self.variant(
            lambda e: e.update(evidence=home))[0], "BLOCK")

    def test_acao_sobrescrever_bloqueia(self):
        self.assertEqual(self.variant(
            lambda e: e["entries"][0].update(acao="sobrescrever"))[0],
            "BLOCK")

    def test_cli_exit_codes(self):
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        ok = subprocess.run(
            [sys.executable, os.path.join(LANE, "import8_checker.py"),
             os.path.join(LANE, "evidence.example.json")],
            capture_output=True, text=True, env=env)
        self.assertEqual((ok.returncode, ok.stdout.strip()), (0, "PASS"))
        missing = subprocess.run(
            [sys.executable, os.path.join(LANE, "import8_checker.py"),
             os.path.join(LANE, "nao-existe.json")],
            capture_output=True, text=True, env=env)
        self.assertEqual(missing.returncode, 2)

    def test_matriz_teto_e_eixo(self):
        self.assertIs(self.matriz["authorizes"], False)
        self.assertEqual(self.matriz["preserved_dirs"], 277)
        self.assertGreaterEqual(self.matriz["fixtures_negativas"], 12)
        self.assertIn("PEDIR_REVISAO", self.matriz["teto"])


if __name__ == "__main__":
    unittest.main()
