"""Testes w15-73-keyring15: kernel keyring (tipos/keyrings/confianca).

Offline, stdlib. NAO-FLASHABLE/NO_GO_KEYRING15, prova_hw=0,
authorizes=false; presenca/config null, sem chave/cert/serial
alegado. Fail-closed: vazio/"false"/bool-como-int/negativo/
authorizes!=false/prova_hw!=0/chave/cert reprovam.
"""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w15-73-keyring15"
sys.path.insert(0, str(LANE_DIR))


def _load(name):
    spec = importlib.util.spec_from_file_location(
        name, LANE_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


modelo = _load("keyring15_modelo")
gen = _load("keyring15_gen")
checker = _load("keyring15_checker")


def mut(bundle, caminho, valor):
    return checker.apply_mutation(
        bundle, {"op": "set", "caminho": caminho, "valor": valor})


class TestKeyring15(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = checker.load_bundle()

    def test_bundle_em_disco_passa_no_go(self):
        self.assertEqual(checker.check(self.bundle), [])
        for doc in self.bundle.values():
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_KEYRING15")
            self.assertIs(doc["authorizes"], False)
            self.assertEqual(doc["prova_hw"], 0)

    def test_gen_igual_aos_arquivos(self):
        self.assertEqual(gen.build_bundle(), self.bundle)
        for chave, nome in gen.FILES.items():
            self.assertEqual((LANE_DIR / nome).read_text(),
                             gen.render(gen.build_bundle()[chave]))

    def test_presenca_e_config_null_honesto(self):
        self.assertGreaterEqual(len(self.bundle["tipos"]["tipos"]), 12)
        for x in self.bundle["tipos"]["tipos"]:
            self.assertIsNone(x["presente_rodin"])
            self.assertIsNone(x["config_valor_rodin"])
            self.assertIs(x["provado_rodin"], False)
            self.assertIsNone(x["material"])
            self.assertIsNone(x["serial_rodin"])

    def test_matriz_sem_material_nem_selecao(self):
        mat = self.bundle["matriz"]
        self.assertIsNone(mat["tipo_selecionado_rodin"])
        self.assertIsNone(mat["keyring_selecionado_rodin"])
        self.assertGreaterEqual(len(mat["matriz"]), 8)
        for linha in mat["matriz"]:
            self.assertIsNone(linha["material"])
            self.assertIsNone(linha["serial_rodin"])
            self.assertIs(linha["selecionado_rodin"], False)

    def test_ciclo_confianca_sem_material_nem_ativacao(self):
        ciclo, conf = self.bundle["ciclo"], self.bundle["confianca"]
        self.assertIsNone(ciclo["chave"])
        self.assertIsNone(conf["certificado"])
        self.assertIsNone(conf["chave_confiavel"])
        self.assertIs(ciclo["habilitado_rodin"], False)
        self.assertIs(conf["habilitado_rodin"], False)
        self.assertIs(conf["assinatura_modulo_alegada"], False)
        self.assertIsNone(ciclo["quota_selecionada"])
        self.assertEqual(ciclo["etapas"], modelo.ETAPAS_CICLO)
        self.assertEqual(conf["etapas"], modelo.ETAPAS_CONFIANCA)

    def test_fixtures_todas_fail_com_codigo(self):
        fixtures = sorted((LANE_DIR / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for path in fixtures:
            fx = json.loads(path.read_text())
            self.assertIs(fx["authorizes"], False, path.name)
            erros = checker.check(
                checker.apply_mutation(self.bundle, fx["mutacao"]))
            self.assertIn(fx["codigo_esperado"], erros, path.name)

    def test_authorizes_string_false_reprova(self):
        erros = checker.check(mut(self.bundle, "tipos.authorizes",
                                  "false"))
        self.assertIn("AUTORIZA_GENERICO", erros)

    def test_authorizes_true_e_zero_reprovam(self):
        for valor in (True, 0, 1, None, ""):
            erros = checker.check(
                mut(self.bundle, "matriz.authorizes", valor))
            self.assertIn("AUTORIZA_GENERICO", erros, repr(valor))

    def test_prova_hw_bool_negativo_e_um_reprovam(self):
        for valor in (True, False, -1, 1, "0", None):
            erros = checker.check(
                mut(self.bundle, "tipos.prova_hw", valor))
            self.assertIn("PROVA_HW_INVENTADA", erros, repr(valor))

    def test_notas_vazias_e_contrabando_reprovam(self):
        for notas in ("", "   ", "keyring presente no rodin",
                      "material " + "ab" * 20):
            erros = checker.check(
                mut(self.bundle, "tipos.notas", notas))
            self.assertIn("CONTRABANDO_TEXTO_LIVRE", erros, notas[:20])

    def test_presenca_true_e_false_reprovam(self):
        for valor in (True, False):
            erros = checker.check(mut(
                self.bundle, "tipos.tipos.0.presente_rodin", valor))
            self.assertIn("PRESENCA_KEYRING_AFIRMADA_SEM_PROVA", erros)

    def test_config_e_serial_alegados_reprovam(self):
        erros = checker.check(mut(
            self.bundle, "tipos.tipos.0.config_valor_rodin", "y"))
        self.assertIn("CONFIG_KEYRING_AFIRMADA_SEM_PROVA", erros)
        erros = checker.check(mut(
            self.bundle, "tipos.tipos.0.serial_rodin", 1))
        self.assertIn("SERIAL_ALEGADO_SEM_PROVA", erros)

    def test_chave_e_cert_nao_nulos_reprovam(self):
        erros = checker.check(mut(self.bundle, "ciclo.chave", "x"))
        self.assertIn("CHAVE_REAL_PRESENTE", erros)
        erros = checker.check(
            mut(self.bundle, "confianca.certificado", "x"))
        self.assertIn("CERTIFICADO_PRESENTE", erros)

    def test_habilitar_e_acesso_sem_permissao_reprovam(self):
        erros = checker.check(
            mut(self.bundle, "ciclo.habilitado_rodin", True))
        self.assertIn("KEYRING_HABILITADO_SEM_PROVA", erros)
        erros = checker.check(mut(
            self.bundle,
            "ciclo.acesso_sem_permissao_permitido", True))
        self.assertIn("ACESSO_SEM_PERMISSAO_PERMITIDO", erros)

    def test_assinatura_e_confianca_alegadas_reprovam(self):
        erros = checker.check(mut(
            self.bundle, "confianca.assinatura_modulo_alegada", True))
        self.assertIn("ASSINATURA_MODULO_ALEGADA_SEM_PROVA", erros)
        erros = checker.check(mut(
            self.bundle, "confianca.keyring_confianca_rodin", "x"))
        self.assertIn("KEYRING_CONFIANCA_ALEGADO_SEM_PROVA", erros)

    def test_campo_extra_e_ausente_reprovam(self):
        b = copy.deepcopy(self.bundle)
        b["tipos"]["extra"] = 1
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
        self.assertTrue(modelo.quota_valida(200))
        self.assertFalse(modelo.quota_valida(True))
        self.assertFalse(modelo.quota_valida(7))

    def test_bundle_vazio_reprova(self):
        self.assertEqual(checker.check({}), ["BUNDLE_INCOMPLETO"])
        self.assertEqual(checker.check(None), ["BUNDLE_INCOMPLETO"])

    def test_cli_checker_e_fixture(self):
        ok = subprocess.run(
            [sys.executable, "-B",
             str(LANE_DIR / "keyring15_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        saida = json.loads(ok.stdout)
        self.assertEqual(saida["resultado"], "PASS_NO_GO")
        self.assertIs(saida["authorizes"], False)
        self.assertIs(saida["chave_real_presente"], False)
        self.assertIs(saida["certificado_presente"], False)
        fx = sorted((LANE_DIR / "fixtures").glob("*.json"))[0]
        bad = subprocess.run(
            [sys.executable, "-B",
             str(LANE_DIR / "keyring15_checker.py"),
             "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)


if __name__ == "__main__":
    unittest.main()
