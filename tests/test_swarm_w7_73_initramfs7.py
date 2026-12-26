#!/usr/bin/env python3
"""Testes w7-73-initramfs7: conteudo/reprodutibilidade/superficie do
initramfs 7.3 rodin (NAO-FLASHABLE, HW=0, authorizes=false)."""
import copy
import glob
import json
import os
import re
import subprocess
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = os.path.join(RAIZ, "lab", "swarm", "w7-73-initramfs7")
sys.path.insert(0, LANE)
import initramfs7_checker as checker  # noqa: E402
import initramfs7_gen_fixtures as gen  # noqa: E402


def carregar(nome):
    with open(os.path.join(LANE, "fixtures", nome), encoding="utf-8") as fh:
        return json.load(fh)


class TestInitramfs7(unittest.TestCase):
    def test_01_manifest_honesto_desconhecido_passa(self):
        with open(os.path.join(LANE, "manifest.json"), encoding="utf-8") as fh:
            m = json.load(fh)
        self.assertEqual(checker.check(m), "desconhecido")
        self.assertIsNone(m["entradas"])
        self.assertTrue(all(g["estado"] == "blocked" for g in m["gates"]))

    def test_02_valido_sintetico_passa(self):
        self.assertEqual(checker.check(carregar("01-valido-sintetico.json")),
                         "declarado")

    def test_03_todas_negativas_reprovam_com_rc(self):
        negativas = sorted(glob.glob(os.path.join(LANE, "fixtures", "*.json")))
        negativas = [f for f in negativas if "01-valido" not in f]
        self.assertGreaterEqual(len(negativas), 12)
        for caminho in negativas:
            nome = os.path.basename(caminho)
            with open(caminho, encoding="utf-8") as fh:
                m = json.load(fh)
            with self.assertRaises(checker.Falha, msg=nome) as ctx:
                checker.check(m)
            esperado = 2 if nome.startswith("recusa-") else 1
            self.assertEqual(ctx.exception.rc, esperado, nome)

    def test_04_gerador_delta0(self):
        r = subprocess.run(
            [sys.executable, "-B",
             os.path.join(LANE, "initramfs7_gen_fixtures.py"), "--check"],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_05_cli_rc0_rc1_rc2(self):
        def cli(nome):
            return subprocess.run(
                [sys.executable, "-B",
                 os.path.join(LANE, "initramfs7_checker.py"),
                 os.path.join(LANE, "fixtures", nome)],
                capture_output=True, text=True).returncode
        self.assertEqual(cli("01-valido-sintetico.json"), 0)
        self.assertEqual(cli("fail-setuid.json"), 1)
        self.assertEqual(cli("recusa-authorizes-true.json"), 2)

    def test_06_ip_e_home_reprovam_sem_literal_no_repo(self):
        m = gen.base_valida()
        m["firmware"][0]["nome"] = "usr/lib/firmware/" + "192" + ".168.0.1.img"
        with self.assertRaises(checker.Falha):
            checker.check(m)
        m = gen.base_valida()
        m["firmware"][0]["nome"] = "/" + "ho" + "me" + "/x.img"
        with self.assertRaises(checker.Falha):
            checker.check(m)

    def test_07_sem_ip_nem_home_nos_arquivos_da_lane(self):
        ip = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
        home = "/" + "ho" + "me" + "/"
        for caminho in glob.glob(os.path.join(LANE, "**", "*"), recursive=True) + [os.path.join(RAIZ, "docs/swarm/w7-73-initramfs7.md"), __file__]:
            if not os.path.isfile(caminho):
                continue
            with open(caminho, encoding="utf-8", errors="ignore") as fh:
                texto = fh.read()
            self.assertIsNone(ip.search(texto), caminho)
            self.assertNotIn(home, texto, caminho)

    def test_08_authorizes_sempre_false(self):
        for caminho in glob.glob(os.path.join(LANE, "**", "*.json"),
                                 recursive=True):
            with open(caminho, encoding="utf-8") as fh:
                m = json.load(fh)
            if "recusa-authorizes" not in caminho:
                self.assertIs(m["authorizes"], False, caminho)
            if os.path.basename(caminho) in (
                    "manifest.json", "01-valido-sintetico.json"):
                self.assertIs(m["nao_flashable"], True, caminho)
                self.assertEqual(m["hw_percent"], 0, caminho)
                self.assertIs(m["executes_hardware"], False, caminho)

    def test_09_entradas_ordenadas_e_pais_presentes(self):
        m = carregar("01-valido-sintetico.json")
        paths = [e["path"] for e in m["entradas"]]
        self.assertEqual(paths, sorted(paths))
        self.assertIn("init", paths)

    def test_10_modulo_fora_do_prefixo_reprova(self):
        m = gen.base_valida()
        for e in m["entradas"]:
            if e["path"].endswith(".ko"):
                e["path"] = "usr/lib/modules/6.6.166-rodin/ufs-mediatek.ko"
        m["entradas"].sort(key=lambda e: e["path"])
        with self.assertRaises(checker.Falha):
            checker.check(m)

    def test_11_cmdline_embutido_com_sha_passa(self):
        m = gen.base_valida()
        m["cmdline_embutido"] = True
        m["cmdline_sha256"] = gen.sha("cmdline")
        self.assertEqual(checker.check(m), "declarado")

    def test_12_desconhecido_com_qualquer_afirmacao_reprova(self):
        for bloco in ("reprodutibilidade", "superficie", "orcamento",
                      "modulos"):
            m = gen.manifest_honesto()
            chave = next(iter(m[bloco]))
            m[bloco][chave] = False
            with self.assertRaises(checker.Falha, msg=bloco):
                checker.check(m)

    def test_13_g4_nunca_passa(self):
        m = copy.deepcopy(gen.base_valida())
        m["gates"][-1]["estado"] = "pass-offline"
        with self.assertRaises(checker.Falha) as ctx:
            checker.check(m)
        self.assertEqual(ctx.exception.rc, 1)

    def test_14_doc_declara_nao_flashable_e_eixo_novo(self):
        with open(os.path.join(RAIZ, "docs", "swarm",
                               "w7-73-initramfs7.md"), encoding="utf-8") as fh:
            doc = fh.read()
        for trecho in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "w1-73-initramfs", "w1-73-archpkg"):
            self.assertIn(trecho, doc)

    def test_15_modulos_prefixo_unico(self):
        nomes = [n for n in os.listdir(LANE) if n.endswith(".py")]
        self.assertTrue(nomes)
        self.assertTrue(all(n.startswith("initramfs7_") for n in nomes),
                        nomes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
