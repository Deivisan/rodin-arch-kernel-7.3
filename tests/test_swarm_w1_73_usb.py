"""Testes w1-73-usb: mapa USB 7.3, authorizes=false (HW0, NAO-FLASHABLE)."""
import importlib.util, itertools, json, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-usb"
spec_mod = importlib.util.spec_from_file_location("checker_w1_usb", LANE / "checker.py")
checker = importlib.util.module_from_spec(spec_mod)
spec_mod.loader.exec_module(checker)
SPEC = json.loads((LANE / "spec.json").read_text(encoding="utf-8"))


class TestFixtures(unittest.TestCase):
    def test_fixtures(self):
        arquivos = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(arquivos), 13)  # >=12 + pass
        for arq in arquivos:
            with self.subTest(fixture=arq.name):
                erros = checker.validar(json.loads(arq.read_text(encoding="utf-8")))
                if arq.name.startswith("pass-"):
                    self.assertEqual(erros, [])
                else:
                    self.assertTrue(erros, f"{arq.name} deveria falhar")

    def test_spec_passa(self):
        self.assertEqual(checker.validar(SPEC), [])


class TestMatriz(unittest.TestCase):
    def test_forma_6x7_so_bp(self):
        m = SPEC["matriz_funcao_gate"]
        self.assertEqual(sorted(m), sorted(checker.FUNCOES))
        celulas = [m[f][g]["estado"] for f in checker.FUNCOES for g in checker.GATES]
        self.assertEqual(len(celulas), 42)
        self.assertLessEqual(set(celulas), {"B", "P"})
        self.assertIn("B", celulas)

    def test_colunas_bloqueio_total(self):
        m = SPEC["matriz_funcao_gate"]
        for gate in ("dts-73-usb", "ok-explicito-hw"):
            self.assertTrue(all(m[f][gate]["estado"] == "B" for f in checker.FUNCOES))

    def test_funcoes_inertes(self):
        for f in SPEC["funcoes"]:
            self.assertEqual(f["estado"], "somente-desenho")
            self.assertFalse(f["bound"] or f["escritas_executadas"] or f["sourceia_vbus"])


class TestAuthorizesSempreFalse(unittest.TestCase):
    def test_combinacoes_de_gates_2_7_por_funcao(self):
        for funcao in checker.FUNCOES:
            for r in range(len(checker.GATES) + 1):
                for combo in itertools.combinations(checker.GATES, r):
                    av = checker.avaliar_funcao(SPEC, funcao, combo)
                    self.assertIs(av["authorizes"], False)
                    self.assertIs(av["bind_authorized"], False)
                    self.assertIs(av["vbus_authorized"], False)
                    self.assertIs(av["flash_authorized"], False)
                    self.assertEqual(av["estado"], "somente-desenho")

    def test_funcao_desconhecida(self):
        self.assertIs(checker.avaliar_funcao(SPEC, "superspeed-host")["authorizes"], False)

    def test_varredura_recursiva(self):
        mut = json.loads(json.dumps(SPEC))
        mut["matriz_funcao_gate"]["phy-xs"]["ok-explicito-hw"]["hw_authorized"] = True
        self.assertTrue(checker.validar(mut))


class TestIdentidadeEOrdem(unittest.TestCase):
    def test_identidade_travada(self):
        i = SPEC["identidade_desenho"]
        self.assertEqual(i["phy_tipo"], "xs-phy"); self.assertFalse(i["phy_tphy"])
        self.assertEqual(i["mtu3_compatible"], "mediatek,mtu3")
        self.assertEqual(i["tcpc_estado"], "proposta"); self.assertFalse(i["tcpc_merged"])
        self.assertEqual(i["maximum_speed"], "high-speed"); self.assertFalse(i["superspeed"])

    def test_energia(self):
        e = SPEC["energia"]
        self.assertEqual(e["vbus_dono"], "nenhum-ate-gate")
        self.assertTrue(e["vbus_dono_unico"]); self.assertFalse(e["vusb33_e_vbus"])
        self.assertIsNone(e["vbus_mv"])

    def test_precedencias_e_teardown(self):
        ordem = SPEC["ordem_ativacao"]
        pos = {f: i for i, f in enumerate(ordem)}
        for a, b in checker.PRECEDENCIA:
            self.assertLess(pos[a], pos[b])
        self.assertEqual(SPEC["ordem_teardown"], list(reversed(ordem)))
        self.assertEqual(ordem[-1], "host-otg")


class TestDoc(unittest.TestCase):
    def test_doc_matriz_e_travas(self):
        doc = (ROOT / "docs/swarm/w1-73-usb.md").read_text(encoding="utf-8")
        for termo in checker.FUNCOES + checker.GATES:
            self.assertIn(termo, doc)
        for termo in ("NAO-FLASHABLE", "HW0", "authorizes=false", "sem push",
                      "42 celulas", "20 fixtures", "high-speed"):
            self.assertIn(termo, doc)


if __name__ == "__main__":
    unittest.main()
