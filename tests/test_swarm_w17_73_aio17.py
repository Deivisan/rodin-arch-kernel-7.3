import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w17-73-aio17"
sys.path.insert(0, str(LANE))
from aio17_checker import check  # noqa: E402
from aio17_model import build_matrix, concluir  # noqa: E402


class TestAio17(unittest.TestCase):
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

    def test_matriz_em_disco_igual_ao_modelo(self):
        disk = json.loads((LANE / "aio17_matrix.json").read_text())
        self.assertEqual(disk, self.m)

    def test_presenca_toda_null_honesto(self):
        self.assertTrue(all(v is None for v in self.m["presenca"].values()))

    def test_conclusoes_por_premissa(self):
        self.assertEqual(concluir("desconhecido"),
                         "bloqueado-sem-confirmacao-presenca")
        self.assertEqual(concluir("hipotetico-ausente"),
                         "bloqueado-sem-aio")
        self.assertEqual(
            concluir("hipotetico-presente"),
            "desenho-possivel-sem-submissao-zero-write")
        with self.assertRaises(ValueError):
            concluir("presente")

    def test_authorizes_true_string_zero_reprovam(self):
        self.bad(lambda m: m.update(authorizes=True))
        self.bad(lambda m: m.update(authorizes="false"))
        self.bad(lambda m: m.update(authorizes=0))

    def test_flashable_true_reprova(self):
        self.bad(lambda m: m.update(flashable=True))

    def test_hw_bool_negativo_um_reprovam(self):
        self.bad(lambda m: m.update(hw=False))
        self.bad(lambda m: m.update(hw=-1))
        self.bad(lambda m: m.update(hw=1))

    def test_vazio_e_string_vazia_reprovam(self):
        self.assertTrue(check({}))
        self.assertTrue(check([]))
        self.bad(lambda m: m["componentes"][0].update(lacuna="  "))

    def test_presenca_presente_ou_ausente_reprova(self):
        self.bad(lambda m: m["presenca"].update(aio_presente=True))
        self.bad(lambda m: m["presenca"].update(aio_presente=False))
        self.bad(lambda m: m["presenca"].update(config_aio_habilitada=True))
        self.bad(lambda m: m["presenca"].update(
            syscall_io_setup_disponivel=True))
        self.bad(lambda m: m["presenca"].update(
            syscall_io_submit_disponivel=True))
        self.bad(lambda m: m["presenca"].update(
            syscall_io_getevents_disponivel=True))
        self.bad(lambda m: m["presenca"].update(
            syscall_io_cancel_disponivel=True))
        self.bad(lambda m: m["presenca"].update(contexto_aio_criado=True))

    def test_contexto_e_submissao_sem_alegacao(self):
        self.bad(lambda m: m["contexto_aio"].update(criado=True))
        self.bad(lambda m: m["contexto_aio"].update(destruido=True))
        self.bad(lambda m: m["submissao"].update(submetido=True))
        self.bad(lambda m: m["submissao"].update(iocb_enfileirado=True))
        self.bad(lambda m: m["submissao"].update(aplicado=True))

    def test_conclusao_e_cancelamento_sem_alegacao(self):
        self.bad(lambda m: m["conclusao"].update(evento_recebido=True))
        self.bad(lambda m: m["conclusao"].update(eventfd_sinalizado=True))
        self.bad(lambda m: m["cancelamento"].update(cancelado=True))
        self.bad(lambda m: m["cancelamento"].update(confirmado=True))
        self.bad(lambda m: m["presenca"].update(
            odirect_suportado_no_alvo=True))
        self.bad(lambda m: m["presenca"].update(
            eventfd_resfd_suportado=True))

    def test_numeros_inventados_reprovam(self):
        self.bad(lambda m: m["numeros"].update(aio_max_nr=65536))
        self.bad(lambda m: m["numeros"].update(maxevents_contexto=128))
        self.bad(lambda m: m["numeros"].update(
            alinhamento_odirect_bytes=512))
        self.assertTrue(all(
            v is None for k, v in self.m["numeros"].items()
            if k not in ("modelo", "aplicado", "medido")))

    def test_ufs_zero_write(self):
        self.assertEqual(self.m["comandos_escrita"], [])
        self.assertEqual(self.m["submissoes"], [])
        self.assertIs(self.m["ufs"]["escrita_permitida"], False)
        self.bad(lambda m: m["ufs"].update(escrita_permitida=True))
        self.bad(lambda m: m["ufs"].update(
            comando_escrita_permitido=True))
        self.bad(lambda m: m.update(comandos_escrita=["IOCB_CMD_PWRITE"]))
        self.bad(lambda m: m.update(submissoes=["iocb0"]))

    def test_sem_conceito_iouring14_na_matriz(self):
        blob = json.dumps(self.m).lower()
        for tok in ("sqpoll", "fixed buffers", "io_uring", "multishot"):
            self.assertNotIn(tok, blob)
        self.bad(lambda m: m["componentes"][2].update(
            lacuna="SQPOLL ativo no aparelho"))

    def test_contexto_bool_negativo_reprovam(self):
        self.bad(lambda m: m["contexto"].update(placar_num=True))
        self.bad(lambda m: m["contexto"].update(placar_num=-54))
        self.bad(lambda m: m["contexto"].update(placar_num=55))

    def test_componente_promovido_e_dependencia_reprovam(self):
        self.bad(lambda m: m["componentes"][2].update(
            status="implementado"))
        self.bad(lambda m: m["componentes"][2].update(depende_de=[]))

    def test_conclusao_promovida_e_premissa_escrita_reprovam(self):
        self.bad(lambda m: m["cenarios_sinteticos"][0].update(
            conclusao="desenho-possivel-sem-submissao-zero-write"))
        self.bad(lambda m: m["cenarios_sinteticos"][2].update(
            premissa_escrita_ufs=True))

    def test_contrabando_acentuado_e_aio_presente_reprovam(self):
        self.bad(lambda m: m["componentes"][0].update(
            lacuna="autorizo, réboot liberado"))
        self.bad(lambda m: m["componentes"][0].update(
            lacuna="AIO presente no aparelho"))

    def test_chave_extra_e_faltante_reprovam(self):
        self.bad(lambda m: m.update(extra=1))
        self.bad(lambda m: m.pop("presenca"))
        self.bad(lambda m: m["presenca"].pop("aio_presente"))

    def test_fixtures_fail_todas_reprovam(self):
        fx = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for p in fx:
            with self.subTest(p.name):
                self.assertTrue(check(json.loads(p.read_text())))


if __name__ == "__main__":
    unittest.main()
