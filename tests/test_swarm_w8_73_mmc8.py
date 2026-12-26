import copy, importlib.util, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w8-73-mmc8"
spec = importlib.util.spec_from_file_location("mmc8_checker", LANE / "mmc8_checker.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
fsm_spec = importlib.util.spec_from_file_location("mmc8_fsm", LANE / "mmc8_fsm.py")
fsm = importlib.util.module_from_spec(fsm_spec); fsm_spec.loader.exec_module(fsm)


class Mmc8(unittest.TestCase):
    def test_bundle_pass_no_go(self):
        self.assertEqual(mod.check(mod.load_bundle()), [])

    def test_todos_docs_nao_flashable(self):
        for doc in mod.load_bundle().values():
            self.assertIs(doc["authorizes_flash"], False)
            self.assertIs(doc["authorizes_probe"], False)
            self.assertIs(doc["authorizes_write"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_MMC8")
            self.assertIs(type(doc["prova_hw"]), int)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertEqual((doc["lane"], doc["kernel"], doc["soc"]),
                             ("w8-73-mmc8", "7.3", "MT6899"))
            self.assertEqual(doc["storage_principal"], "ufs_fora_de_escopo")

    def test_contagens(self):
        b = mod.load_bundle()
        self.assertEqual(len(b["fsm"]["estados"]), 11)
        self.assertEqual(len(b["fsm"]["transicoes"]), 10)
        self.assertEqual(len(b["proibidas"]["proibidas"]), 12)
        self.assertEqual(len(b["erros"]["classes"]), 10)
        self.assertEqual(len(b["proibidas"]["comandos_escrita_proibidos"]), 8)

    def test_estado_rodin_desconhecido_sem_io(self):
        b = mod.load_bundle()
        self.assertEqual(b["fsm"]["estado_atual_rodin"], "desconhecido")
        for x in b["fsm"]["estados"]:
            self.assertIs(x["alcance_provado"], False)
            self.assertIs(x["permite_io"], False)

    def test_transicoes_modeladas_nao_autorizadas(self):
        for t in mod.load_bundle()["fsm"]["transicoes"]:
            self.assertIs(t["autorizada"], False)
            self.assertIs(t["provada_rodin"], False)
            self.assertNotIn(t["comando"], fsm.COMANDOS_ESCRITA)

    def test_data_so_de_tran(self):
        for t in mod.load_bundle()["fsm"]["transicoes"]:
            if t["para"] in ("data", "rcv", "prg"):
                self.assertIn(t["de"], ("tran", "data"))

    def test_proibidas_bloqueadas(self):
        for x in mod.load_bundle()["proibidas"]["proibidas"]:
            self.assertIs(x["bloqueada"], True)

    def test_erros_fail_closed(self):
        for x in mod.load_bundle()["erros"]["classes"]:
            self.assertEqual(x["acao"], "parar_e_reportar")
            self.assertIs(x["retry_automatico"], False)
            self.assertIs(x["power_cycle"], False)
            self.assertIs(x["reenumerar"], False)
            self.assertIsNone(x["timeout_ms"])
            self.assertIsNone(x["tentativas_max"])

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
        b = mod.load_bundle(); b["fsm"]["authorizes_flash"] = 0
        self.assertIn("AUTORIZA_FLASH", mod.check(b))
        b = mod.load_bundle(); b["fsm"]["prova_hw"] = False
        self.assertIn("PROVA_HW_INVENTADA", mod.check(b))
        b = mod.load_bundle(); b["erros"]["authorizes_probe"] = "false"
        self.assertIn("AUTORIZA_PROBE", mod.check(b))

    def test_campo_extra_e_ausente(self):
        b = mod.load_bundle(); b["fsm"]["extra"] = 1
        self.assertIn("CAMPO_DESCONHECIDO", mod.check(b))
        b = mod.load_bundle(); del b["erros"]["notas"]
        self.assertIn("CAMPO_DESCONHECIDO", mod.check(b))

    def test_cross_ufs_sem_proibicao(self):
        b = mod.load_bundle()
        b["proibidas"]["proibidas"] = [
            x for x in b["proibidas"]["proibidas"]
            if x["codigo"] != "CONFUNDIR_UFS_COM_MMCBLK"]
        erros = mod.check(b)
        self.assertIn("PROIBIDAS_INCOMPLETAS", erros)
        self.assertIn("CROSS_UFS_SEM_PROIBICAO", erros)

    def test_cross_io_sem_proibicao(self):
        b = mod.load_bundle()
        b["proibidas"]["proibidas"] = [
            x for x in b["proibidas"]["proibidas"]
            if x["codigo"] != "IO_COM_ESTADO_DESCONHECIDO"]
        self.assertIn("CROSS_IO_SEM_PROIBICAO", mod.check(b))

    def test_contrabando_notas(self):
        for txt in ("dd if=a of=/dev/mmcblk0", "mkfs.ext4 x",
                    "root=/dev/mmcblk0p1", "fastboot flash boot x"):
            b = mod.load_bundle(); b["fsm"]["notas"] = txt
            self.assertIn("CONTRABANDO_TEXTO_LIVRE", mod.check(b), txt)

    def test_modulos_unicos_prefixados(self):
        pys = sorted(p.name for p in LANE.glob("*.py"))
        self.assertEqual(pys, ["mmc8_checker.py", "mmc8_fsm.py"])
        self.assertTrue(all(p.startswith("mmc8_") for p in pys))

    def test_cli_pass_e_fixture_fail(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "mmc8_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out["resultado"], "PASS_NO_GO")
        self.assertIs(out["authorizes_flash"], False)
        self.assertIs(out["authorizes_probe"], False)
        self.assertIs(out["authorizes_write"], False)
        self.assertIs(out["probe_mmc_proven"], False)
        fx = sorted((LANE / "fixtures").glob("*.json"))[0]
        r = subprocess.run([sys.executable, "-B", str(LANE / "mmc8_checker.py"),
                            "--fixture", str(fx)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_cli_erro_rc2(self):
        r = subprocess.run([sys.executable, "-B", str(LANE / "mmc8_checker.py"),
                            "--fixture", str(LANE / "fixtures" / "nao-existe.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIs(json.loads(r.stdout)["authorizes_write"], False)

    def test_bundle_vazio_e_incompleto(self):
        self.assertEqual(mod.check({}), ["BUNDLE_INCOMPLETO"])
        b = mod.load_bundle(); del b["erros"]
        self.assertEqual(mod.check(b), ["BUNDLE_INCOMPLETO"])


if __name__ == "__main__":
    unittest.main()
