"""Testes w10-73-nvmem10 (unittest): falha/fallback nvmem fail-closed.

NAO-FLASHABLE, HW=0, authorizes=false; zero leitura/escrita NVRAM.
"""
import copy
import json
import pathlib
import subprocess
import sys
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
LANE = RAIZ / "lab/swarm/w10-73-nvmem10"
sys.path.insert(0, str(LANE))
from nvmem10_model import validar_plano  # noqa: E402

FIX = LANE / "fixtures"


def _p(nome):
    return json.loads((FIX / f"{nome}.json").read_text())


def _tem(nome, prefixo):
    return any(e.startswith(prefixo) for e in validar_plano(_p(nome)))


class TestFixtures(unittest.TestCase):
    def test_fixtures_conformes(self):
        for f in sorted(FIX.glob("*.json")):
            erros = validar_plano(json.loads(f.read_text()))
            self.assertEqual(not erros, f.name.startswith("pass_"),
                             (f.name, erros))

    def test_contagem_minima_negativos(self):
        nomes = [f.name for f in FIX.glob("*.json")]
        self.assertGreaterEqual(sum(n.startswith("fail_") for n in nomes), 12)
        self.assertGreaterEqual(sum(n.startswith("pass_") for n in nomes), 3)

    def test_meta_nos_pass(self):
        for f in FIX.glob("pass_*.json"):
            p = json.loads(f.read_text())
            self.assertEqual(p["meta"], {"nao_flashable": True,
                                         "hw_percent": 0,
                                         "authorizes": False})
            self.assertEqual(p["nvram_mode"], "none")
            self.assertIsNone(p["presenca"])
            self.assertIsNone(p["compatible"])
            self.assertIsNone(p["provider"])


class TestTravas(unittest.TestCase):
    def test_meta_e_nvram(self):
        self.assertTrue(_tem("fail_authorizes", "meta_invalida"))
        self.assertTrue(_tem("fail_hw_nao_zero", "meta_invalida"))
        self.assertTrue(_tem("fail_flashable", "meta_invalida"))
        self.assertTrue(_tem("fail_nvram_metadata_only", "nvram_mode_nao_none"))

    def test_inventados(self):
        self.assertTrue(_tem("fail_presenca_true", "presenca_nao_null"))
        self.assertTrue(_tem("fail_compatible_inventado",
                             "compatible_nao_null"))

    def test_fallback_que_inventa(self):
        self.assertTrue(_tem("fail_default_identidade", "acao_proibida"))
        self.assertTrue(_tem("fail_random_mac", "acao_proibida"))
        self.assertTrue(_tem("fail_zero_fill_calibracao", "acao_proibida"))
        self.assertTrue(_tem("fail_fallback_critico",
                             "fallback_critico_proibido"))
        self.assertTrue(_tem("fail_fallback_persiste", "fallback_persiste"))
        self.assertTrue(_tem("fail_fallback_gera_identidade",
                             "fallback_gera_identidade"))

    def test_rebaixamento_e_defer(self):
        self.assertTrue(_tem("fail_criticidade_rebaixada",
                             "criticidade_rebaixada"))
        self.assertTrue(_tem("fail_defer_continua", "on_defer_nao_defer_probe"))

    def test_retry(self):
        self.assertTrue(_tem("fail_retry_corrupt", "retry_only_on_invalido"))
        self.assertTrue(_tem("fail_retries_excesso", "retries_fora_0_3"))
        self.assertTrue(_tem("fail_backoff_zero_com_retry",
                             "backoff_fora_10_5000"))
        self.assertTrue(_tem("fail_max_retries_menor_soma",
                             "max_retries_total_menor_que_soma"))
        self.assertTrue(_tem("fail_bool_como_int", "retries_fora_0_3"))

    def test_escrita_e_conteudo(self):
        self.assertTrue(_tem("fail_repair_write", "consumidor_flag"))
        self.assertTrue(_tem("fail_auto_repair", "politica_flag"))
        self.assertTrue(_tem("fail_write_back", "politica_flag"))
        self.assertTrue(_tem("fail_log_conteudo", "politica_flag"))
        self.assertTrue(_tem("fail_conteudo_escondido",
                             "chave_conteudo_proibida"))

    def test_estrutura(self):
        self.assertTrue(_tem("fail_id_duplicado", "consumidor_id_duplicado"))
        self.assertTrue(_tem("fail_include_sem_decisoes",
                             "relatorio_include_invalido"))
        self.assertTrue(_tem("fail_chave_desconhecida", "topo_chaves_invalidas"))
        self.assertTrue(_tem("fail_identidade_sem_halt_global",
                             "identidade_exige_halt"))

    def test_mutacoes_negativas_em_memoria(self):
        base = _p("pass_identidade_calibracao_opcional")
        mutacoes = [
            lambda p: p.update(synthetic=False),
            lambda p: p.update(kernel="6.6"),
            lambda p: p.update(consumidores=p["consumidores"][2:]),
            lambda p: p["consumidores"][0].update(cell_kind="imei_cell"),
            lambda p: p["consumidores"][0].update(usa_default=True),
            lambda p: p["consumidores"][0].update(zero_fill=True),
            lambda p: p["consumidores"][2].update(
                on_missing="continue_with_default"),
            lambda p: p["politica"].update(log_metadado=False),
            lambda p: p["relatorio"].update(include_identidade=True),
            lambda p: p["consumidores"][1].update(retry_only_on=[]),
            lambda p: p["consumidores"][0].update(retries=1),
            lambda p: p.update(consumidores="wifi_mac"),
        ]
        self.assertGreaterEqual(len(mutacoes), 12)
        for i, fn in enumerate(mutacoes):
            p = copy.deepcopy(base)
            fn(p)
            self.assertTrue(validar_plano(p), f"mutacao {i} passou")

    def test_tipos_lixo_fail_closed(self):
        for lixo in (None, [], "x", 0, True):
            self.assertTrue(validar_plano(lixo))


class TestCLI(unittest.TestCase):
    def _cli(self, *args):
        return subprocess.run(
            [sys.executable, str(LANE / "nvmem10_check.py"), *args],
            capture_output=True, text=True)

    def test_cli_pass_fail_ilegivel(self):
        ok = self._cli(str(FIX / "pass_identidade_calibracao_opcional.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        bad = self._cli(str(FIX / "fail_random_mac.json"))
        self.assertEqual(bad.returncode, 1)
        self.assertEqual(self._cli("/nonexistent/x.json").returncode, 2)
        self.assertEqual(self._cli().returncode, 2)


if __name__ == "__main__":
    unittest.main()
