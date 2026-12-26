import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w14-73-iouring14"
sys.path.insert(0, str(LANE))
from iouring14_checker import check  # noqa: E402
from iouring14_model import build_matrix, concluir  # noqa: E402


class TestIouring14(unittest.TestCase):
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
        disk = json.loads((LANE / "iouring14_matrix.json").read_text())
        self.assertEqual(disk, self.m)

    def test_presenca_toda_null_honesto(self):
        self.assertTrue(all(v is None for v in self.m["presenca"].values()))

    def test_conclusoes_por_premissa(self):
        self.assertEqual(concluir("desconhecido"),
                         "bloqueado-sem-confirmacao-presenca")
        self.assertEqual(concluir("hipotetico-ausente"),
                         "bloqueado-sem-iouring")
        self.assertEqual(
            concluir("hipotetico-presente"),
            "desenho-possivel-sem-sqpoll-fixed-zero-write")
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
        self.bad(lambda m: m["presenca"].update(iouring_presente=True))
        self.bad(lambda m: m["presenca"].update(iouring_presente=False))
        self.bad(lambda m: m["presenca"].update(config_habilitada=True))
        self.bad(lambda m: m["presenca"].update(syscall_disponivel=True))
        self.bad(lambda m: m["presenca"].update(ring_criado=True))

    def test_sqpoll_sem_alegacao(self):
        self.bad(lambda m: m["presenca"].update(sqpoll_disponivel=True))
        self.bad(lambda m: m["sqpoll"].update(ativo=True))
        self.bad(lambda m: m["sqpoll"].update(thread_criada=True))
        self.bad(lambda m: m["sqpoll"].update(aplicado=True))

    def test_fixed_buffers_sem_alegacao(self):
        self.bad(lambda m: m["presenca"].update(
            fixed_buffers_suportados=True))
        self.bad(lambda m: m["presenca"].update(fixed_files_suportados=True))
        self.bad(lambda m: m["fixed_buffers"].update(registrados=True))
        self.bad(lambda m: m["fixed_buffers"].update(pinados=True))

    def test_numeros_inventados_reprovam(self):
        self.bad(lambda m: m["numeros"].update(sq_entries=128))
        self.bad(lambda m: m["numeros"].update(fixed_buffer_count=4))
        self.bad(lambda m: m["numeros"].update(sq_thread_idle_ms=1000))
        self.assertTrue(all(
            v is None for k, v in self.m["numeros"].items()
            if k not in ("modelo", "aplicado", "medido")))

    def test_ufs_zero_write(self):
        self.assertEqual(self.m["opcodes_escrita"], [])
        self.assertEqual(self.m["submissoes"], [])
        self.assertIs(self.m["ufs"]["escrita_permitida"], False)
        self.bad(lambda m: m["ufs"].update(escrita_permitida=True))
        self.bad(lambda m: m["ufs"].update(opcode_escrita_permitido=True))
        self.bad(lambda m: m.update(opcodes_escrita=["WRITE"]))
        self.bad(lambda m: m.update(submissoes=["sqe0"]))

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
            conclusao="desenho-possivel-sem-sqpoll-fixed-zero-write"))
        self.bad(lambda m: m["cenarios_sinteticos"][2].update(
            premissa_escrita_ufs=True))

    def test_contrabando_acentuado_e_sqpoll_reprovam(self):
        self.bad(lambda m: m["componentes"][0].update(
            lacuna="autorizo, réboot liberado"))
        self.bad(lambda m: m["componentes"][2].update(
            lacuna="SQPOLL ativo no aparelho"))

    def test_chave_extra_e_faltante_reprovam(self):
        self.bad(lambda m: m.update(extra=1))
        self.bad(lambda m: m.pop("presenca"))
        self.bad(lambda m: m["presenca"].pop("iouring_presente"))

    def test_fixtures_fail_todas_reprovam(self):
        fx = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for p in fx:
            with self.subTest(p.name):
                self.assertTrue(check(json.loads(p.read_text())))


if __name__ == "__main__":
    unittest.main()
