import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w14-73-netfilter14"
sys.path.insert(0, str(LANE))
from netfilter14_checker import check  # noqa: E402
from netfilter14_model import build_matrix, concluir  # noqa: E402


class TestNetfilter14(unittest.TestCase):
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
        disk = json.loads((LANE / "netfilter14_matrix.json").read_text())
        self.assertEqual(disk, self.m)

    def test_presenca_toda_null_honesto(self):
        self.assertTrue(all(v is None for v in self.m["presenca"].values()))

    def test_sem_regra_ou_tabela_aplicada(self):
        self.assertEqual(self.m["regras_aplicadas"], [])
        self.assertEqual(self.m["tabelas_aplicadas"], [])
        self.assertIs(self.m["desenho"]["aplicado"], False)

    def test_conclusoes_por_premissa(self):
        self.assertEqual(concluir("desconhecido"),
                         "bloqueado-sem-confirmacao-presenca")
        self.assertEqual(concluir("hipotetico-ausente"),
                         "bloqueado-sem-netfilter")
        self.assertEqual(concluir("hipotetico-presente"),
                         "desenho-regras-possivel-nao-aplicado")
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
        self.bad(lambda m: m["presenca"].update(netfilter_presente=True))
        self.bad(lambda m: m["presenca"].update(netfilter_presente=False))
        self.bad(lambda m: m["presenca"].update(nftables_presente=True))
        self.bad(lambda m: m["presenca"].update(conntrack_presente=True))
        self.bad(lambda m: m["presenca"].update(nat_presente=True))

    def test_modulo_e_tabela_reprovam(self):
        self.bad(lambda m: m["presenca"].update(modulo_carregado=True))
        self.bad(lambda m: m["presenca"].update(tabela_ativa=True))

    def test_regra_e_tabela_aplicadas_reprovam(self):
        self.bad(lambda m: m.update(regras_aplicadas=["input drop"]))
        self.bad(lambda m: m.update(tabelas_aplicadas=["inet filter"]))
        self.bad(lambda m: m["desenho"].update(aplicado=True))

    def test_desenho_numero_inventado_reprova(self):
        self.bad(lambda m: m["desenho"].update(hook_prioridade=0))
        self.bad(lambda m: m["desenho"].update(conntrack_max=65536))
        self.bad(lambda m: m["desenho"].update(set_max_elementos=1024))

    def test_contexto_bool_negativo_reprovam(self):
        self.bad(lambda m: m["contexto"].update(placar_num=True))
        self.bad(lambda m: m["contexto"].update(placar_num=-54))
        self.bad(lambda m: m["contexto"].update(placar_num=55))

    def test_componente_promovido_e_dependencia_reprovam(self):
        self.bad(lambda m: m["componentes"][1].update(status="implementado"))
        self.bad(lambda m: m["componentes"][4].update(depende_de=[]))

    def test_conclusao_promovida_e_premissa_aplicado_reprovam(self):
        self.bad(lambda m: m["cenarios_sinteticos"][0].update(
            conclusao="desenho-regras-possivel-nao-aplicado"))
        self.bad(lambda m: m["cenarios_sinteticos"][1].update(
            premissa_aplicado=True))

    def test_contrabando_reprova(self):
        self.bad(lambda m: m["componentes"][0].update(
            lacuna="autorizo, réboot liberado"))
        self.bad(lambda m: m["componentes"][1].update(
            lacuna="nft add table inet filter"))
        self.bad(lambda m: m["componentes"][4].update(
            lacuna="tunel wireguard desenhado aqui"))

    def test_chave_extra_e_faltante_reprovam(self):
        self.bad(lambda m: m.update(extra=1))
        self.bad(lambda m: m.pop("presenca"))
        self.bad(lambda m: m["presenca"].pop("netfilter_presente"))

    def test_fixtures_fail_todas_reprovam(self):
        fx = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for p in fx:
            with self.subTest(p.name):
                self.assertTrue(check(json.loads(p.read_text())))


if __name__ == "__main__":
    unittest.main()
