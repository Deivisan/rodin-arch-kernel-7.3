"""Testes w15-73-damon15: DAMON/DAMOS offline, presenca null."""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab/swarm/w15-73-damon15"
sys.path.insert(0, str(LANE_DIR))
spec = importlib.util.spec_from_file_location(
    "damon15_checker", LANE_DIR / "damon15_checker.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
from damon15_modelo import (COMPONENTES, ETAPAS, LIMITES, PROIBIDAS,
                            pode_aplicar_acao, pode_monitorar)


class Damon15Test(unittest.TestCase):
    def setUp(self):
        self.bundle = checker.load_bundle()

    def erros(self, mut):
        return checker.check(checker.apply_mutation(self.bundle, mut))

    def test_bundle_pass_no_go(self):
        self.assertEqual(checker.check(self.bundle), [])

    def test_todos_docs_nao_flashable_hw_zero(self):
        for doc in self.bundle.values():
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_DAMON15")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            for k in ("flashable", "authorizes_flash", "authorizes_probe",
                      "authorizes_write", "monitoramento_alegado",
                      "presenca_alegada"):
                self.assertIs(doc[k], False, k)

    def test_presenca_e_config_null(self):
        mat = self.bundle["matriz"]
        for k in ("config_damon_rodin", "config_damon_vaddr_rodin",
                  "config_damon_paddr_rodin", "config_damon_sysfs_rodin",
                  "config_damon_reclaim_rodin",
                  "config_damon_lru_sort_rodin"):
            self.assertIsNone(mat[k], k)
        for m in mat["componentes"]:
            self.assertIsNone(m["presente_rodin"])
            self.assertIs(m["provado_rodin"], False)
            self.assertIsNone(m["contextos_rodin"])
            self.assertIsNone(m["regioes_rodin"])

    def test_matriz_exata_acao_so_damos_reclaim_lru(self):
        got = [(m["codigo"], m["papel"], m["aplica_acao_desenho"])
               for m in self.bundle["matriz"]["componentes"]]
        self.assertEqual(got, COMPONENTES)
        com_acao = [m["codigo"] for m in
                    self.bundle["matriz"]["componentes"]
                    if m["aplica_acao_desenho"]]
        self.assertEqual(com_acao, ["damos_esquemas", "damon_reclaim",
                                    "damon_lru_sort"])

    def test_desenho_nada_criado_iniciado_aplicado(self):
        d = self.bundle["desenho"]
        for k in ("monitoramento_criado_rodin", "kdamond_iniciado_rodin",
                  "esquema_aplicado_rodin"):
            self.assertIs(d[k], False, k)
        for k in ("contexto_rodin", "alvo_pid_rodin",
                  "sampling_interval_us", "aggregation_interval_us",
                  "regions_update_interval_us", "min_region_sz",
                  "max_region_sz", "acao_padrao", "quota_ms"):
            self.assertIsNone(d[k], k)
        self.assertEqual(d["etapas"], ETAPAS)
        self.assertLess(d["etapas"].index("amostrar_e_agregar_sem_bloquear"),
                        d["etapas"].index("aplicar_acao_damos_se_autorizado"))
        self.assertEqual(d["etapas"][-1], "parar_kdamond_e_limpar")

    def test_limites_null_sobrecarga_e_acao_com_registro(self):
        lim = self.bundle["limites"]
        self.assertIs(lim["sobrecarga_sem_registro_permitida"], False)
        self.assertIs(lim["acao_sem_registro_permitida"], False)
        self.assertEqual([x["codigo"] for x in lim["limites"]], LIMITES)
        for x in lim["limites"]:
            self.assertIsNone(x["valor_rodin"])
            self.assertIsNone(x["fonte_rodin"])
            self.assertIs(x["ajustado_rodin"], False)

    def test_proibicoes_completas_bloqueadas(self):
        p = self.bundle["proibicoes"]["proibidas"]
        self.assertEqual([x["codigo"] for x in p], PROIBIDAS)
        self.assertGreaterEqual(len(p), 12)
        self.assertTrue(all(x["bloqueada"] is True for x in p))

    def test_pode_monitorar_e_aplicar_fail_closed(self):
        for args in ((False, False), (True, False), (False, True),
                     (None, True), ("true", True), (1, 1)):
            self.assertIs(pode_monitorar(*args), False, args)
        self.assertIs(pode_monitorar(True, True), True)
        for args in ((False, False, False), (True, True, False),
                     (True, False, True), (False, True, True),
                     (1, 1, 1), (True, True, "true")):
            self.assertIs(pode_aplicar_acao(*args), False, args)
        self.assertIs(pode_aplicar_acao(True, True, True), True)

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

    def test_mutacao_monitoramento_e_config(self):
        self.assertIn("MONITORAMENTO_ALEGADO_SEM_PROVA", self.erros(
            {"op": "set", "caminho": "matriz.monitoramento_alegado",
             "valor": True}))
        self.assertIn("CONFIG_DAMON_AFIRMADA_SEM_DEFCONFIG", self.erros(
            {"op": "set", "caminho": "matriz.config_damon_rodin",
             "valor": False}))

    def test_mutacao_bool_int_nao_passa(self):
        for caminho, valor in (("matriz.prova_hw", False),
                               ("desenho.alvo_pid_rodin", True),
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

    def test_campo_extra_e_remocao_proibida_cross(self):
        self.assertIn("CAMPO_DESCONHECIDO", self.erros(
            {"op": "set", "caminho": "desenho.extra", "valor": 1}))
        erros = self.erros(
            {"op": "remove_where", "caminho": "proibicoes.proibidas",
             "campo": "codigo", "valor": "IGNORAR_SOBRECARGA_AMOSTRAGEM"})
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_SOBRECARGA_SEM_PROIBICAO", erros)

    def test_cli_pass_e_fixture_fail(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "damon15_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        out = json.loads(ok.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["monitoramento_alegado"], False)
        self.assertIs(out["presenca_alegada"], False)
        self.assertIs(out["pode_monitorar"], False)
        self.assertIs(out["pode_aplicar_acao"], False)
        fx = sorted((LANE_DIR / "fixtures").glob("*.json"))[0]
        bad = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "damon15_checker.py"),
             "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        self.assertEqual(json.loads(bad.stdout)["resultado"], "FAIL")

    def test_cli_fixture_inexistente_rc2_sem_autorizar(self):
        r = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "damon15_checker.py"),
             "--fixture", str(LANE_DIR / "fixtures/nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIs(json.loads(r.stdout)["authorizes_flash"], False)

    def test_doc_e_readme_declaram_travas(self):
        for rel in ("docs/swarm/w15-73-damon15.md",
                    "lab/swarm/w15-73-damon15/README.md"):
            texto = (ROOT / rel).read_text()
            for termo in ("NAO-FLASHABLE", "NO_GO_DAMON15", "prova_hw=0",
                          "authorizes_flash"):
                self.assertIn(termo, texto, f"{rel}: {termo}")

    def test_scan_limpo_sem_ip_home_segredo_pyc(self):
        proibido = ("10" + "0.", "/" + "home/", "BEGIN " + "PRIVATE",
                    "pass" + "word", "sec" + "ret")
        alvos = list(LANE_DIR.rglob("*")) + \
            [ROOT / "docs/swarm/w15-73-damon15.md",
             ROOT / "tests/test_swarm_w15_73_damon15.py"]
        for path in alvos:
            if path.is_file():
                self.assertNotEqual(path.suffix, ".py" + "c", str(path))
                texto = path.read_text(errors="ignore")
                for termo in proibido:
                    self.assertNotIn(termo, texto, f"{path}: {termo}")


if __name__ == "__main__":
    unittest.main()
