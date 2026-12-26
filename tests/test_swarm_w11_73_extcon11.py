import copy, importlib.util, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w11-73-extcon11"
spec_mod = importlib.util.spec_from_file_location(
    "extcon11_checker", LAB / "extcon11_checker.py")
chk = importlib.util.module_from_spec(spec_mod); spec_mod.loader.exec_module(chk)
SPEC = json.loads((LAB / "spec.json").read_text())

class TestExtcon11(unittest.TestCase):
    def test_spec_passa(self): self.assertEqual(chk.extcon11_validar(SPEC), [])
    def test_fixture_pass(self):
        s = json.loads((LAB / "fixtures/pass-desenho.json").read_text())
        self.assertEqual(chk.extcon11_validar(s), [])
    def test_fixtures_fail(self):
        fails = sorted((LAB / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(f=f.name):
                self.assertTrue(chk.extcon11_validar(json.loads(f.read_text())), f.name)
    def test_cli_pass(self):
        r = subprocess.run([sys.executable, str(LAB / "extcon11_checker.py"),
                            str(LAB / "spec.json")], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    def test_cli_fail(self):
        r = subprocess.run([sys.executable, str(LAB / "extcon11_checker.py"),
                            str(LAB / "fixtures/fail-estado-usb-attached.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
    def test_cli_sem_args_rc2(self):
        r = subprocess.run([sys.executable, str(LAB / "extcon11_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
    def test_estados_null(self):
        self.assertEqual([e["id"] for e in SPEC["estados"]], chk.ESTADOS)
        for e in SPEC["estados"]:
            for k in ("estado_atual", "attached", "valor_raw", "consumidor"):
                self.assertIsNone(e[k], (e["id"], k))
            self.assertIs(e["notificado"], False)
    def test_attached_false_tambem_falha(self):
        # null honesto: nem conectado nem desconectado sem prova
        s = copy.deepcopy(SPEC); s["estados"][0]["attached"] = False
        self.assertTrue(chk.extcon11_validar(s))
    def test_provider_null_honesto(self):
        self.assertIsNone(SPEC["provider"]["suportado"])
        self.assertIsNone(SPEC["provider"]["provider_atual"])
        self.assertIs(SPEC["provider"]["bound"], False)
        s = copy.deepcopy(SPEC); s["provider"]["suportado"] = False
        self.assertTrue(chk.extcon11_validar(s))
    def test_transicoes_nao_executadas(self):
        for t in SPEC["transicoes"]:
            self.assertIs(t["executada"], False)
            self.assertIsNone(t["timestamp"]); self.assertIsNone(t["seq"])
    def test_deteccao_null(self):
        for k in ("id_pin", "vbus_detect", "bc12_tipo", "debounce_ms",
                  "limiar_mv", "irq", "gpio", "adc_canal"):
            self.assertIsNone(SPEC["deteccao"][k], k)
        self.assertIs(SPEC["deteccao"]["irq_disparada"], False)
    def test_notifier_nao_emitido(self):
        n = SPEC["notifier"]
        self.assertIs(n["registrado"], False); self.assertIs(n["uevent_emitido"], False)
        self.assertIsNone(n["eventos_emitidos"]); self.assertIsNone(n["sysfs_state"])
    def test_consumidores_desligados(self):
        for c in SPEC["consumidores"]:
            self.assertIs(c["ligado"], False); self.assertIsNone(c["estado_recebido"])
    def test_matriz_9x6_so_bp(self):
        m = SPEC["matriz_item_gate"]; self.assertEqual(len(m), 9)
        for linha in m.values():
            self.assertEqual(len(linha), 6); self.assertTrue(set(linha) <= {"B", "P"})
    def test_gates_bloqueados_ou_pendentes(self):
        self.assertEqual([g["id"] for g in SPEC["gates"]], chk.GATES)
        for g in SPEC["gates"]:
            self.assertIn(g["estado"], ("bloqueado", "pendente"))
            self.assertIs(g["authorizes"], False)
    def test_avaliar_nunca_autoriza(self):
        for mask in range(64):
            gates = [g for i, g in enumerate(chk.GATES) if mask >> i & 1]
            r = chk.extcon11_avaliar(SPEC, gates)
            self.assertIs(r["authorizes"], False); self.assertIs(r["estado_alegado"], False)
    def test_mutacao_authorizes_aninhado(self):
        s = copy.deepcopy(SPEC); s["gates"][0]["authorizes"] = True
        self.assertTrue(chk.extcon11_validar(s))
    def test_mutacao_authorizes_string(self):
        s = copy.deepcopy(SPEC); s["authorizes"] = "false"
        self.assertTrue(chk.extcon11_validar(s))
    def test_hw_proof_bool_int(self):
        for v in (False, True, 1, -1, "0"):
            s = copy.deepcopy(SPEC); s["hw_proof"] = v
            self.assertTrue(chk.extcon11_validar(s), repr(v))
    def test_spec_vazio_e_nao_objeto(self):
        for v in ({}, [], None, "x", 0):
            self.assertTrue(chk.extcon11_validar(v), repr(v))
    def test_herdado_unbound(self):
        self.assertEqual(SPEC["herdado"]["mt6375_tcpc"], "UNBOUND")
        self.assertEqual(SPEC["herdado"]["mt6375_chg"], "UNBOUND")
        self.assertIsNone(SPEC["herdado"]["vbus_mv"])
    def test_doc(self):
        doc = (ROOT / "docs/swarm/w11-73-extcon11.md").read_text()
        for t in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                  "Estado nunca alegado", "null honesto"):
            self.assertIn(t, doc)

if __name__ == "__main__":
    unittest.main()
