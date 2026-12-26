"""Testes w16-73-rcu16: RCU offline, presenca null, sem GP medido."""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab/swarm/w16-73-rcu16"
sys.path.insert(0, str(LANE_DIR))
spec = importlib.util.spec_from_file_location(
    "rcu16_checker", LANE_DIR / "rcu16_checker.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
from rcu16_modelo import (COMPONENTES, ETAPAS, LIMITES, PROIBIDAS,
                          pode_liberar_apos_grace_period,
                          pode_medir_grace_period)


class Rcu16Test(unittest.TestCase):
    def setUp(self):
        self.bundle = checker.load_bundle()

    def erros(self, mut):
        return checker.check(checker.apply_mutation(self.bundle, mut))

    def test_bundle_pass_no_go(self):
        self.assertEqual(checker.check(self.bundle), [])

    def test_todos_docs_nao_flashable_hw_zero(self):
        for doc in self.bundle.values():
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_RCU16")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            for k in ("flashable", "authorizes_flash", "authorizes_probe",
                      "authorizes_write", "grace_period_medido_alegado",
                      "presenca_alegada"):
                self.assertIs(doc[k], False, k)

    def test_presenca_e_config_null(self):
        mat = self.bundle["matriz"]
        for k in ("config_tree_rcu_rodin", "config_srcu_rodin",
                  "config_rcu_nocb_cpu_rodin",
                  "config_rcu_expedited_default_rodin",
                  "config_tasks_rcu_rodin",
                  "config_rcu_cpu_stall_timeout_rodin"):
            self.assertIsNone(mat[k], k)
        for m in mat["componentes"]:
            self.assertIsNone(m["presente_rodin"])
            self.assertIs(m["provado_rodin"], False)
            self.assertIsNone(m["flavor_ativo_rodin"])
            self.assertIsNone(m["callbacks_rodin"])

    def test_matriz_exata_gp_so_flavors(self):
        got = [(m["codigo"], m["papel"], m["exige_grace_period_desenho"])
               for m in self.bundle["matriz"]["componentes"]]
        self.assertEqual(got, COMPONENTES)
        com_gp = [m["codigo"] for m in self.bundle["matriz"]["componentes"]
                  if m["exige_grace_period_desenho"]]
        self.assertEqual(com_gp, ["rcu_tree", "srcu", "rcu_tasks",
                                  "rcu_tasks_trace", "rcu_expedited"])

    def test_desenho_nada_medido_executado(self):
        d = self.bundle["desenho"]
        for k in ("grace_period_medido_rodin", "callback_executado_rodin",
                  "sincronizacao_executada_rodin", "stall_observado_rodin"):
            self.assertIs(d[k], False, k)
        for k in ("flavor_padrao", "grace_period_ns", "latencia_callback_ns",
                  "callbacks_pendentes_rodin", "cpus_participantes",
                  "timeout_stall_s", "expedited_padrao", "nocb_cpus"):
            self.assertIsNone(d[k], k)
        self.assertEqual(d["etapas"], ETAPAS)
        self.assertLess(d["etapas"].index("aguardar_grace_period"),
                        d["etapas"].index(
                            "executar_callback_apos_grace_period"))
        self.assertLess(
            d["etapas"].index("confirmar_quiescencia_todas_cpus"),
            d["etapas"].index("executar_callback_apos_grace_period"))
        self.assertEqual(d["etapas"][-1], "registrar_resultado_e_limpar")

    def test_limites_null_gp_e_callback_com_registro(self):
        lim = self.bundle["limites"]
        self.assertIs(lim["grace_period_sem_registro_permitido"], False)
        self.assertIs(lim["callback_sem_grace_period_permitido"], False)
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

    def test_pode_medir_e_liberar_fail_closed(self):
        for args in ((False, False), (True, False), (False, True),
                     (None, True), ("true", True), (1, 1)):
            self.assertIs(pode_medir_grace_period(*args), False, args)
        self.assertIs(pode_medir_grace_period(True, True), True)
        for args in ((False, False, False), (True, True, False),
                     (True, False, True), (False, True, True),
                     (1, 1, 1), (True, True, "true")):
            self.assertIs(pode_liberar_apos_grace_period(*args), False, args)
        self.assertIs(pode_liberar_apos_grace_period(True, True, True), True)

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

    def test_mutacao_gp_medido_e_config(self):
        self.assertIn("GRACE_PERIOD_MEDIDO_ALEGADO_SEM_PROVA", self.erros(
            {"op": "set", "caminho": "matriz.grace_period_medido_alegado",
             "valor": True}))
        self.assertIn("CONFIG_SRCU_AFIRMADA_SEM_DEFCONFIG", self.erros(
            {"op": "set", "caminho": "matriz.config_srcu_rodin",
             "valor": False}))

    def test_mutacao_bool_int_nao_passa(self):
        for caminho, valor in (("matriz.prova_hw", False),
                               ("desenho.expedited_padrao", False),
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
             "campo": "codigo",
             "valor": "EXECUTAR_CALLBACK_ANTES_DO_GRACE_PERIOD"})
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_CALLBACK_SEM_PROIBICAO", erros)

    def test_cli_pass_e_fixture_fail(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "rcu16_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        out = json.loads(ok.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["grace_period_medido_alegado"], False)
        self.assertIs(out["presenca_alegada"], False)
        self.assertIs(out["pode_medir_grace_period"], False)
        self.assertIs(out["pode_liberar_apos_grace_period"], False)
        fx = sorted((LANE_DIR / "fixtures").glob("*.json"))[0]
        bad = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "rcu16_checker.py"),
             "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        self.assertEqual(json.loads(bad.stdout)["resultado"], "FAIL")

    def test_cli_fixture_inexistente_rc2_sem_autorizar(self):
        r = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "rcu16_checker.py"),
             "--fixture", str(LANE_DIR / "fixtures/nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIs(json.loads(r.stdout)["authorizes_flash"], False)

    def test_doc_e_readme_declaram_travas(self):
        for rel in ("docs/swarm/w16-73-rcu16.md",
                    "lab/swarm/w16-73-rcu16/README.md"):
            texto = (ROOT / rel).read_text()
            for termo in ("NAO-FLASHABLE", "NO_GO_RCU16", "prova_hw=0",
                          "authorizes_flash"):
                self.assertIn(termo, texto, f"{rel}: {termo}")

    def test_scan_limpo_sem_ip_home_segredo_pyc(self):
        proibido = ("10" + "0.", "/" + "home/", "BEGIN " + "PRIVATE",
                    "pass" + "word", "sec" + "ret")
        alvos = list(LANE_DIR.rglob("*")) + \
            [ROOT / "docs/swarm/w16-73-rcu16.md",
             ROOT / "tests/test_swarm_w16_73_rcu16.py"]
        for path in alvos:
            if path.is_file():
                self.assertNotEqual(path.suffix, ".py" + "c", str(path))
                texto = path.read_text(errors="ignore")
                for termo in proibido:
                    self.assertNotIn(termo, texto, f"{path}: {termo}")


if __name__ == "__main__":
    unittest.main()
