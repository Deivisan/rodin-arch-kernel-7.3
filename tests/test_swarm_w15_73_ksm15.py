"""Testes w15-73-ksm15: KSM offline, presenca null, sem merge alegado."""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab/swarm/w15-73-ksm15"
sys.path.insert(0, str(LANE_DIR))
spec = importlib.util.spec_from_file_location(
    "ksm15_checker", LANE_DIR / "ksm15_checker.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
from ksm15_modelo import (ETAPAS, MECANISMOS, PARAMETROS, PROIBIDAS,
                          pode_habilitar_merge)


class Ksm15Test(unittest.TestCase):
    def setUp(self):
        self.bundle = checker.load_bundle()

    def erros(self, mut):
        return checker.check(checker.apply_mutation(self.bundle, mut))

    def test_bundle_pass_no_go(self):
        self.assertEqual(checker.check(self.bundle), [])

    def test_todos_docs_nao_flashable_hw_zero(self):
        for doc in self.bundle.values():
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_KSM15")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            for k in ("flashable", "authorizes_flash", "authorizes_probe",
                      "authorizes_write", "merge_alegado",
                      "presenca_alegada"):
                self.assertIs(doc[k], False, k)

    def test_presenca_e_config_null(self):
        mat = self.bundle["matriz"]
        for k in ("config_ksm_rodin", "config_ksm_advisor_rodin"):
            self.assertIsNone(mat[k], k)
        for m in mat["mecanismos"]:
            self.assertIsNone(m["presente_rodin"])
            self.assertIs(m["provado_rodin"], False)
            self.assertIsNone(m["paginas_mescladas_rodin"])

    def test_matriz_exata_opt_in_so_mergeable(self):
        got = [(m["codigo"], m["papel"], m["exige_opt_in_desenho"])
               for m in self.bundle["matriz"]["mecanismos"]]
        self.assertEqual(got, MECANISMOS)
        com_opt_in = [m["codigo"] for m in
                      self.bundle["matriz"]["mecanismos"]
                      if m["exige_opt_in_desenho"]]
        self.assertEqual(com_opt_in, ["mergeable_vma"])

    def test_desenho_nenhum_merge_alegado(self):
        d = self.bundle["desenho"]
        self.assertIs(d["run_habilitado_rodin"], False)
        self.assertIs(d["merge_realizado_rodin"], False)
        for k in ("processo_mergeable_rodin", "pages_shared_rodin",
                  "pages_sharing_rodin", "pages_unshared_rodin",
                  "pages_volatile_rodin", "full_scans_rodin",
                  "economia_memoria_bytes_rodin",
                  "custo_cpu_ksmscan_rodin", "escopo_selecionado"):
            self.assertIsNone(d[k], k)
        self.assertEqual(d["etapas"], ETAPAS)
        self.assertIn("avaliar_custo_cpu_e_cow", d["etapas"])
        self.assertEqual(d["etapas"][-1], "desabilitar_e_reverter")

    def test_parametros_null_scan_limitado_opt_in(self):
        par = self.bundle["parametros"]
        self.assertIs(par["scan_sem_limite_permitido"], False)
        self.assertIs(par["merge_sem_opt_in_permitido"], False)
        self.assertEqual([x["codigo"] for x in par["parametros"]],
                         PARAMETROS)
        for x in par["parametros"]:
            self.assertIsNone(x["valor_rodin"])
            self.assertIsNone(x["fonte_rodin"])
            self.assertIs(x["ajustado_rodin"], False)

    def test_proibicoes_completas_bloqueadas(self):
        p = self.bundle["proibicoes"]["proibidas"]
        self.assertEqual([x["codigo"] for x in p], PROIBIDAS)
        self.assertGreaterEqual(len(p), 12)
        self.assertTrue(all(x["bloqueada"] is True for x in p))

    def test_pode_habilitar_merge_fail_closed(self):
        self.assertIs(pode_habilitar_merge(False, False), False)
        self.assertIs(pode_habilitar_merge(True, False), False)
        self.assertIs(pode_habilitar_merge(False, True), False)
        self.assertIs(pode_habilitar_merge(None, True), False)
        self.assertIs(pode_habilitar_merge("true", True), False)
        self.assertIs(pode_habilitar_merge(1, 1), False)
        self.assertIs(pode_habilitar_merge(True, True), True)

    def test_fixtures_negativas_todas_fail_codigo_esperado(self):
        fixtures = sorted((LANE_DIR / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for path in fixtures:
            fx = json.loads(path.read_text())
            with self.subTest(fixture=path.name):
                self.assertIs(fx["authorizes_flash"], False)
                self.assertIs(fx["authorizes_probe"], False)
                self.assertIs(fx["authorizes_write"], False)
                self.assertIn(fx["codigo_esperado"], self.erros(fx["mutacao"]))

    def test_mutacao_merge_e_config(self):
        self.assertIn("MERGE_ALEGADO_SEM_PROVA", self.erros(
            {"op": "set", "caminho": "matriz.merge_alegado",
             "valor": True}))
        self.assertIn("CONFIG_KSM_AFIRMADA_SEM_DEFCONFIG", self.erros(
            {"op": "set", "caminho": "matriz.config_ksm_rodin",
             "valor": False}))
        self.assertIn("PAGES_SHARED_AFIRMADO_SEM_PROVA", self.erros(
            {"op": "set", "caminho": "desenho.pages_shared_rodin",
             "valor": 0}))

    def test_mutacao_bool_int_nao_passa(self):
        for caminho, valor in (("matriz.prova_hw", False),
                               ("desenho.pages_shared_rodin", True),
                               ("matriz.authorizes_flash", 0),
                               ("matriz.authorizes_probe", "false")):
            with self.subTest(caminho=caminho):
                self.assertTrue(self.erros(
                    {"op": "set", "caminho": caminho, "valor": valor}))

    def test_bundle_incompleto_e_doc_invalido(self):
        b = copy.deepcopy(self.bundle); del b["desenho"]
        self.assertEqual(checker.check(b), ["BUNDLE_INCOMPLETO"])
        b = copy.deepcopy(self.bundle); b["matriz"] = []
        self.assertEqual(checker.check(b), ["DOC_INVALIDO"])
        self.assertEqual(checker.check(None), ["BUNDLE_INCOMPLETO"])

    def test_campo_extra_e_remocao_proibida(self):
        self.assertIn("CAMPO_DESCONHECIDO", self.erros(
            {"op": "set", "caminho": "desenho.extra", "valor": 1}))
        erros = self.erros(
            {"op": "remove_where", "caminho": "proibicoes.proibidas",
             "campo": "codigo", "valor": "ALEGAR_MERGE_SEM_PROVA"})
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_MERGE_SEM_PROIBICAO", erros)

    def test_cli_pass_e_fixture_fail(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "ksm15_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        out = json.loads(ok.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["merge_alegado"], False)
        self.assertIs(out["presenca_alegada"], False)
        self.assertIs(out["pode_habilitar_merge"], False)
        fx = sorted((LANE_DIR / "fixtures").glob("*.json"))[0]
        bad = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "ksm15_checker.py"),
             "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        self.assertEqual(json.loads(bad.stdout)["resultado"], "FAIL")

    def test_cli_fixture_inexistente_rc2_sem_autorizar(self):
        r = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "ksm15_checker.py"),
             "--fixture", str(LANE_DIR / "fixtures/nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIs(json.loads(r.stdout)["authorizes_flash"], False)

    def test_doc_e_readme_declaram_travas(self):
        for rel in ("docs/swarm/w15-73-ksm15.md",
                    "lab/swarm/w15-73-ksm15/README.md"):
            texto = (ROOT / rel).read_text()
            for termo in ("NAO-FLASHABLE", "NO_GO_KSM15", "prova_hw=0",
                          "authorizes_flash"):
                self.assertIn(termo, texto, f"{rel}: {termo}")

    def test_scan_limpo_sem_ip_home_segredo_pyc(self):
        proibido = ("10" + "0.", "/" + "home/", "BEGIN " + "PRIVATE",
                    "pass" + "word", "sec" + "ret")
        alvos = list(LANE_DIR.rglob("*")) + \
            [ROOT / "docs/swarm/w15-73-ksm15.md",
             ROOT / "tests/test_swarm_w15_73_ksm15.py"]
        for path in alvos:
            if path.is_file():
                self.assertNotEqual(path.suffix, ".py" + "c", str(path))
                texto = path.read_text(errors="ignore")
                for termo in proibido:
                    self.assertNotIn(termo, texto, f"{path}: {termo}")


if __name__ == "__main__":
    unittest.main()
