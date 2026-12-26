"""Testes w15-73-ima15: IMA/EVM integridade como desenho.

Offline, stdlib. NAO-FLASHABLE/NO_GO_IMA15, prova_hw=0,
authorizes=false; presenca IMA/EVM null, sem medicao/appraisal
alegado, hash null. Fail-closed: vazio/"false"/bool-como-int/
negativo/authorizes!=false/prova_hw!=0/medicao reprovam.
"""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w15-73-ima15"
sys.path.insert(0, str(LANE_DIR))


def _load(name):
    spec = importlib.util.spec_from_file_location(
        name, LANE_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


modelo = _load("ima15_modelo")
gen = _load("ima15_gen")
checker = _load("ima15_checker")


def mut(bundle, caminho, valor):
    return checker.apply_mutation(
        bundle, {"op": "set", "caminho": caminho, "valor": valor})


class TestIma15(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = checker.load_bundle()

    def test_bundle_em_disco_passa_no_go(self):
        self.assertEqual(checker.check(self.bundle), [])
        for doc in self.bundle.values():
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_IMA15")
            self.assertIs(doc["authorizes"], False)
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["prova_hw"], 0)

    def test_gen_igual_aos_arquivos(self):
        self.assertEqual(gen.build_bundle(), self.bundle)
        for chave, nome in gen.FILES.items():
            self.assertEqual((LANE_DIR / nome).read_text(),
                             gen.render(gen.build_bundle()[chave]))

    def test_presenca_ima_evm_null_honesto(self):
        comps = self.bundle["componentes"]["componentes"]
        self.assertGreaterEqual(len(comps), 12)
        for x in comps:
            self.assertIsNone(x["presente_rodin"])
            self.assertIs(x["provado_rodin"], False)
            self.assertIs(x["medicao_alegada"], False)

    def test_hash_assinatura_pcr_null_em_toda_lane(self):
        for x in self.bundle["componentes"]["componentes"]:
            self.assertIsNone(x["hash"])
            self.assertIsNone(x["assinatura"])
            self.assertIsNone(x["valor_pcr"])
        for linha in self.bundle["matriz"]["matriz"]:
            self.assertIsNone(linha["hash"])
            self.assertIsNone(linha["medicao"])
        for chave in ("ima", "evm"):
            self.assertIsNone(self.bundle[chave]["hash"])
            self.assertIsNone(self.bundle[chave]["assinatura"])

    def test_matriz_sem_selecao_nem_medicao(self):
        mat = self.bundle["matriz"]
        self.assertIsNone(mat["politica_selecionada_rodin"])
        self.assertIsNone(mat["hash_algo_selecionado_rodin"])
        self.assertIsNone(mat["template_selecionado_rodin"])
        self.assertGreaterEqual(len(mat["matriz"]), 8)
        for linha in mat["matriz"]:
            self.assertIs(linha["selecionado_rodin"], False)
            self.assertIs(linha["provado_rodin"], False)

    def test_ima_sem_politica_lista_nem_ativacao(self):
        ima = self.bundle["ima"]
        self.assertIs(ima["habilitado_rodin"], False)
        self.assertIsNone(ima["politica_carregada"])
        self.assertIsNone(ima["lista_medicoes"])
        self.assertIsNone(ima["modo_appraisal_selecionado"])
        self.assertIsNone(ima["xattr_security_ima"])
        self.assertIs(ima["bypass_permitido"], False)
        self.assertEqual(ima["etapas"], modelo.ETAPAS_IMA)

    def test_evm_sem_chave_xattr_nem_ativacao(self):
        evm = self.bundle["evm"]
        self.assertIs(evm["habilitado_rodin"], False)
        self.assertIsNone(evm["chave_hmac"])
        self.assertIsNone(evm["chave_assinatura"])
        self.assertIsNone(evm["xattr_security_evm"])
        self.assertIs(evm["bypass_permitido"], False)
        self.assertEqual(evm["etapas"], modelo.ETAPAS_EVM)

    def test_fixtures_todas_fail_com_codigo(self):
        fixtures = sorted((LANE_DIR / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for path in fixtures:
            fx = json.loads(path.read_text())
            self.assertIs(fx["authorizes"], False, path.name)
            self.assertIs(fx["authorizes_flash"], False, path.name)
            erros = checker.check(
                checker.apply_mutation(self.bundle, fx["mutacao"]))
            self.assertIn(fx["codigo_esperado"], erros, path.name)

    def test_authorizes_string_false_reprova(self):
        erros = checker.check(mut(self.bundle, "componentes.authorizes",
                                  "false"))
        self.assertIn("AUTORIZA_GENERICO", erros)

    def test_authorizes_true_zero_e_vazio_reprovam(self):
        for valor in (True, 0, 1, None, ""):
            erros = checker.check(
                mut(self.bundle, "matriz.authorizes", valor))
            self.assertIn("AUTORIZA_GENERICO", erros, repr(valor))

    def test_prova_hw_bool_negativo_e_um_reprovam(self):
        for valor in (True, False, -1, 1, "0", None):
            erros = checker.check(
                mut(self.bundle, "componentes.prova_hw", valor))
            self.assertIn("PROVA_HW_INVENTADA", erros, repr(valor))

    def test_notas_vazias_e_contrabando_reprovam(self):
        for notas in ("", "   ", "medicao comprovada",
                      "material " + "ab" * 20):
            erros = checker.check(
                mut(self.bundle, "componentes.notas", notas))
            self.assertIn("CONTRABANDO_TEXTO_LIVRE", erros, notas[:20])

    def test_medicao_e_appraisal_alegados_reprovam(self):
        erros = checker.check(mut(
            self.bundle, "componentes.medicao_alegada", True))
        self.assertIn("MEDICAO_ALEGADA_SEM_PROVA", erros)
        erros = checker.check(mut(
            self.bundle, "ima.appraisal_alegado", True))
        self.assertIn("APPRAISAL_ALEGADO_SEM_PROVA", erros)

    def test_presenca_true_e_false_reprovam(self):
        for valor in (True, False):
            erros = checker.check(mut(
                self.bundle,
                "componentes.componentes.0.presente_rodin", valor))
            self.assertIn("PRESENCA_IMA_EVM_AFIRMADA_SEM_PROVA", erros)

    def test_hash_e_lista_nao_nulos_reprovam(self):
        erros = checker.check(mut(self.bundle, "ima.hash", "x"))
        self.assertIn("HASH_INVENTADO", erros)
        erros = checker.check(mut(self.bundle, "ima.lista_medicoes", []))
        self.assertIn("MEDICAO_INVENTADA", erros)
        erros = checker.check(mut(self.bundle, "ima.valor_pcr", 0))
        self.assertIn("VALOR_PCR_INVENTADO", erros)

    def test_selecao_e_enforce_reprovam(self):
        erros = checker.check(mut(
            self.bundle, "ima.modo_appraisal_selecionado", "enforce"))
        self.assertIn("SELECAO_RODIN_SEM_PROVA", erros)
        erros = checker.check(mut(
            self.bundle, "matriz.hash_algo_selecionado_rodin", "sha256"))
        self.assertIn("SELECAO_RODIN_SEM_PROVA", erros)

    def test_habilitar_e_bypass_reprovam(self):
        erros = checker.check(
            mut(self.bundle, "ima.habilitado_rodin", True))
        self.assertIn("IMA_EVM_HABILITADO_SEM_PROVA", erros)
        erros = checker.check(
            mut(self.bundle, "evm.bypass_permitido", True))
        self.assertIn("BYPASS_APPRAISAL_PERMITIDO", erros)

    def test_chave_e_xattr_nao_nulos_reprovam(self):
        erros = checker.check(mut(self.bundle, "evm.chave_hmac", "x"))
        self.assertIn("CHAVE_REAL_PRESENTE", erros)
        erros = checker.check(
            mut(self.bundle, "evm.xattr_security_evm", "x"))
        self.assertIn("XATTR_INTEGRIDADE_INVENTADO", erros)

    def test_campo_extra_e_ausente_reprovam(self):
        b = copy.deepcopy(self.bundle)
        b["componentes"]["extra"] = 1
        self.assertIn("CAMPO_DESCONHECIDO_OU_AUSENTE", checker.check(b))
        b = copy.deepcopy(self.bundle)
        del b["matriz"]["notas"]
        self.assertIn("CAMPO_DESCONHECIDO_OU_AUSENTE", checker.check(b))

    def test_helpers_modelo_fail_closed(self):
        self.assertFalse(modelo.alegacao_permitida(0, True))
        self.assertFalse(modelo.alegacao_permitida(True, True))
        self.assertFalse(modelo.alegacao_permitida(-1, True))
        self.assertFalse(modelo.alegacao_permitida("1", True))
        self.assertFalse(modelo.alegacao_permitida(1, "false"))
        self.assertTrue(modelo.alegacao_permitida(1, True))
        self.assertTrue(modelo.candidato_valido(
            "sha256", modelo.HASH_ALGOS_CANDIDATOS))
        self.assertFalse(modelo.candidato_valido(
            True, modelo.HASH_ALGOS_CANDIDATOS))
        self.assertFalse(modelo.candidato_valido(
            "md5", modelo.HASH_ALGOS_CANDIDATOS))

    def test_bundle_vazio_reprova(self):
        self.assertEqual(checker.check({}), ["BUNDLE_INCOMPLETO"])
        self.assertEqual(checker.check(None), ["BUNDLE_INCOMPLETO"])

    def test_cli_checker_e_fixture(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "ima15_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        saida = json.loads(ok.stdout)
        self.assertEqual(saida["resultado"], "PASS_NO_GO")
        self.assertIs(saida["authorizes"], False)
        self.assertIs(saida["medicao_alegada"], False)
        self.assertIs(saida["hash_real_presente"], False)
        fx = sorted((LANE_DIR / "fixtures").glob("*.json"))[0]
        bad = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "ima15_checker.py"),
             "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)


if __name__ == "__main__":
    unittest.main()
