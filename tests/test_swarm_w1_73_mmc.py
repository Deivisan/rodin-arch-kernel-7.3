import copy, importlib.util, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-mmc"
spec = importlib.util.spec_from_file_location("check_mmc", LANE / "check_mmc.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)

class Mmc73(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(mod.check(mod.load_bundle()), [])
    def test_todos_docs_nao_flashable(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["authorizes_probe"], False)
            self.assertIs(doc["authorizes_write"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_MMC")
            self.assertEqual(doc["prova_hw"], 0)
            self.assertEqual(doc["kernel"], "7.3")
            self.assertEqual(doc["lane"], "w1-73-mmc")
    def test_contagens(self):
        b = mod.load_bundle()
        self.assertEqual(len(b["matriz"]["gates"]), 12)
        self.assertEqual(len(b["matriz"]["evidencias"]), 5)
        self.assertEqual(len(b["matriz"]["celulas"]), 60)
        self.assertEqual(len(b["inventario"]["hosts"]), 4)
        self.assertEqual(len(b["parametros"]["parametros"]), 14)
    def test_matriz_toda_ausente(self):
        b = mod.load_bundle()
        self.assertTrue(all(c["status"] == "ausente" and c["fecha_gate"] is False
                            and c["necessaria"] is True
                            for c in b["matriz"]["celulas"]))
        pares = {(c["gate"], c["evidencia"]) for c in b["matriz"]["celulas"]}
        self.assertEqual(len(pares), 60)
    def test_hosts_desconhecidos(self):
        b = mod.load_bundle()
        self.assertEqual(b["inventario"]["estado_atual"], "desconhecido")
        for h in b["inventario"]["hosts"]:
            self.assertIsNone(h["existe"]); self.assertEqual(h["status"], "desconhecido")
            self.assertIs(h["probe_provado"], False)
            self.assertIs(h["enumeracao_provada"], False)
            self.assertIs(h["permite_uso"], False)
    def test_parametros_null(self):
        b = mod.load_bundle()
        self.assertTrue(all(x["valor"] is None and x["provado"] is False
                            and x["default_seguro_provado"] is False
                            for x in b["parametros"]["parametros"]))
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
    def test_mutacao_bool_zero_rejeitada(self):
        b = mod.load_bundle(); b["matriz"]["authorizes_flash"] = 0
        self.assertIn("AUTORIZA_FLASH", mod.check(b))
        b = mod.load_bundle(); b["matriz"]["prova_hw"] = False
        self.assertIn("PROVA_HW_INVENTADA", mod.check(b))
    def test_mutacao_string_false_rejeitada(self):
        b = mod.load_bundle(); b["inventario"]["authorizes_probe"] = "false"
        self.assertIn("AUTORIZA_PROBE", mod.check(b))
    def test_campo_extra_e_removido(self):
        b = mod.load_bundle(); b["matriz"]["extra"] = 1
        self.assertIn("CAMPO_DESCONHECIDO", mod.check(b))
        b = mod.load_bundle(); del b["parametros"]["notas"]
        self.assertIn("CAMPO_DESCONHECIDO", mod.check(b))
    def test_cross_gate_removido(self):
        b = mod.load_bundle()
        b["matriz"]["gates"].remove("SLOT_SD_EXISTENCIA_NAO_PROVADA")
        erros = mod.check(b)
        self.assertIn("MATRIZ_GATE_AUSENTE", erros)
        self.assertIn("CROSS_SLOT_SEM_GATE", erros)
    def test_contrabando_notas(self):
        for txt in ("dd if=a of=/dev/mmcblk0", "mkfs.ext4 /dev/mmcblk1",
                    "root=/dev/mmcblk0p1", "fastboot flash boot x.img"):
            b = mod.load_bundle(); b["matriz"]["notas"] = txt
            self.assertIn("CONTRABANDO_TEXTO_LIVRE", mod.check(b), txt)
    def test_cli_pass(self):
        ok = subprocess.run([sys.executable, "-B", str(LANE / "check_mmc.py")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0)
        out = json.loads(ok.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["authorizes_probe"], False)
        self.assertIs(out["probe_mmc_proven"], False)
    def test_cli_fixture_fail(self):
        bad = subprocess.run([sys.executable, "-B", str(LANE / "check_mmc.py"),
                              "--fixture", str(LANE / "fixtures/autoriza-flash.json")],
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        out = json.loads(bad.stdout)
        self.assertEqual(out["resultado"], "FAIL")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIn("AUTORIZA_FLASH", out["erros"])
    def test_cli_erro_fixture_inexistente(self):
        bad = subprocess.run([sys.executable, "-B", str(LANE / "check_mmc.py"),
                              "--fixture", str(LANE / "fixtures/nao-existe.json")],
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)
        self.assertIs(json.loads(bad.stdout)["authorizes_write"], False)
if __name__ == "__main__":
    unittest.main()
