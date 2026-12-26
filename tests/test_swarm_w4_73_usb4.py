"""Testes w4-73-usb4: ordem bring-up/teardown USB 7.3, authorizes=false."""
import importlib.util, itertools, json, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w4-73-usb4"
spec_mod = importlib.util.spec_from_file_location("checker_w4_usb4", LANE / "checker.py")
checker = importlib.util.module_from_spec(spec_mod)
spec_mod.loader.exec_module(checker)
SPEC = json.loads((LANE / "spec.json").read_text(encoding="utf-8"))


class TestFixtures(unittest.TestCase):
    def test_fixtures(self):
        arquivos = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(arquivos), 13)  # >=12 + pass
        self.assertEqual(len(arquivos), 28)
        for arq in arquivos:
            with self.subTest(fixture=arq.name):
                erros = checker.validar(json.loads(arq.read_text(encoding="utf-8")))
                if arq.name.startswith("pass-"):
                    self.assertEqual(erros, [])
                else:
                    self.assertTrue(erros, f"{arq.name} deveria falhar")

    def test_spec_passa(self):
        self.assertEqual(checker.validar(SPEC), [])


class TestOrdem(unittest.TestCase):
    def test_bringup_e_teardown_inverso(self):
        self.assertEqual(SPEC["ordem_bringup_gadget"], checker.GADGET)
        self.assertEqual(SPEC["ordem_bringup_host"], checker.HOST)
        self.assertEqual(SPEC["ordem_teardown_gadget"], list(reversed(checker.GADGET)))
        self.assertEqual(SPEC["ordem_teardown_host"], list(reversed(checker.HOST)))

    def test_prefixo_comum_e_divergencia(self):
        self.assertEqual(checker.GADGET[:4], checker.HOST[:4])
        self.assertFalse(set(checker.GADGET[4:]) & set(checker.HOST[4:]))
        self.assertFalse(SPEC["divergencia"]["gadget_e_host_simultaneos"])
        self.assertFalse(SPEC["divergencia"]["troca_de_trilha_sem_detached"])

    def test_source_nas_pontas_host(self):
        self.assertEqual(checker.HOST[-1], "host-vbus-source-desenho")
        self.assertEqual(SPEC["ordem_teardown_host"][0], "host-vbus-source-desenho")
        fontes = [p["id"] for p in SPEC["passos"] if p["vbus_modo"].startswith("source")]
        self.assertEqual(fontes, ["host-vbus-source-desenho", "fault-latched-rollback"])

    def test_precondicao_e_passo_anterior(self):
        por_id = {p["id"]: p for p in SPEC["passos"]}
        for ordem in (checker.GADGET, checker.HOST):
            for anterior, atual in zip(ordem, ordem[1:]):
                self.assertEqual(por_id[atual]["precondicao"], anterior)

    def test_rollback_todos_os_prefixos(self):
        for ordem in (checker.GADGET, checker.HOST):
            for n in range(len(ordem) + 1):
                rb = checker.rollback_prefixo(ordem, n)
                self.assertEqual(rb["passos_rollback"], list(reversed(ordem[:n])))
                self.assertIs(rb["authorizes"], False)
                self.assertIs(rb["vbus_authorized"], False)
        self.assertEqual(checker.rollback_prefixo(["x"], 1)["passos_rollback"], [])
        self.assertEqual(checker.rollback_prefixo(checker.HOST, 99)["passos_rollback"], [])

    def test_passos_inertes_sem_numeros_inventados(self):
        for p in SPEC["passos"]:
            self.assertEqual(p["estado"], "somente-desenho")
            self.assertFalse(p["executado"])
            self.assertIsNone(p["timeout_ms"])
            self.assertEqual(p["tentativas_automaticas"], 0)
        self.assertIsNone(SPEC["energia"]["vbus_mv"])
        self.assertIsNone(SPEC["energia"]["vbus_ma"])


class TestMatriz(unittest.TestCase):
    def test_forma_10x6_so_bp(self):
        m = SPEC["matriz_passo_gate"]
        self.assertEqual(sorted(m), sorted(checker.PASSOS))
        celulas = [m[p][g]["estado"] for p in checker.PASSOS for g in checker.GATES]
        self.assertEqual(len(celulas), 60)
        self.assertLessEqual(set(celulas), {"B", "P"})

    def test_colunas_bloqueio_total(self):
        m = SPEC["matriz_passo_gate"]
        for gate in ("dts-73-usb", "ok-explicito-hw"):
            self.assertTrue(all(m[p][gate]["estado"] == "B" for p in checker.PASSOS))


class TestAuthorizesSempreFalse(unittest.TestCase):
    def test_combinacoes_de_gates_2_6(self):
        for trilha in ("gadget", "host", "desconhecida"):
            for r in range(len(checker.GATES) + 1):
                for combo in itertools.combinations(checker.GATES, r):
                    av = checker.avaliar_sequencia(SPEC, trilha, combo)
                    self.assertIs(av["authorizes"], False)
                    self.assertIs(av["bind_authorized"], False)
                    self.assertIs(av["vbus_authorized"], False)
                    self.assertIs(av["flash_authorized"], False)

    def test_varredura_recursiva_e_chave_extra(self):
        mut = json.loads(json.dumps(SPEC))
        mut["matriz_passo_gate"]["host-vbus-source-desenho"]["vbus-dono-unico"]["hw_authorized"] = True
        self.assertTrue(checker.validar(mut))
        mut2 = json.loads(json.dumps(SPEC)); mut2["extra"] = 1
        self.assertTrue(checker.validar(mut2))


class TestDoc(unittest.TestCase):
    def test_doc_matriz_e_travas(self):
        doc = (ROOT / "docs/swarm/w4-73-usb4.md").read_text(encoding="utf-8")
        for termo in checker.PASSOS + checker.GATES:
            self.assertIn(termo, doc)
        for termo in ("NAO-FLASHABLE", "HW0", "authorizes=false", "sem push",
                      "60 celulas", "28 fixtures", "high-speed",
                      "inverso exato", "ecm-xor-acm"):
            self.assertIn(termo, doc)


if __name__ == "__main__":
    unittest.main()
