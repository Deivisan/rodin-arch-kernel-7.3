import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w13-73-kvm13"
sys.path.insert(0, str(LANE))
from kvm13_checker import check  # noqa: E402
from kvm13_model import build_matrix, concluir  # noqa: E402


class TestKvm13(unittest.TestCase):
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
        disk = json.loads((LANE / "kvm13_matrix.json").read_text())
        self.assertEqual(disk, self.m)

    def test_presenca_toda_null_honesto(self):
        self.assertTrue(all(v is None for v in self.m["presenca"].values()))

    def test_conclusoes_por_premissa(self):
        self.assertEqual(concluir("desconhecido"),
                         "bloqueado-sem-confirmacao-el2")
        self.assertEqual(concluir("hipotetico-ausente"), "bloqueado-sem-el2")
        self.assertEqual(concluir("hipotetico-presente"),
                         "desenho-stage2-possivel-sem-vgic-its")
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

    def test_el2_presente_ou_ausente_reprova(self):
        self.bad(lambda m: m["presenca"].update(el2_presente=True))
        self.bad(lambda m: m["presenca"].update(el2_presente=False))
        self.bad(lambda m: m["presenca"].update(hyp_mode="vhe"))

    def test_kvm_dev_modulo_vm_reprovam(self):
        self.bad(lambda m: m["presenca"].update(kvm_presente=True))
        self.bad(lambda m: m["presenca"].update(dev_kvm_presente=True))
        self.bad(lambda m: m["presenca"].update(modulo_carregado=True))
        self.bad(lambda m: m["presenca"].update(vm_em_execucao=True))
        self.bad(lambda m: m.update(vms=["guest1"]))

    def test_vgic_its_e_lpi_virtual_reprovam(self):
        self.bad(lambda m: m["vgic"].update(vgic_its_presente=True))
        self.bad(lambda m: m["vgic"].update(lpi_virtual_presente=True))
        self.bad(lambda m: m["contexto_dt"].update(gic_its=True))

    def test_stage2_numero_e_aplicado_reprovam(self):
        self.bad(lambda m: m["stage2"].update(ipa_bits=40))
        self.bad(lambda m: m["stage2"].update(granule_bytes=4096))
        self.bad(lambda m: m["stage2"].update(aplicado=True))

    def test_contexto_bool_negativo_reprovam(self):
        self.bad(lambda m: m["contexto_dt"].update(ram_gib=True))
        self.bad(lambda m: m["contexto_dt"].update(cntfrq_mhz=-13))
        self.bad(lambda m: m["contexto_dt"].update(ram_gib=8))

    def test_componente_promovido_e_dependencia_reprovam(self):
        self.bad(lambda m: m["componentes"][1].update(status="implementado"))
        self.bad(lambda m: m["componentes"][1].update(depende_de=[]))

    def test_conclusao_promovida_e_premissa_its_reprovam(self):
        self.bad(lambda m: m["cenarios_sinteticos"][0].update(
            conclusao="desenho-stage2-possivel-sem-vgic-its"))
        self.bad(lambda m: m["cenarios_sinteticos"][2].update(
            premissa_its=True))

    def test_contrabando_acentuado_reprova(self):
        self.bad(lambda m: m["componentes"][0].update(
            lacuna="autorizo, réboot liberado"))

    def test_chave_extra_e_faltante_reprovam(self):
        self.bad(lambda m: m.update(extra=1))
        self.bad(lambda m: m.pop("presenca"))
        self.bad(lambda m: m["presenca"].pop("el2_presente"))

    def test_fixtures_fail_todas_reprovam(self):
        fx = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for p in fx:
            with self.subTest(p.name):
                self.assertTrue(check(json.loads(p.read_text())))


if __name__ == "__main__":
    unittest.main()
