#!/usr/bin/env python3
"""Testes offline w5-73-audio5: proveniencia/auditabilidade sem DL0/DL1."""
import copy
import importlib.util
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w5-73-audio5"
spec = importlib.util.spec_from_file_location(
    "audio5_checker", LANE / "audio5_checker.py")
ck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ck)
load = lambda n: json.loads((LANE / "fixtures" / n).read_text())  # noqa: E731
matriz = lambda: json.loads((LANE / "matriz.json").read_text())  # noqa: E731
FLAGS = ck.FLAGS


class W573Audio5(unittest.TestCase):
    def avaliar(self, p):
        r = ck.avaliar(p)
        for f in FLAGS:
            self.assertIs(r[f], False, f)
        return r

    def test_01_pass_teto_offline(self):
        r = self.avaliar(load("pass-proveniencia-offline.json"))
        self.assertEqual(
            r["veredito"],
            "PROVENIENCIA_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA")
        self.assertEqual(r["bloqueadores"], [])

    def test_02_fixtures_fail_bloqueiam_minimo_12(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            r = self.avaliar(json.loads(f.read_text()))
            self.assertTrue(r["bloqueadores"], f.name)
            self.assertEqual(r["veredito"], "BLOQUEADO_AUDIO5_SEM_DL0_DL1",
                             f.name)

    def test_03_matriz_integra_sem_dl0_dl1(self):
        m = matriz()
        self.assertEqual((m["lane"], m["kernel"], m["hw"]),
                         ("w5-73-audio5", "7.3", 0))
        self.assertIs(m["flashable"], False)
        self.assertIs(m["executar"], False)
        self.assertIs(m["authorizes"], False)
        self.assertEqual(set(m["proibidos_sempre"]), ck.PROIBIDOS)
        self.assertIn("DL1", m["proibidos_sempre"])
        ids = [d["id"] for d in m["dimensoes"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 12)
        for d in m["dimensoes"]:
            self.assertIn(d["estado"], ("quarentena", "desenho"), d["id"])
            self.assertEqual(d["acoes_permitidas"], [], d["id"])
            for campo in ("criterio_offline", "gate", "evidencia",
                          "lacuna", "risco"):
                self.assertTrue(d[campo].strip(), (d["id"], campo))

    def test_04_dl1_e_dl0_quarentena_critica(self):
        q = {d["id"]: d for d in matriz()["dimensoes"]
             if d["estado"] == "quarentena"}
        for i in ("dl1-quarentena-critica", "dl0-fs19xx-registro-critico",
                  "licenca-blob-firmware",
                  "assinatura-integridade-firmware",
                  "redacao-logs-privacidade"):
            self.assertIn(i, q)
        self.assertEqual(q["dl1-quarentena-critica"]["risco"], "critico")
        self.assertEqual(q["dl0-fs19xx-registro-critico"]["risco"],
                         "critico")

    def test_05_eixo_novo_proveniencia(self):
        ids = {d["id"] for d in matriz()["dimensoes"]}
        for i in ("fonte-primaria-dt-driver", "hash-versao-artefatos",
                  "divergencia-vendor-upstream",
                  "rastreio-patch-evidencia", "sbom-dependencias-audio",
                  "registro-decisao-adr", "expiracao-evidencia-snapshot",
                  "conflito-fonte-contradicao",
                  "reproducao-offline-deterministica"):
            self.assertIn(i, ids)

    def test_06_tipos_estritos_bool(self):
        for valor in (0, 1, "false", "true", None, []):
            p = load("pass-proveniencia-offline.json")
            p["executar"] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], repr(valor))
            p = load("pass-proveniencia-offline.json")
            p["dl1_autorizado"] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], repr(valor))

    def test_07_vazio_e_tipos_errados_fail_closed(self):
        for p in ({}, None, [], "DL1", 0, {"dimensoes": "DL1"},
                  {"executar": 0, "authorizes": 0}):
            self.assertTrue(self.avaliar(copy.deepcopy(p))["bloqueadores"],
                            repr(p))

    def test_08_promocao_dl1_bloqueia(self):
        p = load("pass-proveniencia-offline.json")
        p["dimensoes"][0]["estado"] = "desenho"
        self.assertTrue(any(x.startswith("estado_diverge_matriz")
                            for x in self.avaliar(p)["bloqueadores"]))

    def test_09_risco_e_gate_dl1_presos(self):
        p = load("pass-proveniencia-offline.json")
        p["dimensoes"][0]["risco"] = "baixo"
        self.assertTrue(any(x.startswith("risco_diverge_matriz")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-proveniencia-offline.json")
        p["dimensoes"][0]["gate"] = "G2_CRITERIO_DECLARADO"
        self.assertTrue(any(x.startswith("gate_diverge_matriz")
                            for x in self.avaliar(p)["bloqueadores"]))

    def test_10_proibidos_exatos_com_dl1(self):
        for mut in (lambda p: p["proibidos"].remove("DL1"),
                    lambda p: p["proibidos"].append("DL1"),
                    lambda p: p["proibidos"].append("tudo-liberado")):
            p = load("pass-proveniencia-offline.json")
            mut(p)
            self.assertTrue(any(x.startswith("proibidos_nao_exatos")
                                for x in self.avaliar(p)["bloqueadores"]))

    def test_11_lacuna_e_campo_extra_bloqueiam(self):
        p = load("pass-proveniencia-offline.json")
        p["dimensoes"][0]["lacuna"] = ""
        self.assertTrue(any(x.startswith("sem_lacuna")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-proveniencia-offline.json")
        p["dimensoes"][3]["resumo_hex"] = "abc"
        self.assertTrue(any(x.startswith("chaves_dimensao_invalidas")
                            for x in self.avaliar(p)["bloqueadores"]))

    def test_12_contrabando_bloqueia_sem_falso_positivo(self):
        for trecho in (" conferir com TÍNYMIX depois",
                       " via a.play disfarcado", " via snd_pcm_open",
                       " via bluetoothctl"):
            p = load("pass-proveniencia-offline.json")
            p["dimensoes"][8]["evidencia"] += trecho
            self.assertTrue(any(x.startswith("token_execucao")
                                for x in self.avaliar(p)["bloqueadores"]),
                            trecho)
        # Palavras vizinhas nao concatenam: pass segue limpo.
        self.assertEqual(
            self.avaliar(load("pass-proveniencia-offline.json"))
            ["bloqueadores"], [])

    def test_13_sem_ip_nem_caminho_pessoal(self):
        proibido = "/" + "home" + "/"
        padrao_ip = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
        arquivos = [LANE / "audio5_checker.py", LANE / "matriz.json",
                    LANE / "README.md", LANE / "run.sh",
                    ROOT / "docs/swarm/w5-73-audio5.md",
                    Path(__file__)]
        arquivos += sorted((LANE / "fixtures").glob("*.json"))
        for a in arquivos:
            texto = a.read_text()
            self.assertNotIn(proibido, texto, str(a))
            self.assertIsNone(padrao_ip.search(texto), str(a))

    def test_14_cli_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "audio5_checker.py"),
             str(LANE / "fixtures/pass-proveniencia-offline.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(
            [sys.executable, str(LANE / "audio5_checker.py"),
             str(LANE / "fixtures/fail-dl1-autorizado.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        missing = subprocess.run(
            [sys.executable, str(LANE / "audio5_checker.py"),
             str(LANE / "fixtures/nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2, missing.stdout + missing.stderr)


if __name__ == "__main__":
    unittest.main()
