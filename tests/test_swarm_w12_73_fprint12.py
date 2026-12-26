"""Testes da lane w12-73-fprint12 (desenho Goodix SPI+TEE, BLOCKED)."""
import copy
import json
import os
import subprocess
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE_DIR = os.path.join(RAIZ, "lab", "swarm", "w12-73-fprint12")
FIXTURES = os.path.join(LANE_DIR, "fixtures")
sys.path.insert(0, LANE_DIR)

from fprint12_check import validar  # noqa: E402
from fprint12_io import ErroFormato, carregar, carregar_texto  # noqa: E402


def _fixture(nome):
    return carregar(os.path.join(FIXTURES, nome + ".json"))


def _base():
    return _fixture("pass-desenho-sintetico")


class TestMatrizEFixures(unittest.TestCase):
    def test_matriz_canonica_nulo_honesto(self):
        doc = carregar(os.path.join(LANE_DIR, "matriz.json"))
        self.assertEqual(validar(doc), [])
        self.assertEqual(doc["estado"], "NAO_EXTRAIDO")
        self.assertIs(doc["authorizes"], False)
        self.assertEqual(doc["hw_executado"], 0)
        self.assertEqual(doc["verdict"], "BLOCKED")

    def test_todas_pass_passam(self):
        nomes = [n for n in os.listdir(FIXTURES) if n.startswith("pass-")]
        self.assertGreaterEqual(len(nomes), 4)
        for nome in sorted(nomes):
            with self.subTest(nome=nome):
                self.assertEqual(validar(carregar(os.path.join(FIXTURES, nome))), [])

    def test_todas_fail_falham(self):
        nomes = [n for n in os.listdir(FIXTURES) if n.startswith("fail-")]
        self.assertGreaterEqual(len(nomes), 12)
        for nome in sorted(nomes):
            with self.subTest(nome=nome):
                self.assertTrue(validar(carregar(os.path.join(FIXTURES, nome))))

    def test_contagem_e_orfas(self):
        nomes = os.listdir(FIXTURES)
        self.assertTrue(all(n.endswith(".json") for n in nomes))
        self.assertTrue(all(n.startswith(("pass-", "fail-")) for n in nomes))
        self.assertGreaterEqual(len(nomes), 24)

    def test_uma_linha_por_fixture(self):
        for nome in os.listdir(FIXTURES):
            with open(os.path.join(FIXTURES, nome), encoding="utf-8") as fh:
                self.assertEqual(len(fh.read().strip().splitlines()), 1, nome)


