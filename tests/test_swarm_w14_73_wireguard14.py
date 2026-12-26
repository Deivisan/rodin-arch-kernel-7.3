import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w14-73-wireguard14"
sys.path.insert(0, str(LANE))
from wireguard14_checker import check  # noqa: E402
from wireguard14_model import CAMPOS_PRESENCA, build_matrix  # noqa: E402


class TestWireguard14(unittest.TestCase):
    def setUp(self):
        self.m = build_matrix()

    def bad(self, fn):
        m = copy.deepcopy(self.m)
        fn(m)
        self.assertTrue(check(m), "deveria reprovar fail-closed")

    def test_matriz_valida_no_teto_bloqueado(self):
        self.assertEqual(check(self.m), [])
        self.assertEqual(self.m["hw"], 0)
        self.assertIs(self.m["authorizes"], False)
        self.assertIs(self.m["flashable"], False)

    def test_matriz_em_disco_igual_ao_modelo(self):
        disk = json.loads((LANE / "wireguard14_matrix.json").read_text())
        self.assertEqual(disk, self.m)

    def test_presenca_totalmente_nula(self):
        self.assertEqual(list(self.m["presenca"]), CAMPOS_PRESENCA)
        self.assertTrue(all(v is None for v in self.m["presenca"].values()))

    def test_sem_tunel_sem_peer_alegados(self):
        self.assertEqual(self.m["estado"]["tunel"], "inexistente-nao-alegado")
        self.assertEqual(self.m["estado"]["peer"], "inexistente-nao-alegado")
        self.assertEqual(self.m["gates_cumpridos"], [])
        self.assertEqual(self.m["acoes_agora"], [])

    def test_cobertura_alegacoes_todos_campos(self):
        campos = [a["campo"] for a in self.m["alegacoes_sinteticas"]]
        self.assertEqual(campos, CAMPOS_PRESENCA)

    def test_fixtures_todas_reprovam(self):
        fx = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for p in fx:
            with self.subTest(fixture=p.name):
                self.assertTrue(check(json.loads(p.read_text())))

    def test_authorizes_true_reprova(self):
        self.bad(lambda m: m.update(authorizes=True))

    def test_authorizes_string_e_zero_reprovam(self):
        self.bad(lambda m: m.update(authorizes="false"))
        self.bad(lambda m: m.update(authorizes=0))

    def test_hw_bool_e_um_reprovam(self):
        self.bad(lambda m: m.update(hw=False))
        self.bad(lambda m: m.update(hw=1))

    def test_cada_campo_presenca_nao_null_reprova(self):
        for campo in CAMPOS_PRESENCA:
            with self.subTest(campo=campo):
                self.bad(lambda m, c=campo: m["presenca"].update({c: "x"}))

    def test_presenca_false_zero_vazio_reprovam(self):
        # Presenca e null exato: false/0/"" tambem sao alegacao/ambiguidade.
        for valor in (False, 0, "", [], {}):
            with self.subTest(valor=repr(valor)):
                self.bad(lambda m, v=valor: m["presenca"].update(peer=v))

    def test_tunel_ativo_reprova(self):
        self.bad(lambda m: m["estado"].update(tunel="tunel ativo"))

    def test_peer_conectado_acentuado_reprova(self):
        self.bad(lambda m: m["estado"].update(peer="peer conectádo"))

    def test_handshake_alegado_reprova(self):
        self.bad(lambda m: m["estado"].update(handshake="handshake ok"))

    def test_formato_ipv4_reprova(self):
        # Montado dinamicamente: nenhum IP literal entra na lane.
        ip = ".".join(["192", "0", "2", "1"])
        self.bad(lambda m: m["lacunas"][0].update(lacuna=f"endpoint {ip}"))

    def test_formato_chave_base64_reprova(self):
        chave = "A" * 43 + "="
        self.bad(lambda m: m["lacunas"][1].update(lacuna=f"chave {chave}"))

    def test_formato_hostname_reprova(self):
        host = "exemplo" + "." + "invalid" + "x" + "." + "com"
        self.bad(lambda m: m["lacunas"][3].update(lacuna=f"host {host}"))

    def test_politica_aplicada_reprova(self):
        self.bad(lambda m: m["politica"].update(aplicado=True))
        self.bad(lambda m: m["politica"].update(conectar_peer=True))

    def test_privacidade_quebrada_reprova(self):
        self.bad(lambda m: m["privacidade"].update(chave_real_registrada=True))

    def test_cobertura_incompleta_reprova(self):
        self.bad(lambda m: m.update(
            alegacoes_sinteticas=m["alegacoes_sinteticas"][:-1]))

    def test_chave_extra_e_ausente_reprovam(self):
        self.bad(lambda m: m.update(extra="x"))
        self.bad(lambda m: m.pop("presenca"))

    def test_nao_objeto_reprova(self):
        self.assertTrue(check([]))
        self.assertTrue(check(None))


if __name__ == "__main__":
    unittest.main()
