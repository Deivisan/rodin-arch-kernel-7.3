import copy, importlib.util, json, pathlib, subprocess, sys, unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w9-73-typecpd9"
spec_mod = importlib.util.spec_from_file_location("typecpd9_checker", LAB / "typecpd9_checker.py")
chk = importlib.util.module_from_spec(spec_mod); spec_mod.loader.exec_module(chk)
SPEC = json.loads((LAB / "spec.json").read_text())

class TestTypecpd9(unittest.TestCase):
    def test_spec_passa(self): self.assertEqual(chk.typecpd9_validar(SPEC), [])
    def test_fixture_pass(self):
        s = json.loads((LAB/"fixtures/pass-desenho.json").read_text())
        self.assertEqual(chk.typecpd9_validar(s), [])
    def test_fixtures_fail(self):
        fails = sorted((LAB/"fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(f=f.name):
                self.assertTrue(chk.typecpd9_validar(json.loads(f.read_text())), f.name)
    def test_cli_pass(self):
        r = subprocess.run([sys.executable, str(LAB/"typecpd9_checker.py"), str(LAB/"spec.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
    def test_cli_fail(self):
        r = subprocess.run([sys.executable, str(LAB/"typecpd9_checker.py"),
                            str(LAB/"fixtures/fail-negociacao-alegada.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
    def test_negociacao_nunca_alegada(self):
        self.assertIs(SPEC["pd"]["negociacao_alegada"], False)
        self.assertIsNone(SPEC["pd"]["contrato_ativo"]); self.assertIsNone(SPEC["pd"]["rdo"])
    def test_pdos_null(self):
        for g in ("sink_pdos","source_pdos"):
            for p in SPEC["pd"][g]:
                for k,v in p.items():
                    if k.endswith(("_mv","_ma","_mw")): self.assertIsNone(v, (g,p["id"],k))
                self.assertIs(p["ofertado"], False); self.assertIs(p["aceito"], False)
    def test_pps_null_honesto(self):
        self.assertIsNone(SPEC["pd"]["pps"]["suportado"])
        self.assertIsNone(SPEC["pd"]["pps"]["tensao_solicitada_mv"])
    def test_epr_nao_alegado(self): self.assertIs(SPEC["pd"]["epr"]["alegado"], False)
    def test_roles_null(self):
        for k in ("power_role_atual","data_role_atual","vconn_owner","rp","rd","cc_orientacao"):
            self.assertIsNone(SPEC["roles"][k], k)
    def test_swaps_nao_executados(self):
        for k in ("pr_swap_executado","dr_swap_executado","vconn_swap_executado"):
            self.assertIs(SPEC["roles"][k], False, k)
    def test_altmode_dp_null_honesto(self):
        dp = SPEC["alt_mode"]["dp"]
        for k in ("suportado","svid","pin_assignment","hpd","lanes"): self.assertIsNone(dp[k], k)
        self.assertIs(dp["entered"], False)
    def test_mensagens_nao_executadas(self):
        for m in SPEC["pd"]["mensagens"]:
            self.assertIs(m["enviada"], False); self.assertIs(m["executado"], False)
    def test_matriz_9x6_so_bp(self):
        m = SPEC["matriz_item_gate"]; self.assertEqual(len(m), 9)
        for linha in m.values():
            self.assertEqual(len(linha), 6); self.assertTrue(set(linha) <= {"B","P"})
    def test_gates_bloqueados_ou_pendentes(self):
        self.assertEqual([g["id"] for g in SPEC["gates"]], chk.GATES)
        for g in SPEC["gates"]:
            self.assertIn(g["estado"], ("bloqueado","pendente")); self.assertIs(g["authorizes"], False)
    def test_avaliar_nunca_autoriza(self):
        for mask in range(64):
            gates = [g for i,g in enumerate(chk.GATES) if mask >> i & 1]
            r = chk.typecpd9_avaliar(SPEC, gates)
            self.assertIs(r["authorizes"], False); self.assertIs(r["negociacao_alegada"], False)
    def test_mutacao_authorizes_aninhado(self):
        s = copy.deepcopy(SPEC); s["gates"][0]["authorizes"] = True
        self.assertTrue(chk.typecpd9_validar(s))
    def test_mutacao_dp_suportado_false_tambem_falha(self):
        # null honesto: nem True nem False sem prova
        s = copy.deepcopy(SPEC); s["alt_mode"]["dp"]["suportado"] = False
        self.assertTrue(chk.typecpd9_validar(s))
    def test_herdado_unbound(self):
        self.assertEqual(SPEC["herdado"]["mt6375_tcpc"], "UNBOUND")
        self.assertIsNone(SPEC["herdado"]["vbus_mv"])
    def test_doc(self):
        doc = (ROOT/"docs/swarm/w9-73-typecpd9.md").read_text()
        for t in ("NAO-FLASHABLE","HW=0","authorizes=false","Negociacao nunca alegada","null honesto"):
            self.assertIn(t, doc)

if __name__ == "__main__": unittest.main()
