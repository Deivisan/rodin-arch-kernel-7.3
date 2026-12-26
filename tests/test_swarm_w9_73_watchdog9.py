import importlib.util, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w9-73-watchdog9"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mod = _load("watchdog9_checker")
modelo = _load("watchdog9_modelo")


class Watchdog9(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(mod.check(mod.load_bundle()), [])

    def test_todos_docs_nao_flashable(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["authorizes"], False)
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["authorizes_probe"], False)
            self.assertIs(doc["authorizes_write"], False)
            self.assertIs(doc["flashable"], False)
            self.assertIs(doc["wdt_armado"], False)
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_WATCHDOG9")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertEqual((doc["lane"], doc["kernel"], doc["soc"]),
                             ("w9-73-watchdog9", "7.3", "MT6899"))

    def test_timeout_pretimeout_nowayout_null(self):
        for doc in mod.load_bundle().values():
            self.assertIsNone(doc["timeout_s"])
            self.assertIsNone(doc["pretimeout_s"])
            self.assertIsNone(doc["nowayout"])

    def test_implicito_sem_clocks_risco_alto(self):
        no = mod.load_bundle()["estado"]["no_dt"]
        self.assertEqual(no["status"], "implicito_sem_disabled")
        self.assertIsNone(no["status_explicito"])
        self.assertEqual(no["clocks"], "desconhecidos")
        self.assertIsNone(no["clocks_fechados"])
        self.assertEqual(no["pode_okay_agora"], "desconhecido")
        self.assertEqual(no["risco"], "alto")
        self.assertEqual(modelo.risco_implicito(
            "implicito_sem_disabled", "desconhecidos"), "alto")
        self.assertNotEqual(modelo.risco_implicito("okay", "fechados"),
                            "baixo")

    def test_defconfig_proposta_nao_prova(self):
        dc = mod.load_bundle()["estado"]["defconfig_proposto"]
        self.assertEqual((dc["WATCHDOG"], dc["MTK_WATCHDOG"]), ("y", "y"))
        self.assertEqual(dc["natureza"], "proposta_nao_prova")
        self.assertIs(dc["provado_rodin"], False)

    def test_handoff_bootloader_desconhecido(self):
        hb = mod.load_bundle()["estado"]["handoff_bootloader"]
        self.assertIsNone(hb["bootloader_armou"])
        self.assertIsNone(hb["bootloader_timeout_s"])
        self.assertIsNone(hb["fonte_primaria"])
        self.assertIs(hb["pet_kernel_provado"], False)

    def test_riscos_bloqueados(self):
        riscos = mod.load_bundle()["estado"]["riscos"]
        self.assertEqual([r["codigo"] for r in riscos], modelo.RISCOS)
        self.assertGreaterEqual(len(riscos), 6)
        for r in riscos:
            self.assertIs(r["bloqueado"], True)
            self.assertIn(r["severidade"], ("alto", "medio"))

    def test_estados_nao_executaveis(self):
        estados = mod.load_bundle()["desenho"]["estados"]
        self.assertEqual([x["codigo"] for x in estados], modelo.ESTADOS)
        for x in estados:
            self.assertIs(x["executavel"], False)
            self.assertIs(x["provado_rodin"], False)

    def test_nowayout_desenho_condicional(self):
        # nowayout null => armado->parado indecidido, nunca liberado.
        self.assertIsNone(modelo.transicao_desenho("armado", "parado", None))
        self.assertIs(modelo.transicao_desenho("armado", "parado", True),
                      False)
        self.assertIs(modelo.transicao_desenho("armado", "parado", False),
                      True)
        self.assertIs(modelo.transicao_desenho("pretimeout", "parado",
                                               False), False)
        self.assertIs(modelo.transicao_desenho("timeout_reset", "armado",
                                               False), False)
        self.assertIs(modelo.transicao_desenho("parado", "armado", False),
                      False)

    def test_relacao_timeout_null_desconhecida(self):
        self.assertIsNone(modelo.relacao_timeout(None, None))
        self.assertIsNone(modelo.relacao_timeout(30, None))
        self.assertTrue(modelo.relacao_timeout(30, 10))
        self.assertFalse(modelo.relacao_timeout(10, 30))
        self.assertFalse(modelo.relacao_timeout(True, 0))

    def test_gates_para_armar_todos_fechados(self):
        gates = mod.load_bundle()["desenho"]["gates_para_armar"]
        self.assertEqual(set(gates), set(modelo.GATES_ARMAR))
        self.assertTrue(all(v is False for v in gates.values()))
        self.assertFalse(modelo.pode_armar(gates))
        self.assertFalse(modelo.pode_armar({}))
        self.assertFalse(modelo.pode_armar(
            {g: True for g in modelo.GATES_ARMAR[:-1]}))

    def test_politica_nunca_armar(self):
        pol = mod.load_bundle()["desenho"]["politica"]
        self.assertIs(pol["nunca_armar_nesta_lane"], True)
        self.assertIs(pol["decidir_nowayout_antes_de_armar"], True)
        self.assertIs(pol["implicito_significa_seguro"], False)
        self.assertIs(pol["armar_autorizado"], False)

    def test_proibidas_bloqueadas(self):
        pro = mod.load_bundle()["proibicoes"]
        self.assertEqual([x["codigo"] for x in pro["proibidas"]],
                         modelo.PROIBIDAS)
        self.assertGreaterEqual(len(pro["proibidas"]), 12)
        for x in pro["proibidas"]:
            self.assertIs(x["bloqueada"], True)
        for acao in ("armar-wdt", "pet-wdt", "set-timeout",
                     "set-nowayout", "flash", "reboot", "fastboot"):
            self.assertIn(acao, pro["acoes_proibidas"])

    def test_fixtures_todas_falham(self):
        fxs = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fxs), 12)
        for fx in fxs:
            d = json.loads(fx.read_text())
            self.assertIs(d["authorizes"], False, fx.name)
            self.assertIs(d["authorizes_flash"], False, fx.name)
            erros = mod.check(mod.apply_mutation(mod.load_bundle(),
                                                 d["mutacao"]))
            self.assertIn(d["codigo_esperado"], erros, fx.name)

    def test_bool_int_e_string_rejeitados(self):
        b = mod.load_bundle(); b["estado"]["authorizes_flash"] = 0
        self.assertIn("AUTORIZA_FLASH", mod.check(b))
        b = mod.load_bundle(); b["estado"]["wdt_armado"] = "false"
        self.assertIn("WDT_ARMADO", mod.check(b))
        b = mod.load_bundle(); b["estado"]["prova_hw"] = False
        self.assertIn("PROVA_HW_INVENTADA", mod.check(b))
        b = mod.load_bundle(); b["estado"]["nowayout"] = 0
        self.assertIn("NOWAYOUT_DECIDIDO_SEM_PROVA", mod.check(b))

    def test_remover_armar_quebra_cross(self):
        b = mod.load_bundle()
        b["proibicoes"]["proibidas"] = [
            x for x in b["proibicoes"]["proibidas"]
            if x["codigo"] != "ARMAR_WDT"]
        erros = mod.check(b)
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_IMPLICITO_SEM_PROIBICAO_ARMAR", erros)

    def test_remover_set_timeout_quebra_cross(self):
        b = mod.load_bundle()
        b["proibicoes"]["proibidas"] = [
            x for x in b["proibicoes"]["proibidas"]
            if x["codigo"] != "SET_TIMEOUT"]
        self.assertIn("CROSS_TIMEOUT_SEM_PROIBICAO", mod.check(b))

    def test_cli_rc(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE / "watchdog9_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("PASS_NO_GO_WATCHDOG9", ok.stdout)
        fx = sorted((LANE / "fixtures").glob("*.json"))[0]
        bad = subprocess.run(
            [sys.executable, "-B", str(LANE / "watchdog9_checker.py"),
             "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        uso = subprocess.run(
            [sys.executable, "-B", str(LANE / "watchdog9_checker.py"),
             "--nope"], capture_output=True, text=True)
        self.assertEqual(uso.returncode, 2)


if __name__ == "__main__":
    unittest.main()
