import copy, importlib.util, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w15-73-swap15"
spec = importlib.util.spec_from_file_location("swap15_checker", LANE / "swap15_checker.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
mspec = importlib.util.spec_from_file_location("swap15_modelo", LANE / "swap15_modelo.py")
modelo = importlib.util.module_from_spec(mspec); mspec.loader.exec_module(modelo)


class Swap15(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(mod.check(mod.load_bundle()), [])

    def test_todos_docs_nao_flashable(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["authorizes_probe"], False)
            self.assertIs(doc["authorizes_write"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_SWAP15")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertEqual((doc["lane"], doc["kernel"], doc["soc"]),
                             ("w15-73-swap15", "7.3", "MT6899"))

    def test_presenca_e_atividade_null_sem_swapon_alegado(self):
        for doc in mod.load_bundle().values():
            self.assertIsNone(doc["presenca_swap_rodin"])
            self.assertIsNone(doc["swap_ativo_rodin"])
            self.assertIs(doc["swapon_alegado"], False)

    def test_topologias_desenhadas_presenca_null(self):
        tops = mod.load_bundle()["matriz"]["topologias"]
        self.assertEqual([t["codigo"] for t in tops],
                         [c for c, _ in modelo.TOPOLOGIAS])
        self.assertEqual(len(tops), 6)
        for t in tops:
            self.assertIsNone(t["presenca_rodin"])
            self.assertIsNone(t["ativo_rodin"])
            self.assertIsNone(t["caminho_rodin"])
            self.assertIsNone(t["prioridade_rodin"])
            self.assertIsNone(t["fonte_presenca"])
            self.assertIs(t["selecionada"], False)
            self.assertIs(t["recomendada"], False)
            self.assertIs(t["aplicada"], False)

    def test_zram_so_referencia_sem_duplicar_zram9(self):
        b = mod.load_bundle()
        self.assertEqual(b["matriz"]["referencia_zram9"],
                         "w9-73-zram9:apenas_referencia")
        zram = [t for t in b["matriz"]["topologias"]
                if t["familia"] == "referencia_zram9"]
        self.assertEqual(len(zram), 1)
        # Sem campos de dimensionamento/algoritmo da zram9 nesta lane.
        for t in b["matriz"]["topologias"]:
            for campo in ("fracao_min", "fracao_max", "disksize",
                          "comp_algorithm", "ratio_min", "algoritmo"):
                self.assertNotIn(campo, t)

    def test_superficies_presenca_e_valor_null(self):
        sups = mod.load_bundle()["matriz"]["superficies"]
        self.assertEqual([s["codigo"] for s in sups], modelo.SUPERFICIES)
        for s in sups:
            self.assertIsNone(s["presenca_rodin"])
            self.assertIsNone(s["valor_rodin"])
            self.assertIs(s["observada"], False)

    def test_cadeia_desenhada_nenhuma_etapa_executada(self):
        etapas = mod.load_bundle()["cadeia"]["etapas"]
        self.assertEqual([(x["codigo"], x["ordem"]) for x in etapas],
                         modelo.ETAPAS)
        self.assertTrue(modelo.ordem_valida(etapas))
        for x in etapas:
            self.assertIs(x["executada"], False)
            self.assertIsNone(x["evidencia"])
            self.assertIs(x["gate_bloqueado"], True)

    def test_presenca_false_tambem_falha(self):
        # false afirmaria ausencia sem prova; so null e desconhecido.
        self.assertTrue(modelo.presenca_eh_null(None))
        self.assertFalse(modelo.presenca_eh_null(False))
        self.assertFalse(modelo.presenca_eh_null(True))
        b = mod.load_bundle()
        b["matriz"]["topologias"][0]["presenca_rodin"] = False
        self.assertIn("PRESENCA_RODIN_AFIRMADA", mod.check(b))

    def test_proibidas_bloqueadas(self):
        proib = mod.load_bundle()["proibicoes"]["proibidas"]
        self.assertEqual(len(proib), 12)
        self.assertEqual(proib[0]["codigo"], "SWAPON_SEM_PROVA")
        for x in proib:
            self.assertIs(x["bloqueada"], True)
        acoes = mod.load_bundle()["proibicoes"]["acoes_proibidas"]
        for acao in ("swapon", "swapoff", "mkswap", "editar_fstab",
                     "set_swappiness"):
            self.assertIn(acao, acoes)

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
        b = mod.load_bundle(); b["matriz"]["swapon_alegado"] = "false"
        self.assertIn("SWAPON_ALEGADO", mod.check(b))
        b = mod.load_bundle(); b["matriz"]["prova_hw"] = False
        self.assertIn("PROVA_HW_INVENTADA", mod.check(b))

    def test_remover_swapon_quebra_cross(self):
        b = mod.load_bundle()
        b["proibicoes"]["proibidas"] = [
            x for x in b["proibicoes"]["proibidas"]
            if x["codigo"] != "SWAPON_SEM_PROVA"]
        erros = mod.check(b)
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_SWAPON_SEM_PROIBICAO", erros)

    def test_cli_pass_no_go(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "swap15_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIsNone(out["presenca_swap_rodin"])
        self.assertIsNone(out["swap_ativo_rodin"])
        self.assertIs(out["swapon_alegado"], False)

    def test_cli_fixture_falha(self):
        fx = LANE / "fixtures" / "swapon-alegado.json"
        r = subprocess.run([sys.executable, "-B", str(LANE / "swap15_checker.py"),
                            "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("SWAPON_ALEGADO", json.loads(r.stdout)["erros"])

    def test_bundle_incompleto(self):
        self.assertEqual(mod.check({}), ["BUNDLE_INCOMPLETO"])
        b = mod.load_bundle(); del b["cadeia"]
        self.assertEqual(mod.check(b), ["BUNDLE_INCOMPLETO"])

    def test_mutacao_nao_altera_original(self):
        b = mod.load_bundle()
        orig = copy.deepcopy(b)
        mod.apply_mutation(b, {"op": "set", "caminho": "matriz.prova_hw", "valor": 9})
        self.assertEqual(b, orig)


if __name__ == "__main__":
    unittest.main()
