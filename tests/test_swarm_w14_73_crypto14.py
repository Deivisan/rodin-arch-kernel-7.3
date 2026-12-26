"""Testes w14-73-crypto14: crypto ARM64 CE/SVE + dm-crypt/fscrypt.

Offline, stdlib. NAO-FLASHABLE/NO_GO_CRYPTO14, prova_hw=0,
authorizes=false; presenca CE/SVE null, sem aceleracao/benchmark
alegado, sem chave real. Fail-closed: vazio/"false"/bool-como-int/
negativo/authorizes!=false/prova_hw!=0/aceleracao reprovam.
"""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w14-73-crypto14"
sys.path.insert(0, str(LANE_DIR))


def _load(name):
    spec = importlib.util.spec_from_file_location(
        name, LANE_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


modelo = _load("crypto14_modelo")
gen = _load("crypto14_gen")
checker = _load("crypto14_checker")


def mut(bundle, caminho, valor):
    return checker.apply_mutation(
        bundle, {"op": "set", "caminho": caminho, "valor": valor})


class TestCrypto14(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = checker.load_bundle()

    def test_bundle_em_disco_passa_no_go(self):
        self.assertEqual(checker.check(self.bundle), [])
        for doc in self.bundle.values():
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_CRYPTO14")
            self.assertIs(doc["authorizes"], False)
            self.assertEqual(doc["prova_hw"], 0)

    def test_gen_igual_aos_arquivos(self):
        self.assertEqual(gen.build_bundle(), self.bundle)
        for chave, nome in gen.FILES.items():
            self.assertEqual((LANE_DIR / nome).read_text(),
                             gen.render(gen.build_bundle()[chave]))

    def test_presenca_ce_sve_null_honesto(self):
        for x in self.bundle["extensoes"]["extensoes"]:
            self.assertIsNone(x["presente_rodin"])
            self.assertIs(x["provado_rodin"], False)
            self.assertIsNone(x["benchmark"])
            self.assertIsNone(x["throughput"])

    def test_matriz_sem_desempenho_nem_selecao(self):
        mat = self.bundle["matriz"]
        self.assertIsNone(mat["algoritmo_selecionado_rodin"])
        self.assertIsNone(mat["caminho_selecionado_rodin"])
        self.assertGreaterEqual(len(mat["matriz"]), 8)
        for linha in mat["matriz"]:
            self.assertIsNone(linha["desempenho"])
            self.assertIs(linha["selecionado_rodin"], False)

    def test_dmcrypt_fscrypt_sem_chave_nem_ativacao(self):
        dm, fs = self.bundle["dmcrypt"], self.bundle["fscrypt"]
        self.assertIsNone(dm["chave"])
        self.assertIsNone(fs["chave_mestra"])
        self.assertIs(dm["habilitado_rodin"], False)
        self.assertIs(fs["habilitado_rodin"], False)
        self.assertIsNone(dm["chave_bits_selecionado"])
        self.assertEqual(dm["etapas"], modelo.ETAPAS_DMCRYPT)
        self.assertEqual(fs["etapas"], modelo.ETAPAS_FSCRYPT)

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
        erros = checker.check(mut(self.bundle, "extensoes.authorizes",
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
                mut(self.bundle, "extensoes.prova_hw", valor))
            self.assertIn("PROVA_HW_INVENTADA", erros, repr(valor))

    def test_notas_vazias_e_contrabando_reprovam(self):
        for notas in ("", "   ", "aceleracao comprovada",
                      "material " + "ab" * 20):
            erros = checker.check(
                mut(self.bundle, "extensoes.notas", notas))
            self.assertIn("CONTRABANDO_TEXTO_LIVRE", erros, notas[:20])

    def test_aceleracao_e_benchmark_alegados_reprovam(self):
        erros = checker.check(mut(
            self.bundle, "extensoes.aceleracao_alegada", True))
        self.assertIn("ACELERACAO_ALEGADA_SEM_PROVA", erros)
        erros = checker.check(mut(
            self.bundle, "extensoes.extensoes.0.benchmark", 10))
        self.assertIn("BENCHMARK_INVENTADO", erros)

    def test_presenca_true_e_false_reprovam(self):
        for valor in (True, False):
            erros = checker.check(mut(
                self.bundle, "extensoes.extensoes.0.presente_rodin",
                valor))
            self.assertIn("PRESENCA_CE_SVE_AFIRMADA_SEM_PROVA", erros)

    def test_chave_nao_nula_reprova(self):
        erros = checker.check(mut(self.bundle, "dmcrypt.chave", "x"))
        self.assertIn("CHAVE_REAL_PRESENTE", erros)
        erros = checker.check(
            mut(self.bundle, "fscrypt.chave_mestra", "x"))
        self.assertIn("CHAVE_REAL_PRESENTE", erros)

    def test_habilitar_crypto_e_fallback_reprovam(self):
        erros = checker.check(
            mut(self.bundle, "dmcrypt.habilitado_rodin", True))
        self.assertIn("CRYPTO_HABILITADO_SEM_PROVA", erros)
        erros = checker.check(mut(
            self.bundle, "fscrypt.fallback_plaintext_permitido", True))
        self.assertIn("FALLBACK_PLAINTEXT_PERMITIDO", erros)

    def test_campo_extra_e_ausente_reprovam(self):
        b = copy.deepcopy(self.bundle)
        b["extensoes"]["extra"] = 1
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
        self.assertTrue(modelo.chave_bits_valido(256))
        self.assertFalse(modelo.chave_bits_valido(True))
        self.assertFalse(modelo.chave_bits_valido(64))

    def test_bundle_vazio_reprova(self):
        self.assertEqual(checker.check({}), ["BUNDLE_INCOMPLETO"])
        self.assertEqual(checker.check(None), ["BUNDLE_INCOMPLETO"])

    def test_cli_checker_e_fixture(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "crypto14_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        saida = json.loads(ok.stdout)
        self.assertEqual(saida["resultado"], "PASS_NO_GO")
        self.assertIs(saida["authorizes"], False)
        self.assertIs(saida["aceleracao_alegada"], False)
        fx = sorted((LANE_DIR / "fixtures").glob("*.json"))[0]
        bad = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "crypto14_checker.py"),
             "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)


if __name__ == "__main__":
    unittest.main()
