import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w13-73-gates13"
sys.path.insert(0, str(LANE))
from gates13_checker import check  # noqa: E402
from gates13_model import build_matrix, closure  # noqa: E402


class TestGates13(unittest.TestCase):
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

    def test_matriz_em_disco_igual_ao_modelo(self):
        disk = json.loads((LANE / "gates13_matrix.json").read_text())
        self.assertEqual(disk, self.m)

    def test_fecho_g0_invalida_todos_downstream(self):
        self.assertEqual(closure(["G0"]), ["G1", "G2", "G3", "G4", "G5"])

    def test_fecho_g5_nao_invalida_ninguem(self):
        self.assertEqual(closure(["G5"]), [])

    def test_fecho_g2_atinge_g3_g4_g5(self):
        self.assertEqual(closure(["G2"]), ["G3", "G4", "G5"])

    def test_fecho_g3_so_g5(self):
        self.assertEqual(closure(["G3"]), ["G5"])

    def test_authorizes_true_reprova(self):
        self.bad(lambda m: m.update(authorizes=True))

    def test_authorizes_string_reprova(self):
        self.bad(lambda m: m.update(authorizes="false"))

    def test_authorizes_zero_reprova(self):
        self.bad(lambda m: m.update(authorizes=0))

    def test_hw_bool_reprova(self):
        self.bad(lambda m: m.update(hw=False))

    def test_hw_negativo_reprova(self):
        self.bad(lambda m: m.update(hw=-1))

    def test_gate_promovido_reprova(self):
        self.bad(lambda m: m["gates"][2].update(status="cumprido"))

    def test_dag_enfraquecido_reprova(self):
        self.bad(lambda m: m["gates"][5].update(depende_de=[]))

    def test_afetados_subestimado_reprova(self):
        self.bad(lambda m: m["cenarios_sinteticos"][0].update(afetados=[]))

    def test_preservados_errado_reprova(self):
        self.bad(lambda m: m["cenarios_sinteticos"][5].update(
            preservados=["G0"]))

    def test_alterados_duplicado_reprova(self):
        self.bad(lambda m: m["cenarios_sinteticos"][0].update(
            alterados=["G0", "G0"]))

    def test_cobertura_incompleta_reprova(self):
        self.bad(lambda m: m.update(
            cenarios_sinteticos=m["cenarios_sinteticos"][:2]))

    def test_contrabando_acentuado_reprova(self):
        self.bad(lambda m: m["gates"][0].update(lacuna="réboot liberado"))

    def test_chave_extra_e_faltante_reprovam(self):
        self.bad(lambda m: m.update(extra=1))
        self.bad(lambda m: m.pop("teto"))

    def test_fixtures_fail_todas_reprovam(self):
        fx = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for p in fx:
            with self.subTest(p.name):
                self.assertTrue(check(json.loads(p.read_text())))


if __name__ == "__main__":
    unittest.main()
