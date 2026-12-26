import copy, importlib.util, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w9-73-zram9"
spec = importlib.util.spec_from_file_location("zram9_checker", LANE / "zram9_checker.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
mspec = importlib.util.spec_from_file_location("zram9_modelo", LANE / "zram9_modelo.py")
modelo = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(modelo)


class Zram9(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(mod.check(mod.load_bundle()), [])

    def test_todos_docs_nao_flashable(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["authorizes_probe"], False)
            self.assertIs(doc["authorizes_write"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_ZRAM9")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertEqual((doc["lane"], doc["kernel"], doc["soc"]),
                             ("w9-73-zram9", "7.3", "MT6899"))

    def test_nenhum_tamanho_afirmado_para_aparelho(self):
        b = mod.load_bundle()
        for doc in b.values():
            self.assertIs(doc["tamanho_afirmado_rodin"], False)
        self.assertIsNone(b["modelo"]["ram_aparelho_afirmada"])
        self.assertIsNone(b["modelo"]["disksize_rodin"])
        self.assertEqual(b["modelo"]["unidade"], "unidades_abstratas")
        self.assertEqual(b["modelo"]["base_abstrata_unidades"], 100)

    def test_cenarios_intervalos_consistentes(self):
        cen = mod.load_bundle()["modelo"]["cenarios"]
        self.assertEqual(len(cen), 4)
        for c in cen:
            self.assertLess(c["fracao_min"], c["fracao_max"])
            self.assertGreater(c["fracao_min"], 0)
            self.assertLessEqual(c["fracao_max"], 1.0)
            self.assertEqual((c["resultante_min"], c["resultante_max"]),
                             modelo.resultante(c["fracao_min"], c["fracao_max"]))
            self.assertIs(c["afirmado_para_rodin"], False)
            self.assertIs(c["recomendado"], False)
            self.assertIs(c["aplicado"], False)

    def test_resultante_aritmetica_intervalo(self):
        self.assertEqual(modelo.resultante(0.25, 0.5), (25.0, 50.0))
        self.assertEqual(modelo.resultante(0.125, 0.25), (12.5, 25.0))
        self.assertTrue(modelo.intervalo_valido(0.25, 0.5, 1.0))
        self.assertFalse(modelo.intervalo_valido(0.5, 0.25, 1.0))
        self.assertFalse(modelo.intervalo_valido(True, 0.5, 1.0))
        self.assertFalse(modelo.intervalo_valido(0.5, 1.5, 1.0))

    def test_algoritmos_nenhum_selecionado(self):
        b = mod.load_bundle()
        self.assertIsNone(b["algoritmos"]["algoritmo_selecionado"])
        self.assertIsNone(b["algoritmos"]["comp_algorithm_atual_rodin"])
        algs = b["algoritmos"]["algoritmos"]
        self.assertEqual([a["codigo"] for a in algs],
                         ["lzo-rle", "lz4", "lz4hc", "zstd", "842"])
        for a in algs:
            self.assertGreater(a["ratio_min"], 1.0)
            self.assertLess(a["ratio_min"], a["ratio_max"])
            self.assertIs(a["selecionado"], False)
            self.assertIs(a["provado_rodin"], False)
            self.assertIsNone(a["benchmark_rodin"])
            self.assertIsNone(a["disponivel_no_kernel_rodin"])

    def test_writeback_proibido_sem_prova(self):
        b = mod.load_bundle()
        for doc in b.values():
            self.assertIs(doc["writeback_permitido"], False)
        self.assertIsNone(b["proibicoes"]["backing_dev"])
        cod = {x["codigo"] for x in b["proibicoes"]["proibidas"]}
        self.assertIn("WRITEBACK_SEM_PROVA", cod)
        self.assertIn("BACKING_DEV_SEM_PROVA", cod)
        self.assertIn("IDLE_WRITEBACK_SEM_PROVA", cod)
        self.assertIn("writeback", b["proibicoes"]["acoes_proibidas"])
        self.assertIn("backing_dev", b["proibicoes"]["acoes_proibidas"])

    def test_proibidas_bloqueadas(self):
        proib = mod.load_bundle()["proibicoes"]["proibidas"]
        self.assertEqual(len(proib), 12)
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
        b = mod.load_bundle(); b["modelo"]["authorizes_flash"] = 0
        self.assertIn("AUTORIZA_FLASH", mod.check(b))
        b = mod.load_bundle(); b["modelo"]["writeback_permitido"] = "false"
        self.assertIn("WRITEBACK_PERMITIDO_SEM_PROVA", mod.check(b))
        b = mod.load_bundle(); b["modelo"]["prova_hw"] = False
        self.assertIn("PROVA_HW_INVENTADA", mod.check(b))

    def test_remover_writeback_quebra_cross(self):
        b = mod.load_bundle()
        b["proibicoes"]["proibidas"] = [
            x for x in b["proibicoes"]["proibidas"]
            if x["codigo"] != "WRITEBACK_SEM_PROVA"]
        erros = mod.check(b)
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_WRITEBACK_SEM_PROIBICAO", erros)

    def test_cenario_extremo_modelado_nao_aplicavel(self):
        cen = mod.load_bundle()["modelo"]["cenarios"][-1]
        self.assertEqual(cen["codigo"], "extremo_modelado")
        self.assertEqual(cen["fracao_max"], 1.0)
        self.assertIs(cen["aplicado"], False)
        self.assertIs(cen["recomendado"], False)

    def test_cli_pass_no_go(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "zram9_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["zram_rodin_proven"], False)
        self.assertIs(out["writeback_permitido"], False)

    def test_cli_fixture_falha(self):
        fx = LANE / "fixtures" / "writeback-permitido.json"
        r = subprocess.run([sys.executable, "-B", str(LANE / "zram9_checker.py"),
                            "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("WRITEBACK_PERMITIDO_SEM_PROVA", json.loads(r.stdout)["erros"])

    def test_bundle_incompleto(self):
        self.assertEqual(mod.check({}), ["BUNDLE_INCOMPLETO"])
        b = mod.load_bundle(); del b["algoritmos"]
        self.assertEqual(mod.check(b), ["BUNDLE_INCOMPLETO"])

    def test_mutacao_nao_altera_original(self):
        b = mod.load_bundle()
        orig = copy.deepcopy(b)
        mod.apply_mutation(b, {"op": "set", "caminho": "modelo.prova_hw", "valor": 9})
        self.assertEqual(b, orig)


if __name__ == "__main__":
    unittest.main()
