import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w17-73-directio17"
sys.path.insert(0, str(LANE))
from directio17_checker import check  # noqa: E402
from directio17_model import build_matrix, concluir  # noqa: E402


class TestDirectio17(unittest.TestCase):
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
        disk = json.loads((LANE / "directio17_matrix.json").read_text())
        self.assertEqual(disk, self.m)

    def test_presenca_toda_null_honesto(self):
        self.assertTrue(all(v is None for v in self.m["presenca"].values()))
        self.assertEqual(len(self.m["presenca"]), 10)

    def test_conclusoes_por_premissa(self):
        self.assertEqual(
            concluir("desconhecido"),
            "bloqueado-sem-confirmacao-presenca-direct-io")
        self.assertEqual(concluir("hipotetico-ausente"),
                         "bloqueado-sem-caminho-direct-io")
        self.assertEqual(concluir("hipotetico-presente"),
                         "desenho-possivel-sem-io-executado")
        with self.assertRaises(ValueError):
            concluir("presente")

    def test_presenca_presente_ou_ausente_reprova(self):
        self.bad(lambda m: m["presenca"].update(o_direct_suportado=True))
        self.bad(lambda m: m["presenca"].update(o_direct_suportado=False))
        self.bad(lambda m: m["presenca"].update(iomap_dio_presente=True))
        self.bad(lambda m: m["presenca"].pop("fs_f2fs_dio_suportado"))

    def test_abertura_sem_arquivo_nem_flag(self):
        self.assertIs(self.m["abertura"]["arquivo_aberto"], False)
        self.bad(lambda m: m["abertura"].update(arquivo_aberto=True))
        self.bad(lambda m: m["abertura"].update(flag_aplicada=True))

    def test_alinhamento_sem_validacao(self):
        self.bad(lambda m: m["alinhamento"].update(validado=True))
        self.bad(lambda m: m["alinhamento"].update(buffer_alocado=True))
        self.bad(lambda m: m["numeros"].update(
            alinhamento_buffer_bytes=512))

    def test_caminho_dio_sem_submissao_nem_fallback(self):
        self.bad(lambda m: m["caminho_dio"].update(submetido=True))
        self.bad(lambda m: m["caminho_dio"].update(
            fallback_observado=True))

    def test_sem_io_alegado(self):
        self.assertEqual(self.m["operacoes_io"], [])
        self.assertEqual(self.m["submissoes"], [])
        self.assertEqual(self.m["acoes_agora"], [])
        for k in ("leitura_direta_executada", "escrita_direta_executada",
                  "dispositivo_aberto"):
            self.assertIs(self.m["operacoes"][k], False)
            self.bad(lambda m, k=k: m["operacoes"].update({k: True}))
        self.bad(lambda m: m.update(operacoes_io=["dio-read-4k"]))

    def test_numeros_todos_null(self):
        nums = {k: v for k, v in self.m["numeros"].items()
                if k not in ("modelo", "aplicado", "medido")}
        self.assertTrue(all(v is None for v in nums.values()))
        self.bad(lambda m: m["numeros"].update(
            tamanho_bloco_logico_bytes=4096))
        self.bad(lambda m: m["numeros"].update(iops=10000))
        self.bad(lambda m: m["numeros"].update(dma_alignment_bytes=64))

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

    def test_contrabando_e_anti_duplicacao(self):
        self.bad(lambda m: m["componentes"][1].update(
            lacuna="O_DIRECT ativo no aparelho"))
        self.bad(lambda m: m["componentes"][6].update(
            lacuna="SQPOLL desenhado de novo aqui"))
        self.bad(lambda m: m["componentes"][6].update(
            lacuna="dd if=/dev/zero oflag=direct rodado"))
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
