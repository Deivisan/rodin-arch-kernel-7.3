import copy, importlib.util, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w15-73-oom15"
spec = importlib.util.spec_from_file_location("oom15_checker", LANE / "oom15_checker.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
mspec = importlib.util.spec_from_file_location("oom15_modelo", LANE / "oom15_modelo.py")
modelo = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(modelo)


class Oom15(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(mod.check(mod.load_bundle()), [])

    def test_todos_docs_nao_flashable(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["authorizes_probe"], False)
            self.assertIs(doc["authorizes_write"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_OOM15")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertEqual((doc["lane"], doc["kernel"], doc["soc"]),
                             ("w15-73-oom15", "7.3", "MT6899"))

    def test_presenca_tudo_null(self):
        comps = mod.load_bundle()["presenca"]["componentes"]
        self.assertEqual(len(comps), 8)
        for c in comps:
            self.assertIsNone(c["presenca_rodin"], c["codigo"])
            self.assertIs(c["provado_rodin"], False)
            self.assertIsNone(c["fonte_rodin"])
            self.assertIsNone(c["config_rodin"])

    def test_presenca_true_e_false_quebram(self):
        for valor in (True, False, "presente", 0):
            b = mod.load_bundle()
            b["presenca"]["componentes"][1]["presenca_rodin"] = valor
            self.assertIn("PRESENCA_NAO_NULL", mod.check(b), repr(valor))

    def test_nenhum_kill_alegado(self):
        b = mod.load_bundle()
        for doc in b.values():
            self.assertIs(doc["kill_alegado"], False)
            self.assertIs(doc["presenca_afirmada_rodin"], False)
        for c in b["matriz"]["cenarios"]:
            self.assertIs(c["kill_alegado"], False)
            self.assertIsNone(c["kill_executado"])
            self.assertIsNone(c["vitima"])
        self.assertIsNone(b["proibicoes"]["vitima"])
        self.assertIsNone(b["proibicoes"]["pid"])
        self.assertIsNone(b["proibicoes"]["contador_oom_kill_rodin"])

    def test_matriz_contigua_abstrata(self):
        mat = mod.load_bundle()["matriz"]
        self.assertEqual(mat["unidade"], "unidades_abstratas_pressao")
        self.assertEqual(mat["base_abstrata_unidades"], 100)
        self.assertIsNone(mat["limiar_rodin"])
        cen = mat["cenarios"]
        self.assertEqual([(c["pressao_min"], c["pressao_max"]) for c in cen],
                         [(0, 25), (25, 50), (50, 75), (75, 100)])
        self.assertTrue(modelo.contiguo(
            [(c["codigo"], c["pressao_min"], c["pressao_max"]) for c in cen]))
        for c in cen:
            self.assertIs(c["afirmado_para_rodin"], False)
            self.assertIs(c["recomendado"], False)

    def test_faixa_critica_modelada_sem_kill(self):
        cen = mod.load_bundle()["matriz"]["cenarios"][-1]
        self.assertEqual(cen["codigo"], "pressao_critica_modelada")
        self.assertEqual(cen["acao_modelada_ordinal"], 3)
        self.assertIs(cen["kill_alegado"], False)
        self.assertIsNone(cen["kill_executado"])
        self.assertIsNone(cen["vitima"])

    def test_intervalo_e_contiguo(self):
        self.assertTrue(modelo.intervalo_valido(0, 25))
        self.assertFalse(modelo.intervalo_valido(25, 25))
        self.assertFalse(modelo.intervalo_valido(True, 25))
        self.assertFalse(modelo.intervalo_valido(75, 101))
        self.assertFalse(modelo.contiguo([("a", 0, 25), ("b", 50, 100)]))
        self.assertFalse(modelo.contiguo([]))

    def test_classes_adj_null(self):
        cls = mod.load_bundle()["matriz"]["classes"]
        self.assertEqual([c["codigo"] for c in cls],
                         ["foreground", "visivel", "perceptivel",
                          "servico", "cache"])
        for c in cls:
            self.assertIsNone(c["adj_rodin"])
            self.assertIs(c["provado_rodin"], False)

    def test_proibidas_bloqueadas(self):
        proib = mod.load_bundle()["proibicoes"]["proibidas"]
        self.assertEqual(len(proib), 14)
        self.assertEqual(proib[0]["codigo"], "KILL_ALEGADO_SEM_PROVA")
        for x in proib:
            self.assertIs(x["bloqueada"], True)

    def test_fixtures_todas_falham(self):
        fxs = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fxs), 12)
        for fx in fxs:
            d = json.loads(fx.read_text())
            self.assertIs(d["authorizes_flash"], False, fx.name)
            self.assertIs(d["authorizes_probe"], False, fx.name)
            self.assertIs(d["authorizes_write"], False, fx.name)
            erros = mod.check(mod.apply_mutation(mod.load_bundle(), d["mutacao"]))
            self.assertIn(d["codigo_esperado"], erros, fx.name)

    def test_bool_int_e_string_rejeitados(self):
        b = mod.load_bundle(); b["presenca"]["authorizes_flash"] = 0
        self.assertIn("AUTORIZA_FLASH", mod.check(b))
        b = mod.load_bundle(); b["matriz"]["kill_alegado"] = "false"
        self.assertIn("KILL_ALEGADO_SEM_PROVA", mod.check(b))
        b = mod.load_bundle(); b["presenca"]["prova_hw"] = False
        self.assertIn("PROVA_HW_INVENTADA", mod.check(b))

    def test_remover_kill_quebra_cross(self):
        b = mod.load_bundle()
        b["proibicoes"]["proibidas"] = [
            x for x in b["proibicoes"]["proibidas"]
            if x["codigo"] != "KILL_ALEGADO_SEM_PROVA"]
        erros = mod.check(b)
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_KILL_SEM_PROIBICAO", erros)

    def test_cli_pass_no_go(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "oom15_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["oom_lmkd_rodin_proven"], False)
        self.assertIs(out["kill_alegado"], False)

    def test_cli_fixture_falha(self):
        fx = LANE / "fixtures" / "kill-alegado-cenario.json"
        r = subprocess.run([sys.executable, "-B", str(LANE / "oom15_checker.py"),
                            "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("KILL_ALEGADO_SEM_PROVA", json.loads(r.stdout)["erros"])

    def test_bundle_incompleto(self):
        self.assertEqual(mod.check({}), ["BUNDLE_INCOMPLETO"])
        b = mod.load_bundle(); del b["matriz"]
        self.assertEqual(mod.check(b), ["BUNDLE_INCOMPLETO"])

    def test_mutacao_nao_altera_original(self):
        b = mod.load_bundle()
        orig = copy.deepcopy(b)
        mod.apply_mutation(b, {"op": "set", "caminho": "presenca.prova_hw",
                               "valor": 9})
        self.assertEqual(b, orig)


if __name__ == "__main__":
    unittest.main()
