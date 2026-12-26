"""Testes w8-73-vpu8: eixo temporal sessao/buffer/fence/recuperacao."""
import copy
import importlib.util
import json
import pathlib
import re
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w8-73-vpu8"
sys.path.insert(0, str(LANE))
import vpu8_check as chk  # noqa: E402
import vpu8_model as m  # noqa: E402

INV = json.loads((LANE / "inventario.json").read_text(encoding="utf-8"))


def mut(fn):
    d = copy.deepcopy(INV)
    fn(d)
    return d


class TestTopo(unittest.TestCase):
    def test_inventario_passa_bloqueado(self):
        cob = chk.valida(copy.deepcopy(INV))
        self.assertEqual(cob["total_perguntas"], 75)

    def test_travas_topo(self):
        self.assertIs(INV["flashable"], False)
        self.assertIs(INV["authorizes"], False)
        self.assertEqual(INV["hw_percent"], 0)
        self.assertEqual(INV["verdict"], "BLOCKED")

    def test_authorizes_string_reprova(self):
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d.update(authorizes="false")))

    def test_hw_bool_reprova(self):
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d.update(hw_percent=False)))

    def test_chave_extra_reprova(self):
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d.update(extra=1)))


class TestSessao(unittest.TestCase):
    def test_estados_canonicos_nao_provados(self):
        self.assertEqual([e["estado"] for e in INV["estados_sessao"]],
                         m.ESTADOS)
        self.assertTrue(all(e["prova"] == "NAO-PROVADO"
                            for e in INV["estados_sessao"]))

    def test_transicoes_todas_pergunta(self):
        self.assertEqual(len(INV["transicoes"]), 16)
        for t in INV["transicoes"]:
            self.assertIsNone(t["permitido"])
            self.assertIsNone(t["gatilho"])

    def test_permitido_true_e_false_reprovam(self):
        for valor in (True, False):
            with self.assertRaises(chk.Erro):
                chk.valida(mut(lambda d, v=valor:
                               d["transicoes"][2].update(permitido=v)))

    def test_remover_ou_adicionar_transicao_reprova(self):
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d["transicoes"].pop(0)))
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d["transicoes"].append(
                dict(d["transicoes"][0]))))

    def test_timeout_transicao_reprova(self):
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d["transicoes"][10].update(
                timeout_ms=500)))


class TestBufferFenceRecuperacao(unittest.TestCase):
    def test_celulas_todas_null(self):
        for fila in m.FILAS:
            self.assertTrue(all(v is None for v in
                                INV["filas_buffer"][fila].values()))
        for secao in ("fences", "recuperacao_erro", "concorrencia"):
            self.assertTrue(all(v is None for v in INV[secao].values()),
                            secao)

    def test_buffer_afirmado_reprova(self):
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d["filas_buffer"]["saida"].update(
                num_max=8)))

    def test_fence_false_tambem_reprova(self):
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d["fences"].update(
                sinalizacao_em_erro=False)))

    def test_watchdog_e_sobrevivencia_reprovam(self):
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d["recuperacao_erro"].update(
                watchdog_timeout_ms=1000)))
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d["recuperacao_erro"].update(
                sessao_sobrevive_reset=True)))

    def test_concorrencia_afirmada_reprova(self):
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d["concorrencia"].update(
                sessoes_max=4)))


class TestTravamentoCobertura(unittest.TestCase):
    def test_flip_e_ok_forjado_reprovam(self):
        for campo in ("flip_permitido", "ok_explicito_deivison",
                      "carregar_firmware", "executar_hw"):
            with self.assertRaises(chk.Erro, msg=campo):
                chk.valida(mut(lambda d, c=campo:
                               d["travamento"].update({c: True})))

    def test_cobertura_recomputada(self):
        self.assertEqual(INV["cobertura"], m.cobertura_esperada())
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d["cobertura"].update(
                total_perguntas=76)))

    def test_regras_sem_transferencia(self):
        self.assertEqual(len(INV["regras_nao_transferencia"]), 8)
        with self.assertRaises(chk.Erro):
            chk.valida(mut(lambda d: d["regras_nao_transferencia"][0]
                           .update(transferencia_permitida=True)))


class TestFixturesEScan(unittest.TestCase):
    def test_fixtures_pass_e_fail(self):
        fx = sorted((LANE / "fixtures").glob("*.json"))
        passes = [f for f in fx if f.name.startswith("pass_")]
        fails = [f for f in fx if f.name.startswith("fail_")]
        self.assertGreaterEqual(len(fails), 12)
        for f in passes:
            chk.valida(json.loads(f.read_text(encoding="utf-8")))
        for f in fails:
            with self.assertRaises(chk.Erro, msg=f.name):
                chk.valida(json.loads(f.read_text(encoding="utf-8")))

    def test_cli_rc(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE / "vpu8_check.py"),
             str(LANE / "inventario.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        ruim = subprocess.run(
            [sys.executable, "-B", str(LANE / "vpu8_check.py"),
             str(LANE / "fixtures/fail_flip_permitido.json")],
            capture_output=True, text=True)
        self.assertEqual(ruim.returncode, 1)

    def test_scan_so_na_lane_sem_vazamento(self):
        arquivos = [p for p in LANE.rglob("*") if p.is_file()]
        arquivos += [ROOT / "docs/swarm/w8-73-vpu8.md",
                     pathlib.Path(__file__)]
        proibido = [re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b"),
                    re.compile("/ho" + "me/")]
        for p in arquivos:
            self.assertNotEqual(p.suffix, ".pyc", str(p))
            texto = p.read_text(encoding="utf-8")
            for padrao in proibido:
                self.assertIsNone(padrao.search(texto),
                                  f"{p}: {padrao.pattern}")

    def test_modulos_prefixo_unico(self):
        mods = sorted(p.name for p in LANE.glob("*.py"))
        self.assertEqual(mods, ["vpu8_check.py", "vpu8_model.py"])
        spec = importlib.util.find_spec("vpu8_model")
        self.assertIsNotNone(spec)


if __name__ == "__main__":
    unittest.main()
