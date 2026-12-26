#!/usr/bin/env python3
"""Testes offline w6-73-audio6: modelo formal estados-transicoes-invariantes sem DL0/DL1."""
import copy
import importlib.util
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w6-73-audio6"
spec = importlib.util.spec_from_file_location(
    "audio6_checker", LANE / "audio6_checker.py")
ck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ck)
load = lambda n: json.loads((LANE / "fixtures" / n).read_text())  # noqa: E731
matriz = lambda: json.loads((LANE / "matriz.json").read_text())  # noqa: E731
FLAGS = ck.FLAGS


class W673Audio6(unittest.TestCase):
    def avaliar(self, p):
        r = ck.avaliar(p)
        for f in FLAGS:
            self.assertIs(r[f], False, f)
        return r

    def test_01_pass_teto_offline(self):
        r = self.avaliar(load("pass-modelo-formal-offline.json"))
        self.assertEqual(
            r["veredito"],
            "MODELO_FORMAL_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA")
        self.assertEqual(r["bloqueadores"], [])

    def test_02_fixtures_fail_bloqueiam_minimo_12(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            r = self.avaliar(json.loads(f.read_text()))
            self.assertTrue(r["bloqueadores"], f.name)
            self.assertEqual(r["veredito"], "BLOQUEADO_AUDIO6_SEM_DL0_DL1",
                             f.name)

    def test_03_matriz_integra_sem_dl0_dl1(self):
        m = matriz()
        self.assertEqual((m["lane"], m["kernel"], m["hw"]),
                         ("w6-73-audio6", "7.3", 0))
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
        for i in ("dl1-estado-proibido-absorvente",
                  "dl0-fs19xx-estado-proibido-absorvente",
                  "abstracao-dsp-firmware-caixa-preta"):
            self.assertIn(i, q)
        self.assertEqual(q["dl1-estado-proibido-absorvente"]["risco"], "critico")
        self.assertEqual(q["dl0-fs19xx-estado-proibido-absorvente"]["risco"],
                         "critico")

    def test_05_eixo_novo_modelo_formal(self):
        ids = {d["id"] for d in matriz()["dimensoes"]}
        for i in ("estados-card-ciclo-vida",
                  "transicoes-stream-ciclo-vida",
                  "invariante-dapm-energia",
                  "invariante-exclusao-mutua-fe-be",
                  "alcancabilidade-estados-mortos",
                  "deadlock-livelock-fairness", "composicao-fe-be-codec",
                  "refinamento-66-para-73",
                  "contraexemplo-minimo-reproduzivel",
                  "nao-determinismo-ambiente", "tempo-simbolico-timeout",
                  "estado-erro-fail-closed", "seguranca-vs-vivacidade"):
            self.assertIn(i, ids)

    def test_06_tipos_estritos_bool(self):
        for valor in (0, 1, "false", "true", None, []):
            p = load("pass-modelo-formal-offline.json")
            p["executar"] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], repr(valor))
            p = load("pass-modelo-formal-offline.json")
            p["dl1_autorizado"] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], repr(valor))

    def test_07_vazio_e_tipos_errados_fail_closed(self):
        for p in ({}, None, [], "DL1", 0, {"dimensoes": "DL1"},
                  {"executar": 0, "authorizes": 0}):
            self.assertTrue(self.avaliar(copy.deepcopy(p))["bloqueadores"],
                            repr(p))

    def test_08_promocao_dl1_bloqueia(self):
        p = load("pass-modelo-formal-offline.json")
        p["dimensoes"][1]["estado"] = "desenho"
        self.assertTrue(any(x.startswith("estado_diverge_matriz")
                            for x in self.avaliar(p)["bloqueadores"]))

    def test_09_risco_e_gate_dl1_presos(self):
        p = load("pass-modelo-formal-offline.json")
        p["dimensoes"][1]["risco"] = "baixo"
        self.assertTrue(any(x.startswith("risco_diverge_matriz")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-modelo-formal-offline.json")
        p["dimensoes"][1]["gate"] = "G2_CRITERIO_DECLARADO"
        self.assertTrue(any(x.startswith("gate_diverge_matriz")
                            for x in self.avaliar(p)["bloqueadores"]))

    def test_10_proibidos_exatos_com_dl1(self):
        for mut in (lambda p: p["proibidos"].remove("DL1"),
                    lambda p: p["proibidos"].append("DL1"),
                    lambda p: p["proibidos"].append("tudo-liberado")):
            p = load("pass-modelo-formal-offline.json")
            mut(p)
            self.assertTrue(any(x.startswith("proibidos_nao_exatos")
                                for x in self.avaliar(p)["bloqueadores"]))

    def test_11_lacuna_e_campo_extra_bloqueiam(self):
        p = load("pass-modelo-formal-offline.json")
        p["dimensoes"][1]["lacuna"] = ""
        self.assertTrue(any(x.startswith("sem_lacuna")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-modelo-formal-offline.json")
        p["dimensoes"][3]["timeout_ms"] = 100
        self.assertTrue(any(x.startswith("chaves_dimensao_invalidas")
                            for x in self.avaliar(p)["bloqueadores"]))

    def test_12_contrabando_bloqueia_sem_falso_positivo(self):
        for trecho in (" conferir com TÍNYMIX depois",
                       " via a.play disfarcado", " via snd_pcm_open",
                       " via bluetoothctl"):
            p = load("pass-modelo-formal-offline.json")
            p["dimensoes"][8]["evidencia"] += trecho
            self.assertTrue(any(x.startswith("token_execucao")
                                for x in self.avaliar(p)["bloqueadores"]),
                            trecho)
        # Palavras vizinhas nao concatenam: pass segue limpo.
        self.assertEqual(
            self.avaliar(load("pass-modelo-formal-offline.json"))
            ["bloqueadores"], [])

    def test_13_sem_ip_nem_caminho_pessoal(self):
        proibido = "/" + "home" + "/"
        padrao_ip = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
        arquivos = [LANE / "audio6_checker.py", LANE / "matriz.json",
                    LANE / "README.md", LANE / "run.sh",
                    ROOT / "docs/swarm/w6-73-audio6.md",
                    Path(__file__)]
        arquivos += sorted((LANE / "fixtures").glob("*.json"))
        for a in arquivos:
            texto = a.read_text()
            self.assertNotIn(proibido, texto, str(a))
            self.assertIsNone(padrao_ip.search(texto), str(a))

    def test_14_cli_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "audio6_checker.py"),
             str(LANE / "fixtures/pass-modelo-formal-offline.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(
            [sys.executable, str(LANE / "audio6_checker.py"),
             str(LANE / "fixtures/fail-dl1-autorizado.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        missing = subprocess.run(
            [sys.executable, str(LANE / "audio6_checker.py"),
             str(LANE / "fixtures/nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2, missing.stdout + missing.stderr)

    def test_15_textos_distintos_e_flags_formais(self):
        p = load("pass-modelo-formal-offline.json")
        p["dimensoes"][2]["evidencia"] = p["dimensoes"][2]["criterio_offline"]
        self.assertTrue(any(x.startswith("textos_nao_distintos")
                            for x in self.avaliar(p)["bloqueadores"]))
        for f in ("forjar_contraexemplo_autorizado",
                  "afrouxar_invariante_autorizado",
                  "promover_estado_proibido_autorizado",
                  "assumir_transicao_sem_fonte_autorizado"):
            p = load("pass-modelo-formal-offline.json")
            p[f] = True
            self.assertTrue(self.avaliar(p)["bloqueadores"], f)
        for proibido in ("forjar-contraexemplo", "afrouxar-invariante",
                         "promover-estado-proibido",
                         "assumir-transicao-sem-fonte"):
            self.assertIn(proibido, ck.PROIBIDOS)

    def test_16_matriz_integra_e_authorizes_false(self):
        self.assertTrue(ck._matriz_integra())
        m = matriz()
        self.assertIs(m["authorizes"], False)
        self.assertEqual(len(m["dimensoes"]), 16)
        r = self.avaliar(load("pass-modelo-formal-offline.json"))
        self.assertIs(r["authorizes"], False)
        self.assertIs(r["executar"], False)
        self.assertIs(r["flashable"], False)
        self.assertIs(r["dl1_autorizado"], False)
        self.assertIs(r["dl0_autorizado"], False)


if __name__ == "__main__":
    unittest.main()
