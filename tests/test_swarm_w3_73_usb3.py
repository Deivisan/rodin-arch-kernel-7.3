"""Testes w3-73-usb3: DRD USB 7.3, authorizes=false (HW0, NAO-FLASHABLE)."""
import importlib.util, itertools, json, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w3-73-usb3"
spec_mod = importlib.util.spec_from_file_location("checker_w3_usb3", LANE / "checker.py")
checker = importlib.util.module_from_spec(spec_mod)
spec_mod.loader.exec_module(checker)
SPEC = json.loads((LANE / "spec.json").read_text(encoding="utf-8"))


class TestFixtures(unittest.TestCase):
    def test_fixtures(self):
        arquivos = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(arquivos), 13)  # >=12 + pass
        self.assertEqual(len(arquivos), 23)
        for arq in arquivos:
            with self.subTest(fixture=arq.name):
                erros = checker.validar(json.loads(arq.read_text(encoding="utf-8")))
                if arq.name.startswith("pass-"):
                    self.assertEqual(erros, [])
                else:
                    self.assertTrue(erros, f"{arq.name} deveria falhar")

    def test_spec_passa(self):
        self.assertEqual(checker.validar(SPEC), [])


class TestMatrizEEstados(unittest.TestCase):
    def test_forma_6x6_so_bp(self):
        m = SPEC["matriz_estado_gate"]
        self.assertEqual(sorted(m), sorted(checker.ESTADOS))
        celulas = [m[e][g]["estado"] for e in checker.ESTADOS for g in checker.GATES]
        self.assertEqual(len(celulas), 36)
        self.assertLessEqual(set(celulas), {"B", "P"})

    def test_colunas_bloqueio_total(self):
        m = SPEC["matriz_estado_gate"]
        for gate in ("dts-73-usb", "ok-explicito-hw"):
            self.assertTrue(all(m[e][gate]["estado"] == "B" for e in checker.ESTADOS))

    def test_estados_inertes_e_vbus(self):
        for s in SPEC["estados"]:
            self.assertEqual(s["estado"], "somente-desenho")
            self.assertFalse(s["bound"] or s["escritas_executadas"])
            self.assertEqual(s["vbus_modo"], checker.VBUS_POR_ESTADO[s["id"]])
        fontes = [s["id"] for s in SPEC["estados"] if s["vbus_modo"].startswith("source")]
        self.assertEqual(fontes, ["host-otg", "fault-latched"])
        self.assertIn("bloqueado", SPEC["estados"][3]["vbus_modo"])


class TestTransicoes(unittest.TestCase):
    def test_tabela_canonica_e_proibidas(self):
        obtidas = [(t["de"], t["para"]) for t in SPEC["transicoes"]]
        self.assertEqual(len(obtidas), 18)
        for par in checker.PROIBIDAS:
            self.assertNotIn(par, obtidas)
        self.assertEqual([(p["de"], p["para"]) for p in SPEC["transicoes_proibidas"]],
                         checker.PROIBIDAS)

    def test_gadget_host_so_via_detached(self):
        pares = {(t["de"], t["para"]) for t in SPEC["transicoes"]}
        for a in ("gadget-ecm", "gadget-acm"):
            self.assertNotIn((a, "host-otg"), pares)
            self.assertIn((a, "detached"), pares)
        self.assertIn(("detached", "host-otg"), pares)
        self.assertIn(("host-otg", "detached"), pares)

    def test_fault_sem_retry(self):
        rec = SPEC["recuperacao"]
        self.assertFalse(rec["retry_automatico"])
        self.assertEqual(rec["max_tentativas_automaticas"], 0)
        self.assertIsNone(rec["backoff_ms"])
        saidas = [(t["para"], t["gatilho"]) for t in SPEC["transicoes"]
                  if t["de"] == "fault-latched"]
        self.assertEqual(saidas, [("detached", "reset-explicito")])

    def test_resume_mesmo_papel(self):
        for t in SPEC["transicoes"]:
            if t["de"] == "suspenso" and t["gatilho"] == "resume":
                self.assertEqual(t["condicao"], "retoma-mesmo-papel-registrado")


class TestAuthorizesSempreFalse(unittest.TestCase):
    def test_combinacoes_de_gates_2_6(self):
        pares = [(a, b) for a, b, _, _ in checker.TRANSICOES] + checker.PROIBIDAS
        for de, para in pares:
            for r in range(len(checker.GATES) + 1):
                for combo in itertools.combinations(checker.GATES, r):
                    av = checker.avaliar_transicao(SPEC, de, para, combo)
                    self.assertIs(av["authorizes"], False)
                    self.assertIs(av["vbus_authorized"], False)
                    self.assertIs(av["flash_authorized"], False)

    def test_varredura_recursiva_e_chave_extra(self):
        mut = json.loads(json.dumps(SPEC))
        mut["matriz_estado_gate"]["host-otg"]["ok-explicito-hw"]["hw_authorized"] = True
        self.assertTrue(checker.validar(mut))
        mut2 = json.loads(json.dumps(SPEC)); mut2["extra"] = 1
        self.assertTrue(checker.validar(mut2))


class TestDoc(unittest.TestCase):
    def test_doc_matriz_e_travas(self):
        doc = (ROOT / "docs/swarm/w3-73-usb3.md").read_text(encoding="utf-8")
        for termo in checker.ESTADOS + checker.GATES:
            self.assertIn(termo, doc)
        for termo in ("NAO-FLASHABLE", "HW0", "authorizes=false", "sem push",
                      "36 celulas", "23 fixtures", "high-speed",
                      "18 transicoes", "12 proibidas"):
            self.assertIn(termo, doc)


if __name__ == "__main__":
    unittest.main()
