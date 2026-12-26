#!/usr/bin/env python3
"""Testes offline w1-73-import: inventario staging 7.3, checker fail-closed."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-import"
spec = importlib.util.spec_from_file_location("check_import", LANE / "check_import.py")
ck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ck)
load = lambda n: json.loads((LANE / "fixtures" / n).read_text())  # noqa: E731
FLAGS = ("flashable", "executar", "authorizes", "push_autorizado",
         "merge_autorizado", "importar_agora_autorizado",
         "flash_reboot_ufs_autorizado")


class W173Import(unittest.TestCase):
    def avaliar(self, p):
        r = ck.avaliar(p)
        for f in FLAGS:
            self.assertIs(r[f], False, f)
        return r

    def test_pass_teto_offline(self):
        r = self.avaliar(load("pass-inventario-offline.json"))
        self.assertEqual(
            r["veredito"],
            "INVENTARIO_OFFLINE_COMPLETO_PEDIR_REVISAO_IMPORT_PROIBIDO")
        self.assertEqual(r["bloqueadores"], [])

    def test_fixtures_fail_bloqueiam_minimo_12(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            r = self.avaliar(json.loads(f.read_text()))
            self.assertTrue(r["bloqueadores"], f.name)
            self.assertEqual(r["veredito"], "BLOQUEADO_IMPORT_SEM_REVISAO", f.name)

    def test_inventario_integro_sem_colisao(self):
        inv = json.loads((LANE / "inventario.json").read_text())
        for f in ("flashable", "executar", "authorizes"):
            self.assertIs(inv[f], False, f)
        self.assertEqual(inv["contagem_no_dispatch"], 277)
        self.assertEqual(inv["colisoes_destino"], 0)
        destinos = [f["path"] for l in inv["lanes"] for f in l["files"]]
        self.assertEqual(len(destinos), inv["total_arquivos"])
        self.assertEqual(len(set(destinos)), len(destinos))
        self.assertEqual(inv["total_lanes"], len(inv["lanes"]))
        self.assertEqual(sum(l["arquivos"] for l in inv["lanes"]),
                         inv["total_arquivos"])
        ids = [l["id"] for l in inv["lanes"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertNotIn("w1-import", ids)
        for l in inv["lanes"]:
            self.assertIn(l["estado"], ("pronta", "incompleta", "vazia"), l["id"])
            self.assertEqual(l["arquivos"], len(l["files"]), l["id"])
            self.assertEqual(sum(l["categorias"].values()), l["arquivos"], l["id"])
            if l["estado"] == "pronta":
                self.assertTrue(all(l["categorias"][c] for c in
                                    ("lab", "docs", "tests")), l["id"])
            for f in l["files"]:
                self.assertEqual(len(f["sha256"]), 64, f["path"])
                self.assertFalse(f["path"].startswith(("/", "../")), f["path"])

    def test_total_velho_277_bloqueia(self):
        p = load("pass-inventario-offline.json")
        if p["total_arquivos"] != 277:
            p["total_arquivos"] = 277
            r = self.avaliar(p)
            self.assertTrue(any(x.startswith("total_arquivos_diverge_snapshot")
                                for x in r["bloqueadores"]))

    def test_tipos_estritos_bool(self):
        for valor in (0, 1, "false", "true", None, []):
            p = load("pass-inventario-offline.json")
            p["push_autorizado"] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], repr(valor))

    def test_vazio_e_tipos_errados_fail_closed(self):
        for p in ({}, None, [], "push", 0,
                  {"lanes": "todas"}, {"executar": 0, "authorizes": 0}):
            self.assertTrue(self.avaliar(copy.deepcopy(p))["bloqueadores"],
                            repr(p))

    def test_promocao_e_contrabando_bloqueiam(self):
        p = load("pass-inventario-offline.json")
        alvo = next(l for l in p["lanes"] if l["estado"] != "pronta")
        alvo["estado"] = "pronta"
        self.assertTrue(any(x.startswith("estado_diverge_snapshot")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-inventario-offline.json")
        p["lanes"][0]["evidencia"] += " depois git push"
        self.assertTrue(any(x.startswith("token_execucao")
                            for x in self.avaliar(p)["bloqueadores"]))

    def test_cli_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "check_import.py"),
             str(LANE / "fixtures/pass-inventario-offline.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(
            [sys.executable, str(LANE / "check_import.py"),
             str(LANE / "fixtures/fail-push-autorizado.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        missing = subprocess.run(
            [sys.executable, str(LANE / "check_import.py"),
             str(LANE / "fixtures/nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2, missing.stdout + missing.stderr)


if __name__ == "__main__":
    unittest.main()
