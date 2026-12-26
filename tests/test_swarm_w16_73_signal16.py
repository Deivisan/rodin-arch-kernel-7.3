"""Testes w16-73-signal16: sinais POSIX offline, entrega nunca alegada."""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab/swarm/w16-73-signal16"
sys.path.insert(0, str(LANE_DIR))
spec = importlib.util.spec_from_file_location(
    "signal16_checker", LANE_DIR / "signal16_checker.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
from signal16_modelo import (CLASSES, DISPOSICOES, ETAPAS_ENTREGA,
                             NAO_MASCARAVEIS, PROIBIDAS, REGRAS,
                             disposicao_permitida_desenho,
                             entrega_pode_ser_alegada, pendentes_modelo)


class Signal16Test(unittest.TestCase):
    def setUp(self):
        self.bundle = checker.load_bundle()

    def erros(self, mut):
        return checker.check(checker.apply_mutation(self.bundle, mut))

    def test_bundle_pass_no_go(self):
        self.assertEqual(checker.check(self.bundle), [])

    def test_todos_docs_nao_flashable_hw_zero(self):
        for doc in self.bundle.values():
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_SIGNAL16")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            for k in ("flashable", "authorizes_flash", "authorizes_probe",
                      "authorizes_write", "entrega_alegada"):
                self.assertIs(doc[k], False, k)

    def test_presenca_null_entrega_nao_alegada(self):
        for c in self.bundle["matriz"]["classes"]:
            self.assertIsNone(c["presente_rodin"])
            self.assertIsNone(c["numero_rodin"])
            self.assertIsNone(c["latencia_entrega"])
            self.assertIs(c["provado_rodin"], False)
            self.assertIs(c["entrega_alegada"], False)
        self.assertIsNone(self.bundle["matriz"]["sinal_presente_rodin"])
        self.assertIsNone(self.bundle["matriz"]["entrega_rodin"])
        self.assertIsNone(self.bundle["desenho"]["mascara_inicial_rodin"])
        self.assertIsNone(self.bundle["desenho"]["limite_fila_rodin"])

    def test_matriz_taxonomia_exata_coalesce_vs_fila(self):
        got = [(c["codigo"], c["papel"], c["enfileira_desenho"],
                c["coalesce_desenho"])
               for c in self.bundle["matriz"]["classes"]]
        self.assertEqual(got, CLASSES)
        std, rt = self.bundle["matriz"]["classes"][:2]
        self.assertEqual((std["enfileira_desenho"], std["coalesce_desenho"]),
                         (False, True))
        self.assertEqual((rt["enfileira_desenho"], rt["coalesce_desenho"]),
                         (True, False))

    def test_desenho_nao_habilitado_sem_handler(self):
        d = self.bundle["desenho"]
        self.assertIs(d["habilitado_rodin"], False)
        self.assertIs(d["handler_registrado_rodin"], False)
        self.assertIs(d["validacao_presente"], False)
        self.assertIs(d["ordem_entrega_alegada"], False)
        self.assertEqual(d["disposicoes"], DISPOSICOES)
        self.assertEqual(d["nao_mascaraveis"], NAO_MASCARAVEIS)
        self.assertEqual(d["etapas"], ETAPAS_ENTREGA)
        self.assertEqual(d["etapas"][-1],
                         "falha_bloqueia_alegacao_entrega")

    def test_semantica_regras_sem_bypass_resultado_null(self):
        s = self.bundle["semantica"]
        self.assertIs(s["coalescencia_e_fila"], False)
        self.assertIs(s["entrega_garante_ordem"], False)
        self.assertIs(s["handler_seguro_para_tudo"], False)
        self.assertIs(s["sinal_e_mensagem_confiavel"], False)
        self.assertEqual([(r["codigo"], r["acao_em_violacao"])
                          for r in s["regras"]], REGRAS)
        for r in s["regras"]:
            self.assertIsNone(r["resultado_rodin"])
            self.assertIs(r["executado_rodin"], False)
            self.assertIs(r["bypass_permitido"], False)

    def test_proibicoes_completas_bloqueadas(self):
        p = self.bundle["proibicoes"]["proibidas"]
        self.assertEqual([x["codigo"] for x in p], PROIBIDAS)
        self.assertGreaterEqual(len(p), 12)
        self.assertTrue(all(x["bloqueada"] is True for x in p))

    def test_entrega_pode_ser_alegada_fail_closed(self):
        self.assertIs(entrega_pode_ser_alegada(False, 1), False)
        self.assertIs(entrega_pode_ser_alegada(None, 1), False)
        self.assertIs(entrega_pode_ser_alegada("true", 1), False)
        self.assertIs(entrega_pode_ser_alegada(True, 0), False)
        self.assertIs(entrega_pode_ser_alegada(True, True), False)
        self.assertIs(entrega_pode_ser_alegada(True, -1), False)
        self.assertIs(entrega_pode_ser_alegada(True, 1), True)

    def test_disposicao_kill_stop_so_padrao(self):
        for sinal in NAO_MASCARAVEIS:
            self.assertIs(disposicao_permitida_desenho(sinal, "padrao"), True)
            for disp in ("ignorar", "handler", "bloquear_mascara"):
                self.assertIs(
                    disposicao_permitida_desenho(sinal, disp), False)
        self.assertIs(disposicao_permitida_desenho("SIGUSR1", "handler"),
                      True)
        self.assertIs(disposicao_permitida_desenho("", "padrao"), False)
        self.assertIs(disposicao_permitida_desenho(None, "padrao"), False)
        self.assertIs(disposicao_permitida_desenho("SIGUSR1", "sumir"),
                      False)

    def test_pendentes_modelo_coalesce_e_fila(self):
        self.assertEqual(pendentes_modelo("standard", 5), 1)
        self.assertEqual(pendentes_modelo("realtime", 5), 5)
        self.assertEqual(pendentes_modelo("standard", 0), 0)
        self.assertEqual(pendentes_modelo("realtime", 0), 0)
        self.assertEqual(pendentes_modelo("standard", True), 0)
        self.assertEqual(pendentes_modelo("standard", -1), 0)
        self.assertEqual(pendentes_modelo("desconhecida", 5), 0)
        self.assertEqual(pendentes_modelo(None, 5), 0)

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

    def test_mutacao_entrega_e_presenca(self):
        self.assertIn("ENTREGA_ALEGADA_SEM_PROVA", self.erros(
            {"op": "set", "caminho": "matriz.entrega_alegada",
             "valor": True}))
        self.assertIn("NUMERO_SINAL_INVENTADO", self.erros(
            {"op": "set", "caminho": "matriz.classes.0.numero_rodin",
             "valor": 9}))

    def test_mutacao_bool_int_nao_passa(self):
        for caminho, valor in (("matriz.prova_hw", False),
                               ("matriz.entrega_alegada", 0),
                               ("matriz.classes.0.enfileira_desenho", 0),
                               ("matriz.authorizes_flash", 0)):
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
             "campo": "codigo", "valor": "BYPASS_MASCARA_BLOQUEIO"})
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_BYPASS_SEM_PROIBICAO", erros)

    def test_cli_pass_e_fixture_fail(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "signal16_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        out = json.loads(ok.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["signal_rodin_proven"], False)
        self.assertIs(out["entrega_alegada"], False)
        self.assertEqual(out["prova_hw"], 0)
        fx = sorted((LANE_DIR / "fixtures").glob("*.json"))[0]
        bad = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "signal16_checker.py"),
             "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        self.assertEqual(json.loads(bad.stdout)["resultado"], "FAIL")

    def test_cli_fixture_inexistente_rc2_sem_autorizar(self):
        r = subprocess.run(
            [sys.executable, "-B", str(LANE_DIR / "signal16_checker.py"),
             "--fixture", str(LANE_DIR / "fixtures/nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIs(json.loads(r.stdout)["authorizes_flash"], False)

    def test_doc_e_readme_declaram_travas(self):
        for rel in ("docs/swarm/w16-73-signal16.md",
                    "lab/swarm/w16-73-signal16/README.md"):
            texto = (ROOT / rel).read_text()
            for termo in ("NAO-FLASHABLE", "NO_GO_SIGNAL16", "prova_hw=0",
                          "authorizes_flash"):
                self.assertIn(termo, texto, f"{rel}: {termo}")

    def test_scan_limpo_sem_ip_home_segredo_pyc(self):
        proibido = ("10" + "0.", "/" + "home/", "BEGIN " + "PRIVATE",
                    "pass" + "word", "sec" + "ret")
        for path in list(LANE_DIR.rglob("*")) + \
                [ROOT / "docs/swarm/w16-73-signal16.md"]:
            if path.is_file():
                self.assertNotEqual(path.suffix, ".py" + "c", str(path))
                texto = path.read_text(errors="ignore")
                for termo in proibido:
                    self.assertNotIn(termo, texto, f"{path}: {termo}")


if __name__ == "__main__":
    unittest.main()
