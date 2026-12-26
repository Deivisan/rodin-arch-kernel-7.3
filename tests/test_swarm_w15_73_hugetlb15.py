import copy, importlib.util, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w15-73-hugetlb15"
spec = importlib.util.spec_from_file_location("hugetlb15_checker", LANE / "hugetlb15_checker.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
mspec = importlib.util.spec_from_file_location("hugetlb15_modelo", LANE / "hugetlb15_modelo.py")
modelo = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(modelo)


class Hugetlb15(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(mod.check(mod.load_bundle()), [])

    def test_todos_docs_nao_flashable(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["authorizes_probe"], False)
            self.assertIs(doc["authorizes_write"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_HUGETLB15")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertEqual((doc["lane"], doc["kernel"], doc["soc"]),
                             ("w15-73-hugetlb15", "7.3", "MT6899"))

    def test_nenhuma_pagina_alegada(self):
        b = mod.load_bundle()
        for doc in b.values():
            self.assertIs(doc["pagina_alegada"], False)
            self.assertIs(doc["presenca_afirmada_rodin"], False)
        self.assertIsNone(b["matriz"]["tamanho_pagina_rodin"])
        self.assertIsNone(b["matriz"]["tamanhos_suportados_rodin"])
        self.assertIsNone(b["matriz"]["nr_hugepages_rodin"])
        self.assertIsNone(b["matriz"]["presenca_hugetlb_rodin"])

    def test_matriz_presenca_toda_null(self):
        linhas = mod.load_bundle()["matriz"]["matriz"]
        self.assertEqual(len(linhas), 15)
        self.assertEqual([(x["codigo"], x["eixo"]) for x in linhas], modelo.MATRIZ)
        for x in linhas:
            self.assertIsNone(x["presenca_rodin"])
            self.assertIsNone(x["evidencia"])
            self.assertIsNone(x["fonte"])
            self.assertIsNone(x["tamanho_pagina"])
            self.assertIsNone(x["quantidade_paginas"])
            self.assertIs(x["pagina_alegada"], False)
            self.assertIs(x["provado_rodin"], False)

    def test_presenca_valida_so_null(self):
        self.assertTrue(modelo.presenca_valida(None))
        for v in (True, False, 0, 1, "", "false", "null", []):
            self.assertFalse(modelo.presenca_valida(v), repr(v))
        self.assertTrue(modelo.pagina_alegada_valida(False))
        for v in (True, 0, "false", None):
            self.assertFalse(modelo.pagina_alegada_valida(v), repr(v))

    def test_thp_distinto_na_matriz(self):
        cod = [x["codigo"] for x in mod.load_bundle()["matriz"]["matriz"]]
        self.assertIn("thp_distinto", cod)
        proib = {x["codigo"] for x in mod.load_bundle()["proibicoes"]["proibidas"]}
        self.assertIn("CONFUNDIR_THP_COM_HUGETLB", proib)

    def test_interfaces_presenca_null_sem_leitura_escrita(self):
        b = mod.load_bundle()
        self.assertIsNone(b["interfaces"]["interface_selecionada"])
        self.assertIsNone(b["interfaces"]["montagem_rodin"])
        ifaces = b["interfaces"]["interfaces"]
        self.assertEqual([(x["codigo"], x["tipo"]) for x in ifaces], modelo.INTERFACES)
        for x in ifaces:
            self.assertIsNone(x["presenca_rodin"])
            self.assertIsNone(x["caminho_observado_rodin"])
            self.assertIs(x["leitura_feita"], False)
            self.assertIs(x["escrita_permitida"], False)
            self.assertIs(x["provado_rodin"], False)

    def test_proibicoes_bloqueadas_e_pool_null(self):
        b = mod.load_bundle()
        self.assertIsNone(b["proibicoes"]["pool_rodin"])
        proib = b["proibicoes"]["proibidas"]
        self.assertEqual([x["codigo"] for x in proib], modelo.PROIBIDAS)
        self.assertGreaterEqual(len(proib), 12)
        for x in proib:
            self.assertIs(x["bloqueada"], True)
        self.assertEqual(b["proibicoes"]["acoes_proibidas"], modelo.ACOES_PROIBIDAS)

    def test_fixtures_todas_fail_codigo_esperado(self):
        fx = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for f in fx:
            doc = json.loads(f.read_text())
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["authorizes_probe"], False)
            self.assertIs(doc["authorizes_write"], False)
            erros = mod.check(mod.apply_mutation(mod.load_bundle(), doc["mutacao"]))
            self.assertIn(doc["codigo_esperado"], erros, f.name)

    def test_mutacao_presenca_false_reprova(self):
        b = copy.deepcopy(mod.load_bundle())
        b["matriz"]["presenca_hugetlb_rodin"] = False
        self.assertIn("PRESENCA_HUGETLB_AFIRMADA", mod.check(b))

    def test_mutacao_tamanho_pagina_reprova(self):
        b = copy.deepcopy(mod.load_bundle())
        b["matriz"]["matriz"][3]["tamanho_pagina"] = 2097152
        self.assertIn("TAMANHO_PAGINA_AFIRMADO", mod.check(b))

    def test_mutacao_quantidade_reprova(self):
        b = copy.deepcopy(mod.load_bundle())
        b["matriz"]["nr_hugepages_rodin"] = 0
        self.assertIn("NR_HUGEPAGES_AFIRMADO", mod.check(b))

    def test_mutacao_campo_extra_e_vazio_reprovam(self):
        b = copy.deepcopy(mod.load_bundle()); b["matriz"]["extra"] = 1
        self.assertIn("CAMPO_DESCONHECIDO", mod.check(b))
        b = copy.deepcopy(mod.load_bundle()); b["matriz"]["notas"] = ""
        self.assertIn("CONTRABANDO_TEXTO_LIVRE", mod.check(b))

    def test_mutacao_prova_hw_bool_e_negativo_reprovam(self):
        for v in (False, True, -1, "0"):
            b = copy.deepcopy(mod.load_bundle()); b["matriz"]["prova_hw"] = v
            self.assertIn("PROVA_HW_INVENTADA", mod.check(b), repr(v))

    def test_cross_proibicao_removida_reprova(self):
        b = copy.deepcopy(mod.load_bundle())
        b["proibicoes"]["proibidas"] = [x for x in b["proibicoes"]["proibidas"]
                                        if x["codigo"] != "CONFUNDIR_THP_COM_HUGETLB"]
        erros = mod.check(b)
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_THP_SEM_PROIBICAO", erros)

    def test_cli_pass_no_go(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "hugetlb15_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["hugetlb_rodin_proven"], False)
        self.assertIs(out["pagina_alegada"], False)

    def test_cli_fixture_fail_rc1(self):
        f = sorted((LANE / "fixtures").glob("*.json"))[0]
        r = subprocess.run([sys.executable, "-B", str(LANE / "hugetlb15_checker.py"),
                            "--fixture", str(f)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(json.loads(r.stdout)["resultado"], "FAIL")

    def test_sem_pyc_na_lane(self):
        self.assertEqual(list(LANE.rglob("*.pyc")), [])
        self.assertEqual(list(LANE.rglob("__pycache__")), [])


if __name__ == "__main__":
    unittest.main()
