"""Testes w15-73-fanotify15: fanotify/inotify offline, presenca null."""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab/swarm/w15-73-fanotify15"
sys.path.insert(0, str(LANE_DIR))
spec = importlib.util.spec_from_file_location(
    "fanotify15_checker", LANE_DIR / "fanotify15_checker.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
from fanotify15_modelo import (ETAPAS, LIMITES, MECANISMOS, PROIBIDAS,
                               pode_criar_watcher)


class Fanotify15Test(unittest.TestCase):
    def setUp(self):
        self.bundle = checker.load_bundle()

    def erros(self, mut):
        return checker.check(checker.apply_mutation(self.bundle, mut))

    def test_bundle_pass_no_go(self):
        self.assertEqual(checker.check(self.bundle), [])

    def test_todos_docs_nao_flashable_hw_zero(self):
        for doc in self.bundle.values():
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_FANOTIFY15")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            for k in ("flashable", "authorizes_flash", "authorizes_probe",
                      "authorizes_write", "watcher_alegado",
                      "presenca_alegada"):
                self.assertIs(doc[k], False, k)

    def test_presenca_e_config_null(self):
        mat = self.bundle["matriz"]
        for k in ("config_fanotify_rodin", "config_inotify_user_rodin",
                  "config_dnotify_rodin",
                  "config_fanotify_access_permissions_rodin"):
            self.assertIsNone(mat[k], k)
        for m in mat["mecanismos"]:
            self.assertIsNone(m["presente_rodin"])
            self.assertIs(m["provado_rodin"], False)
            self.assertIsNone(m["watchers_rodin"])
            self.assertIsNone(m["marks_rodin"])

    def test_matriz_exata_permissao_so_fanotify(self):
        got = [(m["codigo"], m["papel"], m["suporta_permissao_desenho"])
               for m in self.bundle["matriz"]["mecanismos"]]
        self.assertEqual(got, MECANISMOS)
        com_permissao = [m["codigo"] for m in
                         self.bundle["matriz"]["mecanismos"]
                         if m["suporta_permissao_desenho"]]
        self.assertEqual(com_permissao, ["fanotify"])

    def test_desenho_nada_criado_nem_selecionado(self):
        d = self.bundle["desenho"]
        self.assertIs(d["watcher_criado_rodin"], False)
        self.assertIs(d["marks_adicionados_rodin"], False)
        for k in ("grupo_fanotify_rodin", "instancia_inotify_rodin",
                  "fd_rodin", "escopo_selecionado", "eventos_selecionados",
                  "resposta_permissao_padrao", "timeout_permissao_ms"):
            self.assertIsNone(d[k], k)
        self.assertEqual(d["etapas"], ETAPAS)
        self.assertIn("tratar_overflow_da_fila", d["etapas"])
        self.assertEqual(d["etapas"][-1], "remover_marks_e_fechar")

    def test_limites_null_overflow_nunca_silencioso(self):
        lim = self.bundle["limites"]
        self.assertIs(lim["overflow_silencioso_permitido"], False)
        self.assertIs(lim["perda_evento_sem_registro_permitida"], False)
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

    def test_pode_criar_watcher_fail_closed(self):
        self.assertIs(pode_criar_watcher(False, False), False)
        self.assertIs(pode_criar_watcher(True, False), False)
        self.assertIs(pode_criar_watcher(False, True), False)
        self.assertIs(pode_criar_watcher(None, True), False)
        self.assertIs(pode_criar_watcher("true", True), False)
        self.assertIs(pode_criar_watcher(1, 1), False)
        self.assertIs(pode_criar_watcher(True, True), True)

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

    def test_mutacao_watcher_e_config(self):
        self.assertIn("WATCHER_ALEGADO_SEM_PROVA", self.erros(
            {"op": "set", "caminho": "matriz.watcher_alegado",
             "valor": True}))
        self.assertIn("CONFIG_FANOTIFY_AFIRMADA_SEM_DEFCONFIG", self.erros(
            {"op": "set", "caminho": "matriz.config_fanotify_rodin",
             "valor": False}))

    def test_mutacao_bool_int_nao_passa(self):
        for caminho, valor in (("matriz.prova_hw", False),
                               ("desenho.fd_rodin", True),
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
             "campo": "codigo", "valor": "IGNORAR_OVERFLOW_FILA"})
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_OVERFLOW_SEM_PROIBICAO", erros)

    def test_cli_pass_e_fixture_fail(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "fanotify15_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        out = json.loads(ok.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["watcher_alegado"], False)
        self.assertIs(out["presenca_alegada"], False)
        self.assertIs(out["pode_criar_watcher"], False)
        fx = sorted((LANE_DIR / "fixtures").glob("*.json"))[0]
        bad = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "fanotify15_checker.py"),
             "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        self.assertEqual(json.loads(bad.stdout)["resultado"], "FAIL")

    def test_cli_fixture_inexistente_rc2_sem_autorizar(self):
        r = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "fanotify15_checker.py"),
             "--fixture", str(LANE_DIR / "fixtures/nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIs(json.loads(r.stdout)["authorizes_flash"], False)

    def test_doc_e_readme_declaram_travas(self):
        for rel in ("docs/swarm/w15-73-fanotify15.md",
                    "lab/swarm/w15-73-fanotify15/README.md"):
            texto = (ROOT / rel).read_text()
            for termo in ("NAO-FLASHABLE", "NO_GO_FANOTIFY15", "prova_hw=0",
                          "authorizes_flash"):
                self.assertIn(termo, texto, f"{rel}: {termo}")

    def test_scan_limpo_sem_ip_home_segredo_pyc(self):
        proibido = ("10" + "0.", "/" + "home/", "BEGIN " + "PRIVATE",
                    "pass" + "word", "sec" + "ret")
        alvos = list(LANE_DIR.rglob("*")) + \
            [ROOT / "docs/swarm/w15-73-fanotify15.md",
             ROOT / "tests/test_swarm_w15_73_fanotify15.py"]
        for path in alvos:
            if path.is_file():
                self.assertNotEqual(path.suffix, ".py" + "c", str(path))
                texto = path.read_text(errors="ignore")
                for termo in proibido:
                    self.assertNotIn(termo, texto, f"{path}: {termo}")


if __name__ == "__main__":
    unittest.main()
