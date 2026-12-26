"""Testes w9-73-rng9: HW RNG/entropy offline, qualidade nunca alegada."""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab/swarm/w9-73-rng9"
sys.path.insert(0, str(LANE_DIR))
spec = importlib.util.spec_from_file_location(
    "rng9_checker", LANE_DIR / "rng9_checker.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
from rng9_modelo import (ETAPAS_JITTER, FONTES, PROIBIDAS, TESTES_SAUDE,
                         credito_permitido)


class Rng9Test(unittest.TestCase):
    def setUp(self):
        self.bundle = checker.load_bundle()

    def erros(self, mut):
        return checker.check(checker.apply_mutation(self.bundle, mut))

    def test_bundle_pass_no_go(self):
        self.assertEqual(checker.check(self.bundle), [])

    def test_todos_docs_nao_flashable_hw_zero(self):
        for doc in self.bundle.values():
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_RNG9")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            for k in ("flashable", "authorizes_flash", "authorizes_probe",
                      "authorizes_write", "qualidade_alegada"):
                self.assertIs(doc[k], False, k)
            self.assertEqual(doc["credito_atual_bits"], 0)

    def test_qualidade_nunca_alegada(self):
        for f in self.bundle["fontes"]["fontes"]:
            self.assertIsNone(f["qualidade_bits_por_byte"])
            self.assertIsNone(f["min_entropy"])
            self.assertIsNone(f["presente_rodin"])
            self.assertIs(f["provado_rodin"], False)
            self.assertEqual(f["credito_atual_bits"], 0)
        self.assertIsNone(self.bundle["fontes"]["trng_presente_rodin"])
        self.assertIsNone(self.bundle["fontes"]["trng_interface_rodin"])
        self.assertIsNone(self.bundle["jitter"]["min_entropy_assumida"])

    def test_fontes_taxonomia_exata_rtc_nao_creditavel(self):
        got = [(f["codigo"], f["papel"], f["creditavel_apos_validacao"])
               for f in self.bundle["fontes"]["fontes"]]
        self.assertEqual(got, FONTES)
        rtc = self.bundle["fontes"]["fontes"][-1]
        self.assertEqual(rtc["codigo"], "rtc_clock")
        self.assertIs(rtc["creditavel_apos_validacao"], False)

    def test_jitter_desenho_nao_habilitado_nem_unica(self):
        j = self.bundle["jitter"]
        self.assertIs(j["habilitado_rodin"], False)
        self.assertIs(j["unica_fonte_permitida"], False)
        self.assertIs(j["validacao_presente"], False)
        self.assertIsNone(j["osr_selecionado"])
        self.assertIsNone(j["amostras_por_bloco"])
        self.assertEqual(j["etapas"], ETAPAS_JITTER)
        self.assertEqual(j["etapas"][-1], "falha_bloqueia_credito")

    def test_saude_limiar_null_falha_bloqueia_sem_bypass(self):
        s = self.bundle["saude"]
        self.assertIs(s["condicionamento_aumenta_entropia"], False)
        self.assertIs(s["saida_bits_e_entropia"], False)
        self.assertEqual([(t["codigo"], t["acao_em_falha"])
                          for t in s["testes"]], TESTES_SAUDE)
        for t in s["testes"]:
            self.assertIsNone(t["limiar"])
            self.assertIsNone(t["resultado_rodin"])
            self.assertIs(t["executado_rodin"], False)
            self.assertIs(t["bypass_permitido"], False)

    def test_proibicoes_completas_bloqueadas(self):
        p = self.bundle["proibicoes"]["proibidas"]
        self.assertEqual([x["codigo"] for x in p], PROIBIDAS)
        self.assertGreaterEqual(len(p), 12)
        self.assertTrue(all(x["bloqueada"] is True for x in p))

    def test_credito_permitido_fail_closed(self):
        self.assertEqual(credito_permitido(False, 256), 0)
        self.assertEqual(credito_permitido(None, 256), 0)
        self.assertEqual(credito_permitido("true", 256), 0)
        self.assertEqual(credito_permitido(True, None), 0)
        self.assertEqual(credito_permitido(True, True), 0)
        self.assertEqual(credito_permitido(True, -1), 0)
        self.assertEqual(credito_permitido(True, 128), 128)

    def test_fixtures_negativas_todas_fail_codigo_esperado(self):
        fixtures = sorted((LANE_DIR / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for path in fixtures:
            fx = json.loads(path.read_text())
            with self.subTest(fixture=path.name):
                self.assertIs(fx["authorizes_flash"], False)
                self.assertIs(fx["authorizes_probe"], False)
                self.assertIs(fx["authorizes_write"], False)
                erros = self.erros(fx["mutacao"])
                self.assertIn(fx["codigo_esperado"], erros)

    def test_mutacao_credito_e_qualidade(self):
        self.assertIn("CREDITO_ENTROPIA_SEM_VALIDACAO", self.erros(
            {"op": "set", "caminho": "fontes.credito_atual_bits",
             "valor": 1}))
        self.assertIn("QUALIDADE_BITS_POR_BYTE_ALEGADA", self.erros(
            {"op": "set",
             "caminho": "fontes.fontes.0.qualidade_bits_por_byte",
             "valor": 0.5}))

    def test_mutacao_bool_int_nao_passa(self):
        for caminho, valor in (("fontes.prova_hw", False),
                               ("fontes.credito_atual_bits", False),
                               ("jitter.osr_candidatos.0", True),
                               ("fontes.authorizes_flash", 0)):
            with self.subTest(caminho=caminho):
                self.assertTrue(self.erros(
                    {"op": "set", "caminho": caminho, "valor": valor}))

    def test_bundle_incompleto_e_doc_invalido(self):
        b = copy.deepcopy(self.bundle); del b["jitter"]
        self.assertEqual(checker.check(b), ["BUNDLE_INCOMPLETO"])
        b = copy.deepcopy(self.bundle); b["fontes"] = []
        self.assertEqual(checker.check(b), ["DOC_INVALIDO"])
        self.assertEqual(checker.check(None), ["BUNDLE_INCOMPLETO"])

    def test_campo_extra_e_remocao_proibida(self):
        self.assertIn("CAMPO_DESCONHECIDO", self.erros(
            {"op": "set", "caminho": "jitter.extra", "valor": 1}))
        erros = self.erros(
            {"op": "remove_where", "caminho": "proibicoes.proibidas",
             "campo": "codigo", "valor": "BYPASS_TESTE_DE_SAUDE"})
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_BYPASS_SEM_PROIBICAO", erros)

    def test_cli_pass_e_fixture_fail(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "rng9_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        out = json.loads(ok.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["rng_rodin_proven"], False)
        self.assertIs(out["qualidade_alegada"], False)
        self.assertEqual(out["credito_atual_bits"], 0)
        fx = sorted((LANE_DIR / "fixtures").glob("*.json"))[0]
        bad = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "rng9_checker.py"),
             "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        self.assertEqual(json.loads(bad.stdout)["resultado"], "FAIL")

    def test_cli_fixture_inexistente_rc2_sem_autorizar(self):
        r = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "rng9_checker.py"),
             "--fixture", str(LANE_DIR / "fixtures/nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIs(json.loads(r.stdout)["authorizes_flash"], False)

    def test_doc_e_readme_declaram_travas(self):
        for rel in ("docs/swarm/w9-73-rng9.md",
                    "lab/swarm/w9-73-rng9/README.md"):
            texto = (ROOT / rel).read_text()
            for termo in ("NAO-FLASHABLE", "NO_GO_RNG9", "prova_hw=0",
                          "authorizes_flash"):
                self.assertIn(termo, texto, f"{rel}: {termo}")

    def test_scan_limpo_sem_ip_home_segredo_pyc(self):
        proibido = ("10"+"0.", "/" + "home/", "BEGIN " + "PRIVATE",
                    "pass" + "word", "sec" + "ret")
        for path in list(LANE_DIR.rglob("*")) + [ROOT / "docs/swarm/w9-73-rng9.md"]:
            if path.is_file():
                self.assertNotEqual(path.suffix, ".py"+"c", str(path))
                texto = path.read_text(errors="ignore")
                for termo in proibido:
                    self.assertNotIn(termo, texto, f"{path}: {termo}")


if __name__ == "__main__":
    unittest.main()
