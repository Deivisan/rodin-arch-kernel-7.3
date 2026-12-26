import copy, importlib.util, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w15-73-thp15"
spec = importlib.util.spec_from_file_location("thp15_checker", LANE / "thp15_checker.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
mspec = importlib.util.spec_from_file_location("thp15_modelo", LANE / "thp15_modelo.py")
modelo = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(modelo)


class Thp15(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(mod.check(mod.load_bundle()), [])

    def test_todos_docs_nao_flashable(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["authorizes_probe"], False)
            self.assertIs(doc["authorizes_write"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_THP15")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertEqual((doc["lane"], doc["kernel"], doc["soc"]),
                             ("w15-73-thp15", "7.3", "MT6899"))

    def test_nenhuma_hugepage_alegada(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["hugepage_alegada_rodin"], False)

    def test_presenca_toda_null(self):
        pre = mod.load_bundle()["presenca"]
        for campo in ("config_thp_presenca", "sysfs_thp_presenca",
                      "khugepaged_presenca", "hugepage_ativa_rodin",
                      "tamanho_hugepage_rodin", "contagem_hugepages_rodin"):
            self.assertIsNone(pre[campo], campo)

    def test_ausencia_tambem_nao_afirmada(self):
        # presenca null != False: afirmar ausencia tambem falha
        b = mod.load_bundle(); b["presenca"]["config_thp_presenca"] = False
        self.assertIn("PRESENCA_THP_AFIRMADA", mod.check(b))
        b = mod.load_bundle(); b["desenho"]["matriz"][0]["presenca_rodin"] = False
        self.assertIn("PRESENCA_MATRIZ_AFIRMADA", mod.check(b))

    def test_matriz_desenho_sem_selecao(self):
        des = mod.load_bundle()["desenho"]
        self.assertIsNone(des["modo_selecionado"])
        self.assertIsNone(des["modo_atual_rodin"])
        self.assertEqual([m["codigo"] for m in des["matriz"]],
                         ["enabled", "defrag", "shmem_enabled",
                          "khugepaged", "madvise", "use_zero_page"])
        for m in des["matriz"]:
            self.assertIsNone(m["presenca_rodin"])
            self.assertIsNone(m["ativo_rodin"])
            self.assertIs(m["selecionado"], False)
            self.assertIs(m["recomendado"], False)
            self.assertIs(m["aplicado"], False)
            self.assertGreaterEqual(len(m["opcoes"]), 2)

    def test_ordens_abstratas_aritmetica(self):
        self.assertEqual(modelo.multiplicador(0), 1)
        self.assertEqual(modelo.multiplicador(4), 16)
        with self.assertRaises(ValueError):
            modelo.multiplicador(True)
        for o in mod.load_bundle()["desenho"]["ordens_abstratas"]:
            self.assertEqual(o["multiplicador"], modelo.multiplicador(o["ordem"]))
            self.assertIs(o["afirmada_para_rodin"], False)

    def test_sinais_sem_fonte_nem_valor(self):
        sinais = mod.load_bundle()["presenca"]["sinais"]
        self.assertEqual(len(sinais), 9)
        for s in sinais:
            self.assertIsNone(s["presenca_rodin"])
            self.assertIsNone(s["valor_rodin"])
            self.assertIsNone(s["fonte"])
            self.assertIs(s["provado"], False)

    def test_proibidas_bloqueadas(self):
        pro = mod.load_bundle()["proibicoes"]
        self.assertIsNone(pro["alvo_sysfs"])
        self.assertEqual(len(pro["proibidas"]), 12)
        for x in pro["proibidas"]:
            self.assertIs(x["bloqueada"], True)
        cod = {x["codigo"] for x in pro["proibidas"]}
        self.assertIn("HUGEPAGE_ALEGADA_SEM_PROVA", cod)
        self.assertIn("ESCREVER_SYSFS_THP", cod)
        self.assertIn("escrever_enabled", pro["acoes_proibidas"])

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
        b = mod.load_bundle(); b["desenho"]["authorizes_flash"] = 0
        self.assertIn("AUTORIZA_FLASH", mod.check(b))
        b = mod.load_bundle(); b["desenho"]["hugepage_alegada_rodin"] = "false"
        self.assertIn("HUGEPAGE_ALEGADA", mod.check(b))
        b = mod.load_bundle(); b["desenho"]["prova_hw"] = False
        self.assertIn("PROVA_HW_INVENTADA", mod.check(b))

    def test_remover_proibicao_quebra_cross(self):
        b = mod.load_bundle()
        b["proibicoes"]["proibidas"] = [
            x for x in b["proibicoes"]["proibidas"]
            if x["codigo"] != "HUGEPAGE_ALEGADA_SEM_PROVA"]
        erros = mod.check(b)
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_HUGEPAGE_SEM_PROIBICAO", erros)

    def test_tamanho_e_contagem_rejeitados(self):
        b = mod.load_bundle(); b["presenca"]["tamanho_hugepage_rodin"] = 2097152
        self.assertIn("TAMANHO_HUGEPAGE_AFIRMADO", mod.check(b))
        b = mod.load_bundle(); b["presenca"]["contagem_hugepages_rodin"] = 0
        self.assertIn("CONTAGEM_HUGEPAGES_INVENTADA", mod.check(b))

    def test_cli_pass_no_go(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "thp15_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["thp_rodin_proven"], False)
        self.assertIs(out["hugepage_alegada_rodin"], False)
        self.assertIsNone(out["presenca_thp_rodin"])

    def test_cli_fixture_falha(self):
        fx = LANE / "fixtures" / "hugepage-alegada.json"
        r = subprocess.run([sys.executable, "-B", str(LANE / "thp15_checker.py"),
                            "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("HUGEPAGE_ALEGADA", json.loads(r.stdout)["erros"])

    def test_bundle_incompleto(self):
        self.assertEqual(mod.check({}), ["BUNDLE_INCOMPLETO"])
        b = mod.load_bundle(); del b["presenca"]
        self.assertEqual(mod.check(b), ["BUNDLE_INCOMPLETO"])

    def test_mutacao_nao_altera_original(self):
        b = mod.load_bundle()
        orig = copy.deepcopy(b)
        mod.apply_mutation(b, {"op": "set", "caminho": "desenho.prova_hw", "valor": 9})
        self.assertEqual(b, orig)


if __name__ == "__main__":
    unittest.main()
