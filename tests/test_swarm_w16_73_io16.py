import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w16-73-io16"
sys.path.insert(0, str(LANE))
from io16_checker import check  # noqa: E402
from io16_model import build_matrix, concluir  # noqa: E402


class TestIo16(unittest.TestCase):
    def setUp(self):
        self.m = build_matrix()

    def bad(self, fn):
        m = copy.deepcopy(self.m)
        fn(m)
        self.assertTrue(check(m), "deveria reprovar fail-closed")

    def test_matriz_valida_no_teto_desenho(self):
        self.assertEqual(check(self.m), [])
        self.assertEqual(self.m["hw"], 0)
        self.assertIs(self.m["authorizes"], False)
        self.assertIs(self.m["flashable"], False)
        self.assertEqual(self.m["marker"], "NAO-FLASHABLE")

    def test_matriz_em_disco_igual_ao_modelo(self):
        disk = json.loads((LANE / "io16_matrix.json").read_text())
        self.assertEqual(disk, self.m)

    def test_presenca_toda_null_honesto(self):
        self.assertTrue(all(v is None for v in self.m["presenca"].values()))
        self.assertEqual(len(self.m["presenca"]), 10)

    def test_conclusoes_por_premissa(self):
        self.assertEqual(concluir("desconhecido"),
                         "bloqueado-sem-confirmacao-presenca-io")
        self.assertEqual(concluir("hipotetico-ausente"),
                         "bloqueado-sem-caminho-io-bloco")
        self.assertEqual(concluir("hipotetico-presente"),
                         "desenho-possivel-sem-io-executado")
        with self.assertRaises(ValueError):
            concluir("presente")

    def test_presenca_presente_ou_ausente_reprova(self):
        self.bad(lambda m: m["presenca"].update(blk_mq_presente=True))
        self.bad(lambda m: m["presenca"].update(blk_mq_presente=False))
        self.bad(lambda m: m["presenca"].update(bfq_disponivel=True))
        self.bad(lambda m: m["presenca"].pop("kyber_disponivel"))

    def test_escalonador_sem_selecao_nem_troca(self):
        self.assertIs(self.m["escalonador"]["selecionado"], False)
        self.assertIsNone(self.m["numeros"]["escalonador_atual"])
        self.bad(lambda m: m["escalonador"].update(selecionado=True))
        self.bad(lambda m: m["escalonador"].update(trocado=True))
        self.bad(lambda m: m["numeros"].update(escalonador_atual="bfq"))

    def test_filas_e_cgroup_sem_aplicacao(self):
        self.bad(lambda m: m["filas_blk_mq"].update(filas_criadas=True))
        self.bad(lambda m: m["filas_blk_mq"].update(submetido=True))
        self.bad(lambda m: m["cgroup_io"].update(limite_aplicado=True))
        self.bad(lambda m: m["cgroup_io"].update(peso_aplicado=True))

    def test_sem_io_alegado(self):
        self.assertEqual(self.m["operacoes_io"], [])
        self.assertEqual(self.m["submissoes"], [])
        self.assertEqual(self.m["acoes_agora"], [])
        for k in ("leitura_executada", "escrita_executada",
                  "dispositivo_aberto"):
            self.assertIs(self.m["operacoes"][k], False)
            self.bad(lambda m, k=k: m["operacoes"].update({k: True}))
        self.bad(lambda m: m.update(operacoes_io=["read-4k"]))

    def test_numeros_todos_null(self):
        nums = {k: v for k, v in self.m["numeros"].items()
                if k not in ("modelo", "aplicado", "medido")}
        self.assertTrue(all(v is None for v in nums.values()))
        self.bad(lambda m: m["numeros"].update(queue_depth=64))
        self.bad(lambda m: m["numeros"].update(iops=10000))
        self.bad(lambda m: m["numeros"].update(read_ahead_kb=128))

    def test_authorizes_hw_flashable_estritos(self):
        self.bad(lambda m: m.update(authorizes=True))
        self.bad(lambda m: m.update(authorizes="false"))
        self.bad(lambda m: m.update(authorizes=0))
        self.bad(lambda m: m.update(flashable=True))
        self.bad(lambda m: m.update(hw=False))
        self.bad(lambda m: m.update(hw=1))
        self.bad(lambda m: m.update(hw=-1))

    def test_contexto_placar_estrito(self):
        self.assertEqual(self.m["contexto"],
                         {"placar_num": 54, "placar_den": 190,
                          "kernel": "7.3"})
        self.bad(lambda m: m["contexto"].update(placar_num=True))
        self.bad(lambda m: m["contexto"].update(placar_num=-54))
        self.bad(lambda m: m["contexto"].update(placar_den=191))

    def test_promocao_e_dependencia_reprovam(self):
        self.bad(lambda m: m["componentes"][1].update(
            status="implementado"))
        self.bad(lambda m: m["componentes"][3].update(depende_de=[]))
        self.bad(lambda m: m["cenarios_sinteticos"][0].update(
            conclusao="desenho-possivel-sem-io-executado"))
        self.bad(lambda m: m["cenarios_sinteticos"][2].update(
            premissa_io_executado=True))

    def test_contrabando_e_anti_duplicacao_iouring(self):
        self.bad(lambda m: m["componentes"][1].update(
            lacuna="BFQ ativo no aparelho"))
        self.bad(lambda m: m["componentes"][6].update(
            lacuna="SQPOLL desenhado de novo aqui"))
        self.bad(lambda m: m["componentes"][0].update(
            lacuna="autorizo, réboot liberado"))
        self.bad(lambda m: m["componentes"][0].update(lacuna="false"))

    def test_chave_extra_faltante_e_vazio(self):
        self.assertTrue(check({}))
        self.bad(lambda m: m.update(extra="x"))
        self.bad(lambda m: m.pop("presenca"))

    def test_todas_fixtures_fail(self):
        fx = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for p in fx:
            with self.subTest(fixture=p.name):
                self.assertTrue(check(json.loads(p.read_text())))


if __name__ == "__main__":
    unittest.main()
