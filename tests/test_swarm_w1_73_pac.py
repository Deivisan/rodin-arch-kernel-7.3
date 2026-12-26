#!/usr/bin/env python3
"""Testes w1-73-pac: checker pacman/Arch offline, NAO-FLASHABLE."""
import copy
import glob
import importlib.util
import json
import os
import subprocess
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAB = os.path.join(RAIZ, "lab", "swarm", "w1-73-pac")


def carregar(nome, arquivo):
    spec = importlib.util.spec_from_file_location(
        nome, os.path.join(LAB, arquivo))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


checker = carregar("w1_73_pac_checker", "w1_73_pac_checker.py")
gerador = carregar("w1_73_pac_gerador", "w1_73_pac_gerador.py")


class TestW173Pac(unittest.TestCase):
    def base(self):
        return gerador.base()

    def test_01_valido_pass_offline(self):
        rc, veredito, erros = checker.avaliar(self.base())
        self.assertEqual((rc, erros), (0, []))
        self.assertEqual(veredito, "PASS_OFFLINE_NAO_FLASHABLE")

    def test_02_todas_fixtures(self):
        arquivos = sorted(glob.glob(os.path.join(LAB, "fixtures",
                                                 "*.json")))
        self.assertGreaterEqual(len(arquivos), 40)
        for caminho in arquivos:
            with open(caminho, encoding="utf-8") as fh:
                fx = json.load(fh)
            rc, _, erros = checker.avaliar(fx["entrada"])
            self.assertEqual(rc, fx["esperado"]["rc"], fx["caso"])
            if fx["esperado"]["codigo"]:
                self.assertIn(fx["esperado"]["codigo"], erros,
                              fx["caso"])

    def test_03_gerador_delta0(self):
        r = subprocess.run([sys.executable, "-B",
                            os.path.join(LAB, "w1_73_pac_gerador.py"),
                            "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("delta0", r.stdout)

    def test_04_executar_recusado_rc2(self):
        for campo in ("executar", "authorizes_flash"):
            doc = self.base()
            doc[campo] = True
            self.assertEqual(checker.avaliar(doc)[0], 2, campo)

    def test_05_token_perigoso_em_qualquer_string(self):
        doc = self.base()
        doc["pacote"]["source"][1] = "config; pacman -Syu"
        rc, veredito, _ = checker.avaliar(doc)
        self.assertEqual((rc, veredito),
                         (2, "RECUSADO_NUNCA_EXECUTAR"))

    def test_06_chaves_estritas_todo_nivel(self):
        for caminho in ([], ["pacote"], ["srcinfo"], ["kernel"]):
            doc = self.base()
            alvo = doc
            for chave in caminho:
                alvo = alvo[chave]
            alvo["surpresa"] = 1
            self.assertEqual(checker.avaliar(doc)[0], 1, caminho)

    def test_07_bool_nao_e_int(self):
        doc = self.base()
        doc["pacote"]["pkgrel"] = True
        doc["srcinfo"]["pkgrel"] = True
        rc, _, erros = checker.avaliar(doc)
        self.assertEqual(rc, 1)
        self.assertIn("pkgrel", erros)

    def test_08_arch_exato_aarch64(self):
        for arch in (["any"], ["x86_64"], ["aarch64", "armv7h"], []):
            doc = self.base()
            doc["pacote"]["arch"] = doc["srcinfo"]["arch"] = arch
            self.assertEqual(checker.avaliar(doc)[0], 1, arch)

    def test_09_srcinfo_espelha_pkgbuild(self):
        doc = self.base()
        doc["srcinfo"]["pkgver"] = "7.3.9"
        rc, _, erros = checker.avaliar(doc)
        self.assertEqual(rc, 1)
        self.assertIn("srcinfo_diverge_pkgver", erros)

    def test_10_skip_nunca(self):
        doc = self.base()
        doc["pacote"]["sha256sums"] = ["SKIP", "SKIP"]
        self.assertIn("sha256sums", checker.avaliar(doc)[2])

    def test_11_git_source_exige_pin(self):
        doc = self.base()
        doc["pacote"]["source"][0] = (
            "git+https://example.invalid/linux.git#commit=" + "a" * 40)
        self.assertEqual(checker.avaliar(doc)[0], 0)
        doc["pacote"]["source"][0] = \
            "git+https://example.invalid/linux.git#branch=main"
        self.assertIn("source_git_sem_pin", checker.avaliar(doc)[2])

    def test_12_replaces_e_provides(self):
        doc = self.base()
        doc["pacote"]["replaces"] = ["linux"]
        self.assertIn("replaces_nao_vazio", checker.avaliar(doc)[2])
        doc = self.base()
        doc["pacote"]["provides"] = ["linux=7.2"]
        self.assertIn("provides_linux", checker.avaliar(doc)[2])

    def test_13_dtb_declarado_tem_artefato(self):
        doc = self.base()
        doc["artefatos"] = [a for a in doc["artefatos"]
                            if a["tipo"] != "dtb"]
        self.assertIn("dtb_sem_artefato", checker.avaliar(doc)[2])

    def test_14_modulos_dentro_do_modules_dir(self):
        doc = self.base()
        for a in doc["artefatos"]:
            if a["tipo"] == "modulos":
                a["path"] = "/usr/lib/modules/7.2-rodin/modules.dep"
        self.assertIn("modulos_fora_modules_dir",
                      checker.avaliar(doc)[2])

    def test_15_cli_fixture_valida_e_recusada(self):
        for nome, rc_esperado in (("01-valido.json", 0),
                                  ("02-executar-true.json", 2),
                                  ("23-sha-skip.json", 1)):
            r = subprocess.run(
                [sys.executable, "-B",
                 os.path.join(LAB, "w1_73_pac_checker.py"),
                 os.path.join(LAB, "fixtures", nome)],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, rc_esperado, nome)
            saida = json.loads(r.stdout)
            self.assertTrue(saida["nao_flashable"])
            self.assertEqual(saida["hw_percent"], 0)

    def test_16_cli_arquivo_inexistente_fail_closed(self):
        r = subprocess.run([sys.executable, "-B",
                            os.path.join(LAB, "w1_73_pac_checker.py"),
                            os.path.join(LAB, "nao-existe.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

    def test_17_doc_nao_objeto_e_lista(self):
        for doc in ([], "x", 7, None):
            self.assertEqual(checker.avaliar(doc)[0], 1)

    def test_18_mutacao_nao_vaza_entre_casos(self):
        doc = self.base()
        copia = copy.deepcopy(doc)
        checker.avaliar(doc)
        self.assertEqual(doc, copia)


if __name__ == "__main__":
    unittest.main(verbosity=2)
