import copy
import json
import pathlib
import subprocess
import sys
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
LANE = RAIZ / "lab/swarm/w13-73-checkpatch13"
sys.path.insert(0, str(LANE))
from checkpatch13_model import carregar_bundle, validar_bundle  # noqa: E402


class TestCheckpatch13(unittest.TestCase):
    def setUp(self):
        self.bundle = carregar_bundle(LANE)

    def mut(self, fn):
        b = copy.deepcopy(self.bundle)
        fn(b)
        return validar_bundle(b)

    def test_base_pass_no_go(self):
        self.assertEqual(validar_bundle(self.bundle), [])

    def test_contagens_todas_null(self):
        for doc in self.bundle.values():
            self.assertEqual(doc["contagens"],
                             {"ERROR": None, "WARNING": None, "CHECK": None})

    def test_neg_contagem_zero(self):
        self.assertIn("CONTAGEM_NAO_NULL", self.mut(
            lambda b: b["estados"]["contagens"].update(ERROR=0)))

    def test_neg_contagem_inventada(self):
        self.assertIn("CONTAGEM_NAO_NULL", self.mut(
            lambda b: b["invariantes"]["contagens"].update(CHECK=3)))

    def test_neg_authorizes_true_e_string(self):
        self.assertIn("AUTHORIZES_NAO_FALSE", self.mut(
            lambda b: b["estados"].update(authorizes=True)))
        self.assertIn("AUTHORIZES_NAO_FALSE", self.mut(
            lambda b: b["estados"].update(authorizes="false")))

    def test_neg_hw_bool_e_um(self):
        self.assertIn("HW_NAO_ZERO", self.mut(
            lambda b: b["estados"].update(hw=True)))
        self.assertIn("HW_NAO_ZERO", self.mut(
            lambda b: b["transacao"].update(prova_hw=1)))

    def test_neg_rotulo_vazio(self):
        self.assertIn("ROTULO_AUSENTE", self.mut(
            lambda b: b["invariantes"].update(rotulo="")))

    def test_neg_estado_vigente(self):
        erros = self.mut(lambda b: b["estados"].update(estado_atual="VIGENTE"))
        self.assertIn("ESTADO_ATUAL_NAO_AUSENTE", erros)

    def test_neg_pulo_de_revisao(self):
        def fn(b):
            b["estados"]["transicoes"].append(
                {"de": "AUSENTE", "para": "VIGENTE", "guarda": "atalho",
                 "exige_log": True, "exige_revisao_independente": True,
                 "autoriza_flash": False})
        self.assertIn("PULO_DE_REVISAO", self.mut(fn))

    def test_neg_vigente_sem_revisao(self):
        def fn(b):
            for t in b["estados"]["transicoes"]:
                if t["para"] == "VIGENTE":
                    t["exige_revisao_independente"] = False
        self.assertIn("VIGENTE_SEM_REVISAO", self.mut(fn))

    def test_neg_transicao_autoriza_flash(self):
        self.assertIn("TRANSICAO_AUTORIZA", self.mut(
            lambda b: b["estados"]["transicoes"][0].update(autoriza_flash=True)))

    def test_neg_auto_update_ci(self):
        self.assertIn("AUTO_UPDATE_CI", self.mut(
            lambda b: b["transacao"].update(auto_update_ci=True)))

    def test_neg_cas_hash_inventado(self):
        self.assertIn("HASH_INVENTADO", self.mut(
            lambda b: b["transacao"]["cas"].update(novo_hash="a" * 64)))

    def test_neg_invariante_provada(self):
        self.assertIn("INVARIANTE_PROVADA_INVENTADA", self.mut(
            lambda b: b["invariantes"]["invariantes"][0].update(provada=True)))

    def test_neg_transicao_duplicada(self):
        def fn(b):
            b["estados"]["transicoes"].append(
                copy.deepcopy(b["estados"]["transicoes"][0]))
        self.assertIn("TRANSICAO_DUPLICADA", self.mut(fn))

    def test_neg_estado_desconhecido(self):
        self.assertIn("ESTADO_DESCONHECIDO", self.mut(
            lambda b: b["estados"]["transicoes"][0].update(para="PRONTA")))

    def test_neg_fase_com_baseline_ausente(self):
        self.assertIn("FASE_COM_BASELINE_AUSENTE", self.mut(
            lambda b: b["transacao"].update(fase_atual="CONFIRMAR")))

    def test_neg_kernel_66_e_delta_positivo(self):
        self.assertIn("KERNEL_DIVERGENTE", self.mut(
            lambda b: b["estados"].update(kernel="6.6")))
        self.assertIn("DELTA_NAO_ZERO", self.mut(
            lambda b: b["invariantes"]["monotonicidade"]
            ["delta_maximo_por_severidade"].update(ERROR=1)))

    def test_neg_implementacao_inventada(self):
        self.assertIn("IDEMPOTENCIA_INVENTADA", self.mut(
            lambda b: b["transacao"]["idempotencia"].update(implementada=True)))
        self.assertIn("ATOMICIDADE_INVENTADA", self.mut(
            lambda b: b["transacao"]["atomicidade"].update(provada=True)))

    def test_fixtures_negativas_falham_e_pass_passa(self):
        neg = sorted((LANE / "fixtures").glob("neg-*.json"))
        self.assertGreaterEqual(len(neg), 12)
        for f in neg:
            bundle = json.loads(f.read_text(encoding="utf-8"))
            self.assertNotEqual(validar_bundle(bundle), [], f.name)
        for f in sorted((LANE / "fixtures").glob("pass-*.json")):
            bundle = json.loads(f.read_text(encoding="utf-8"))
            self.assertEqual(validar_bundle(bundle), [], f.name)

    def test_cli_rc(self):
        checker = str(LANE / "checkpatch13_checker.py")
        ok = subprocess.run([sys.executable, "-B", checker],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("authorizes=false", ok.stdout)
        neg = subprocess.run(
            [sys.executable, "-B", checker, "--bundle",
             str(LANE / "fixtures/neg-contagem-zero.json")],
            capture_output=True, text=True)
        self.assertEqual(neg.returncode, 1)
        erro = subprocess.run(
            [sys.executable, "-B", checker, "--bundle", "/inexistente.json"],
            capture_output=True, text=True)
        self.assertEqual(erro.returncode, 2)


if __name__ == "__main__":
    unittest.main()
