"""Testes lane w7-73-fprint7: sessao TEE fingerprint fail-closed (7.3)."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LAB = RAIZ / "lab" / "swarm" / "w7-73-fprint7"
sys.path.insert(0, str(LAB))

import fprint7_check as check  # noqa: E402
from fprint7_io import carregar  # noqa: E402
from fprint7_regras import Falha  # noqa: E402

FIXTURES = LAB / "fixtures"
PASS = sorted(FIXTURES.glob("pass_*.json"))
FAIL = sorted(FIXTURES.glob("fail_*.json"))


def ler(p):
    return carregar(p.read_text(encoding="utf-8"))


def base():
    return ler(FIXTURES / "pass_sessao_sintetica.json")


class TestFprint7(unittest.TestCase):
    def test_matriz_canonica_null_honesto(self):
        doc = ler(LAB / "matriz.json")
        check.validar(doc)
        self.assertEqual(doc["sessao"]["estado"], "NAO_EXTRAIDO")
        self.assertIs(doc["authorizes"], False)
        self.assertIs(doc["flashable"], False)
        self.assertEqual(doc["hw_executado"], 0)
        self.assertTrue(all(v == "NAO-RODADO" for v in doc["gates"].values()))

    def test_fixtures_pass(self):
        self.assertGreaterEqual(len(PASS), 3)
        for p in PASS:
            with self.subTest(p=p.name):
                check.validar(ler(p))

    def test_fixtures_fail_todas(self):
        self.assertGreaterEqual(len(FAIL), 12)
        for p in FAIL:
            with self.subTest(p=p.name):
                with self.assertRaises(Falha):
                    check.validar(ler(p))

    def test_sem_fixture_orfa_e_uma_linha(self):
        nomes = {p.name for p in FIXTURES.glob("*.json")}
        self.assertEqual(nomes, {p.name for p in PASS + FAIL})
        for p in PASS + FAIL:
            self.assertEqual(len(p.read_text(encoding="utf-8").splitlines()), 1)

    def test_cli_exit_codes(self):
        exe = [sys.executable, str(LAB / "fprint7_check.py")]
        ok = subprocess.run(exe + [str(LAB / "matriz.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        mau = subprocess.run(exe + [str(FAIL[0])],
                             capture_output=True, text=True)
        self.assertEqual(mau.returncode, 1)
        sem = subprocess.run(exe, capture_output=True, text=True)
        self.assertEqual(sem.returncode, 2)

    def test_cadastro_nunca_autorizado(self):
        for campo, valor in (("autorizado", True),
                             ("requer_ok_explicito", False),
                             ("estado_na_maquina", True)):
            doc = base()
            doc["sessao"]["cadastro"][campo] = valor
            with self.subTest(campo=campo), self.assertRaises(Falha):
                check.validar(doc)

    def test_maquina_sem_atalho(self):
        doc = base()
        doc["sessao"]["maquina"]["transicoes"].append(["bloqueado", "sessao_aberta"])
        with self.assertRaises(Falha):
            check.validar(doc)
        doc = base()
        doc["sessao"]["maquina"]["estados"].remove("bloqueado")
        with self.assertRaises(Falha):
            check.validar(doc)

    def test_canal_tee_fechado(self):
        for campo, valor in (("requerido", False), ("sessao_unica", False),
                             ("payload_claro", True),
                             ("ta_estado", "NAO_EXTRAIDO")):
            doc = base()
            doc["sessao"]["canal_tee"][campo] = valor
            with self.subTest(campo=campo), self.assertRaises(Falha):
                check.validar(doc)

    def test_anti_replay(self):
        for campo, valor in (("nonce_bits", 32), ("nonce_monotonico", False),
                             ("reuso", "aceitar"), ("janela", -1)):
            doc = base()
            doc["sessao"]["anti_replay"][campo] = valor
            with self.subTest(campo=campo), self.assertRaises(Falha):
                check.validar(doc)

    def test_lockout_backoff_cabe_e_persiste(self):
        doc = base()
        doc["sessao"]["lockout"]["max_ms"] = doc["sessao"]["lockout"]["base_ms"]
        with self.assertRaises(Falha):
            check.validar(doc)
        doc = base()
        doc["sessao"]["lockout"]["persiste_reboot"] = False
        with self.assertRaises(Falha):
            check.validar(doc)

    def test_quadro_spi_cruzamentos(self):
        doc = base()
        doc["sessao"]["quadro_spi"]["max_fragmentos"] = 16
        doc["sessao"]["quadro_spi"]["max_payload_bytes"] = 4096
        with self.assertRaises(Falha):
            check.validar(doc)
        doc = base()
        doc["sessao"]["timeouts"]["spi_transfer_ms"] = 10
        doc["sessao"]["quadro_spi"]["max_payload_bytes"] = 1024
        with self.assertRaises(Falha):
            check.validar(doc)

    def test_timeouts_ordem_e_lockout(self):
        doc = base()
        doc["sessao"]["lockout"]["base_ms"] = 4000
        with self.assertRaises(Falha):  # operacao (5000) > base do lockout
            check.validar(doc)

    def test_travas_topo_sem_excecao(self):
        for campo, valor in (("authorizes", 0), ("authorizes", "false"),
                             ("flashable", "false"), ("hw_executado", False),
                             ("verdict", "BLOCKED ")):
            doc = base()
            doc[campo] = valor
            with self.subTest(campo=campo, valor=valor), self.assertRaises(Falha):
                check.validar(doc)

    def test_conteudo_proibido_em_memoria(self):
        # Tokens montados em runtime: nenhum dado proibido no delta.
        for token in ("en" + "roll", "temp" + "late", "10" + ".0.0.1",
                      "/" + "home" + "/x"):
            doc = base()
            doc["sessao"]["familia"] = token
            with self.subTest(token=token), self.assertRaises(Falha):
                check.validar(doc)

    def test_json_estrito(self):
        with self.assertRaises(Falha):
            carregar('{"a": 1, "a": 2}')
        with self.assertRaises(Falha):
            carregar('{"a": NaN}')
        with self.assertRaises(Falha):
            carregar('{"a": }')

    def test_proveniencia(self):
        doc = base()
        doc["proveniencia"] = {"fonte": "datasheet",
                               "metodo": "extracao_overlay",
                               "sha256": "a" * 64}
        with self.assertRaises(Falha):
            check.validar(doc)
        doc = base()
        doc["sessao"] = copy.deepcopy(ler(LAB / "matriz.json")["sessao"])
        with self.assertRaises(Falha):  # null honesto sem proveniencia
            check.validar(doc)

    def test_modulos_prefixados(self):
        modulos = sorted(p.name for p in LAB.glob("*.py"))
        self.assertTrue(modulos)
        self.assertTrue(all(m.startswith("fprint7_") for m in modulos))


if __name__ == "__main__":
    unittest.main()