class TestCli(unittest.TestCase):
    def _cli(self, *args):
        return subprocess.run(
            [sys.executable, os.path.join(LANE_DIR, "fprint12_check.py"), *args],
            capture_output=True, text=True)

    def test_cli_pass_exit0(self):
        r = self._cli(os.path.join(FIXTURES, "pass-desenho-sintetico.json"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("BLOCKED", r.stdout)

    def test_cli_fail_exit1(self):
        r = self._cli(os.path.join(FIXTURES, "fail-cadastro-autorizado.json"))
        self.assertEqual(r.returncode, 1)
        self.assertIn("autorizado", r.stdout)

    def test_cli_uso_e_io_exit2(self):
        self.assertEqual(self._cli().returncode, 2)
        self.assertEqual(self._cli("/nao/existe.json").returncode, 2)


class TestMutacoesFailClosed(unittest.TestCase):
    def _motivos(self, fn):
        doc = _base()
        fn(doc)
        return validar(doc)

    def test_travas_do_topo(self):
        for fn in (lambda d: d.update(authorizes=0),
                   lambda d: d.update(authorizes="false"),
                   lambda d: d.update(flashable=1),
                   lambda d: d.update(hw_executado=False),
                   lambda d: d["gates"].update(qemu="PASS")):
            self.assertTrue(self._motivos(fn))

    def test_cadastro_nunca_autorizado(self):
        for chave, valor in (("autorizado", True),
                             ("requer_ok_explicito", False),
                             ("ok_explicito_registrado", True),
                             ("desenho_apenas", False),
                             ("comando_na_abi", True)):
            motivos = self._motivos(
                lambda d, c=chave, v=valor: d["cadastro_gate"].update({c: v}))
            self.assertTrue(any("cadastro_gate" in m for m in motivos), chave)

    def test_matriz_de_confianca(self):
        casos = [
            ("kernel_spi", "decisao_autenticacao", True),
            ("userspace_hal", "acessa_spi", True),
            ("userspace_hal", "armazenamento_biometrico", True),
            ("tee_ta", "gerencia_gate_cadastro", True),
            ("policy_service", "acessa_tee", True),
            ("tee_ta", "decisao_autenticacao", False),
        ]
        for camada, chave, valor in casos:
            motivos = self._motivos(
                lambda d, c=camada, k=chave, v=valor:
                d["camadas"][c].update({k: v}))
            self.assertTrue(motivos, (camada, chave))

    def test_fronteiras_sem_claro(self):
        for fronteira in ("kernel_userspace", "userspace_tee", "spi_fisico"):
            motivos = self._motivos(
                lambda d, f=fronteira: d["fronteiras"][f].update(payload_claro=True))
            self.assertTrue(motivos, fronteira)

    def test_abi_sem_comando_de_cadastro(self):
        motivos = self._motivos(
            lambda d: d["abi"]["comandos"].append("cadastrar_dedo"))
        self.assertTrue(any("comandos" in m for m in motivos))

    def test_atualizacao_ta_e_kill_switch(self):
        for fn in (lambda d: d["atualizacao_ta"].update(downgrade_permitido=True),
                   lambda d: d["atualizacao_ta"].update(versao_minima_segura=99),
                   lambda d: d["kill_switch"].update(desliga_sessao_tee=False),
                   lambda d: d["auditoria"].update(registra_biometria=True)):
            self.assertTrue(self._motivos(fn))

    def test_cruzados(self):
        motivos = self._motivos(
            lambda d: d["cadastro_gate"].update(timeout_ok_ms=5000))
        self.assertTrue(any("cruzado" in m for m in motivos))
        def payload(d):
            d["fronteiras"]["kernel_userspace"]["max_payload_bytes"] = 4096
            d["abi"]["timeout_operacao_ms"] = 500
        motivos = self._motivos(payload)
        self.assertTrue(any("cruzado" in m for m in motivos))

    def test_proibidos_em_memoria(self):
        for valor in ("tem" + "plate", "en" + "roll", "/" + "dev" + "/x",
                      "10.0.0.1", "base" + "64"):
            motivos = self._motivos(lambda d, v=valor: d.update(familia=v))
            self.assertTrue(any("proibido" in m for m in motivos), valor)

    def test_tipos_estritos(self):
        for fn in (lambda d: d["abi"].update(versao_major=1.0),
                   lambda d: d["abi"].update(versao_major="1"),
                   lambda d: d["cadastro_gate"].update(max_dedos=True),
                   lambda d: d["cadastro_gate"].update(max_dedos=-1),
                   lambda d: d.update(extra=None)):
            self.assertTrue(self._motivos(fn))

    def test_proveniencia(self):
        for fonte in ("binding", "datasheet", "hw73"):
            motivos = self._motivos(
                lambda d, f=fonte: d["proveniencia"].update(fonte=f))
            self.assertTrue(motivos, fonte)


class TestJsonEstrito(unittest.TestCase):
    def test_chave_duplicada(self):
        with self.assertRaises(ErroFormato):
            carregar_texto('{"a": 1, "a": 2}')

    def test_constantes_proibidas(self):
        for texto in ('{"a": NaN}', '{"a": Infinity}'):
            with self.assertRaises(ErroFormato):
                carregar_texto(texto)

    def test_documento_nao_objeto(self):
        self.assertTrue(validar([1, 2]))
        self.assertTrue(validar("x"))
        self.assertTrue(validar(None))


if __name__ == "__main__":
    unittest.main()
