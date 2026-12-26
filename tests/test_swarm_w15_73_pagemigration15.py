import copy, importlib.util, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w15-73-pagemigration15"
spec = importlib.util.spec_from_file_location(
    "pagemigration15_checker", LANE / "pagemigration15_checker.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
mspec = importlib.util.spec_from_file_location(
    "pagemigration15_modelo", LANE / "pagemigration15_modelo.py")
modelo = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(modelo)


class PageMigration15(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(mod.check(mod.load_bundle()), [])

    def test_todos_docs_nao_flashable(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["authorizes_probe"], False)
            self.assertIs(doc["authorizes_write"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_PAGEMIGRATION15")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertEqual((doc["lane"], doc["kernel"], doc["soc"]),
                             ("w15-73-pagemigration15", "7.3", "MT6899"))

    def test_nenhuma_migracao_ou_presenca_alegada(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["migracao_alegada"], False)
            self.assertIs(doc["presenca_afirmada"], False)

    def test_matriz_presenca_toda_null(self):
        mec = mod.load_bundle()["matriz"]["mecanismos"]
        self.assertEqual(len(mec), 12)
        for m in mec:
            self.assertIsNone(m["presenca_rodin"], m["codigo"])
            self.assertIsNone(m["config_rodin"], m["codigo"])
            self.assertIs(m["migrado_rodin"], False)
            self.assertIs(m["exercitado"], False)
            self.assertIsNone(m["taxa_sucesso_rodin"])
            self.assertIsNone(m["latencia_rodin"])

    def test_matriz_camadas_e_codigos(self):
        mec = mod.load_bundle()["matriz"]["mecanismos"]
        self.assertEqual([(m["codigo"], m["camada"]) for m in mec],
                         modelo.MECANISMOS)
        self.assertEqual({m["camada"] for m in mec}, modelo.CAMADAS)
        cod = [m["codigo"] for m in mec]
        for esperado in ("migrate_pages_core", "move_pages_syscall",
                         "migrate_vma", "page_isolation"):
            self.assertIn(esperado, cod)

    def test_resumo_presenca_zero_conhecidas(self):
        mec = mod.load_bundle()["matriz"]["mecanismos"]
        self.assertEqual(modelo.resumo_presenca(mec),
                         {"total": 12, "conhecidas": 0,
                          "desconhecidas_null": 12})
        self.assertIsNone(modelo.resumo_presenca("x"))
        self.assertFalse(modelo.presenca_conhecida(None))
        self.assertTrue(modelo.presenca_conhecida(True))
        self.assertFalse(modelo.presenca_conhecida(1))

    def test_presenca_false_tambem_rejeitada(self):
        # Ausencia afirmada sem fonte tambem e alegacao.
        b = mod.load_bundle()
        b["matriz"]["mecanismos"][0]["presenca_rodin"] = False
        self.assertIn("PRESENCA_RODIN_AFIRMADA", mod.check(b))

    def test_configs_todos_null(self):
        cfgs = mod.load_bundle()["configs"]["configs"]
        self.assertEqual([c["codigo"] for c in cfgs], modelo.CONFIGS)
        for c in cfgs:
            self.assertIsNone(c["valor_rodin"])
            self.assertIs(c["afirmado"], False)

    def test_proibidas_bloqueadas(self):
        proib = mod.load_bundle()["proibicoes"]["proibidas"]
        self.assertEqual(len(proib), 12)
        for x in proib:
            self.assertIs(x["bloqueada"], True)
        cod = {x["codigo"] for x in proib}
        self.assertIn("MIGRAR_PAGINA_SEM_PROVA", cod)
        self.assertIn("MOVE_PAGES_SEM_PROVA", cod)
        acoes = mod.load_bundle()["proibicoes"]["acoes_proibidas"]
        self.assertIn("move_pages", acoes)
        self.assertIn("flash", acoes)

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
        b = mod.load_bundle(); b["matriz"]["authorizes_flash"] = 0
        self.assertIn("AUTORIZA_FLASH", mod.check(b))
        b = mod.load_bundle(); b["matriz"]["migracao_alegada"] = "false"
        self.assertIn("MIGRACAO_ALEGADA_SEM_PROVA", mod.check(b))
        b = mod.load_bundle(); b["matriz"]["prova_hw"] = False
        self.assertIn("PROVA_HW_INVENTADA", mod.check(b))

    def test_remover_proibicao_quebra_cross(self):
        b = mod.load_bundle()
        b["proibicoes"]["proibidas"] = [
            x for x in b["proibicoes"]["proibidas"]
            if x["codigo"] != "MOVE_PAGES_SEM_PROVA"]
        erros = mod.check(b)
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_MOVE_PAGES_SEM_PROIBICAO", erros)

    def test_metrica_inventada_rejeitada(self):
        b = mod.load_bundle()
        b["matriz"]["mecanismos"][0]["taxa_sucesso_rodin"] = 1.0
        self.assertIn("METRICA_RODIN_INVENTADA", mod.check(b))

    def test_cli_pass_no_go(self):
        r = subprocess.run([sys.executable, "-B",
                            str(LANE / "pagemigration15_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["migracao_alegada"], False)
        self.assertIs(out["page_migration_rodin_proven"], False)

    def test_cli_fixture_falha(self):
        fx = LANE / "fixtures" / "presenca-true.json"
        r = subprocess.run([sys.executable, "-B",
                            str(LANE / "pagemigration15_checker.py"),
                            "--fixture", str(fx)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("PRESENCA_RODIN_AFIRMADA",
                      json.loads(r.stdout)["erros"])

    def test_bundle_incompleto(self):
        self.assertEqual(mod.check({}), ["BUNDLE_INCOMPLETO"])
        b = mod.load_bundle(); del b["configs"]
        self.assertEqual(mod.check(b), ["BUNDLE_INCOMPLETO"])

    def test_mutacao_nao_altera_original(self):
        b = mod.load_bundle()
        orig = copy.deepcopy(b)
        mod.apply_mutation(b, {"op": "set", "caminho": "matriz.prova_hw",
                               "valor": 9})
        self.assertEqual(b, orig)


if __name__ == "__main__":
    unittest.main()
