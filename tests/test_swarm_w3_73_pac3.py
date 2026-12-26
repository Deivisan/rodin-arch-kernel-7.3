#!/usr/bin/env python3
"""Testes da lane w3-73-pac3 (offline, NAO-FLASHABLE, HW=0%)."""
import glob
import json
import os
import subprocess
import sys
import tempfile
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAB = os.path.join(RAIZ, "lab", "swarm", "w3-73-pac3")
CHECKER = os.path.join(LAB, "w3_73_pac3_checker.py")
GERADOR = os.path.join(LAB, "w3_73_pac3_gerador.py")


def rodar(*args):
    return subprocess.run([sys.executable, "-B", *args],
                          capture_output=True, text=True, timeout=60)


class TestPac3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixtures = sorted(glob.glob(os.path.join(LAB, "fixtures", "*.json")))

    def test_pelo_menos_12_fixtures(self):
        self.assertGreaterEqual(len(self.fixtures), 12)

    def test_todas_fixtures_rc_e_codigo(self):
        for caminho in self.fixtures:
            with open(caminho, encoding="utf-8") as fh:
                doc = json.load(fh)
            r = rodar(CHECKER, caminho)
            self.assertEqual(r.returncode, doc["esperado"]["rc"],
                             f"{caminho}: {r.stdout} {r.stderr}")
            if doc["esperado"]["codigo"]:
                self.assertIn(doc["esperado"]["codigo"], r.stdout, caminho)
            self.assertTrue("NAO-FLASHABLE" in r.stdout
                            or "NAO_FLASHABLE" in r.stdout, caminho)

    def test_valida_passa(self):
        r = rodar(CHECKER, os.path.join(LAB, "fixtures", "01-valido.json"))
        self.assertEqual(r.returncode, 0)
        self.assertIn("PASS_OFFLINE_NAO_FLASHABLE", r.stdout)

    def test_recusas_rc2(self):
        recusas = []
        for f in self.fixtures:
            with open(f, encoding="utf-8") as fh:
                if json.load(fh)["esperado"]["rc"] == 2:
                    recusas.append(f)
        self.assertGreaterEqual(len(recusas), 5)
        for caminho in recusas:
            r = rodar(CHECKER, caminho)
            self.assertEqual(r.returncode, 2, caminho)
            self.assertIn("RECUSADO_NUNCA_EXECUTAR", r.stdout)

    def test_gerador_delta0(self):
        r = rodar(GERADOR, "--check")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("delta=0", r.stdout)

    def test_json_malformado_fail_closed(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as fh:
            fh.write("{nao-json")
            caminho = fh.name
        try:
            r = rodar(CHECKER, caminho)
            self.assertEqual(r.returncode, 1)
            self.assertIn("FAIL_CLOSED", r.stdout)
        finally:
            os.unlink(caminho)

    def test_arquivo_ausente_fail_closed(self):
        r = rodar(CHECKER, os.path.join(LAB, "fixtures", "nao-existe.json"))
        self.assertEqual(r.returncode, 1)

    def test_sem_argumento_rc2(self):
        r = rodar(CHECKER)
        self.assertEqual(r.returncode, 2)

    def test_entrada_crua_sem_wrapper(self):
        with open(os.path.join(LAB, "fixtures", "01-valido.json"),
                  encoding="utf-8") as fh:
            entrada = json.load(fh)["entrada"]
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as fh:
            json.dump(entrada, fh)
            caminho = fh.name
        try:
            self.assertEqual(rodar(CHECKER, caminho).returncode, 0)
        finally:
            os.unlink(caminho)

    def test_downgrade_declarado_valido(self):
        # Downgrade dentro do 7.3 com cache presente deve passar:
        # prova que a regra e consistencia tipo x versao, nao banimento.
        with open(os.path.join(LAB, "fixtures", "01-valido.json"),
                  encoding="utf-8") as fh:
            e = json.load(fh)["entrada"]
        e["transacao"]["tipo"] = "downgrade-declarado"
        for alvo in e["transacao"]["alvos"]:
            alvo["versao_atual"] = "7.3.2-1"
        e["kernel_guard"]["versao_rodando"] = "7.3.2-1"
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as fh:
            json.dump(e, fh)
            caminho = fh.name
        try:
            r = rodar(CHECKER, caminho)
            self.assertEqual(r.returncode, 0, r.stdout)
        finally:
            os.unlink(caminho)

    def test_epoch_vence_pkgver(self):
        with open(os.path.join(LAB, "fixtures", "01-valido.json"),
                  encoding="utf-8") as fh:
            e = json.load(fh)["entrada"]
        # epoch 1 com pkgver menor ainda e upgrade (vercmp do pacman)
        for alvo in e["transacao"]["alvos"]:
            alvo["versao_alvo"] = "1:7.3.0-1"
        e["kernel_guard"]["versao_alvo"] = "1:7.3.0-1"
        with tempfile.NamedTemporaryFile("w", suffix=".json",
                                         delete=False) as fh:
            json.dump(e, fh)
            caminho = fh.name
        try:
            r = rodar(CHECKER, caminho)
            self.assertEqual(r.returncode, 0, r.stdout)
        finally:
            os.unlink(caminho)

    def test_checker_nao_executa_pacman(self):
        with open(CHECKER, encoding="utf-8") as fh:
            fonte = fh.read()
        for proibido in ("subprocess", "os.system", "os.exec", "Popen"):
            self.assertNotIn(proibido, fonte)

    def test_doc_e_readme_nao_flashable(self):
        for caminho in (os.path.join(LAB, "README.md"),
                        os.path.join(RAIZ, "docs", "swarm",
                                     "w3-73-pac3.md")):
            with open(caminho, encoding="utf-8") as fh:
                self.assertIn("NAO-FLASHABLE", fh.read(), caminho)


if __name__ == "__main__":
    unittest.main(verbosity=2)
