"""Testes w15-73-audit15: auditoria de desenho, presenca null, sem log.

Offline, stdlib. NAO-FLASHABLE/NO_GO_AUDIT15, prova_hw=0,
authorizes=false; presenca null honesto (nem true nem false) e
nenhum log alegado. Fail-closed: vazio/"false"/bool-como-int/
negativo/authorizes!=false/prova_hw!=0/log reprovam.
"""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w15-73-audit15"
sys.path.insert(0, str(LANE_DIR))


def _load(name):
    spec = importlib.util.spec_from_file_location(
        name, LANE_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


modelo = _load("audit15_modelo")
gen = _load("audit15_gen")
checker = _load("audit15_checker")


def mut(bundle, caminho, valor):
    return checker.apply_mutation(
        bundle, {"op": "set", "caminho": caminho, "valor": valor})


class TestAudit15(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = checker.load_bundle()

    def test_bundle_em_disco_passa_no_go(self):
        self.assertEqual(checker.check(self.bundle), [])
        for doc in self.bundle.values():
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_AUDIT15")
            self.assertIs(doc["authorizes"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertIs(type(doc["prova_hw"]), int)

    def test_gen_igual_aos_arquivos(self):
        self.assertEqual(gen.build_bundle(), self.bundle)
        for chave, nome in gen.FILES.items():
            self.assertEqual((LANE_DIR / nome).read_text(),
                             gen.render(gen.build_bundle()[chave]))

    def test_presenca_null_honesto(self):
        self.assertIsNone(self.bundle["desenho"]["presente_rodin"])
        for linha in self.bundle["matriz"]["matriz"]:
            self.assertIsNone(linha["presente_rodin"])
            self.assertIs(linha["provado_rodin"], False)
        for doc in self.bundle.values():
            self.assertIs(doc["presenca_alegada"], False)

    def test_presenca_true_e_false_reprovam(self):
        for valor in (True, False, "presente", 0, 1):
            b = mut(self.bundle, "desenho.presente_rodin", valor)
            self.assertIn("PRESENCA_AFIRMADA_SEM_PROVA",
                          checker.check(b), valor)

    def test_sem_log_alegado(self):
        des = self.bundle["desenho"]
        for campo in ("log", "fonte_log", "trecho_log",
                      "timestamp_log"):
            self.assertIsNone(des[campo], campo)
        for doc in self.bundle.values():
            self.assertIs(doc["log_alegado"], False)
        for linha in self.bundle["matriz"]["matriz"]:
            self.assertIsNone(linha["log"])
            self.assertIsNone(linha["resultado_hw"])

    def test_log_em_qualquer_campo_reprova(self):
        for caminho in ("desenho.log", "desenho.fonte_log",
                        "desenho.trecho_log", "desenho.timestamp_log",
                        "matriz.matriz.3.log"):
            b = mut(self.bundle, caminho, "citado")
            self.assertIn("LOG_ALEGADO_SEM_LOG", checker.check(b),
                          caminho)

    def test_matriz_eixo_alvo_desenho(self):
        mat = self.bundle["matriz"]
        self.assertEqual(mat["eixos"], modelo.EIXOS)
        self.assertGreaterEqual(len(mat["matriz"]), 12)
        for linha in mat["matriz"]:
            self.assertIn(linha["eixo"], modelo.EIXOS)
            self.assertIn(linha["alvo"], modelo.ALVOS)

    def test_auditoria_hw_nao_alegada(self):
        self.assertIs(
            self.bundle["desenho"]["auditoria_executada_hw"], False)
        b = mut(self.bundle, "desenho.auditoria_executada_hw", True)
        self.assertIn("AUDITORIA_HW_ALEGADA", checker.check(b))

    def test_authorizes_todos_false_estritos(self):
        for campo in ("authorizes", "authorizes_flash",
                      "authorizes_probe", "authorizes_write"):
            for valor in (True, "false", 0, 1, None):
                b = mut(self.bundle, f"matriz.{campo}", valor)
                self.assertNotEqual(checker.check(b), [],
                                    (campo, valor))

    def test_prova_hw_tipo_estrito(self):
        for valor in (1, -1, True, False, "0", 0.0, None):
            b = mut(self.bundle, "matriz.prova_hw", valor)
            self.assertIn("PROVA_HW_INVENTADA", checker.check(b),
                          valor)

    def test_notas_sem_contrabando(self):
        for notas in ("Segundo o dmesg ok.", "Trecho [    0.000000] x",
                      "probe ok no rodin", "log confirma presenca",
                      "testado no rodin", ""):
            b = mut(self.bundle, "matriz.notas", notas)
            self.assertNotEqual(checker.check(b), [], notas)

    def test_regras_e_proibicoes_intactas(self):
        self.assertEqual(self.bundle["desenho"]["regras"],
                         modelo.REGRAS)
        self.assertEqual(self.bundle["proibicoes"]["proibidas"],
                         modelo.PROIBIDAS)
        self.assertEqual(
            self.bundle["proibicoes"]["acoes_proibidas"],
            modelo.ACOES_PROIBIDAS)

    def test_campo_extra_ou_ausente_reprova(self):
        b = mut(self.bundle, "matriz.extra", 1)
        self.assertIn("CAMPO_DESCONHECIDO_OU_AUSENTE",
                      checker.check(b))
        b = copy.deepcopy(self.bundle)
        del b["desenho"]["log"]
        self.assertIn("CAMPO_DESCONHECIDO_OU_AUSENTE",
                      checker.check(b))

    def test_bundle_vazio_ou_incompleto_reprova(self):
        self.assertEqual(checker.check({}), ["BUNDLE_INCOMPLETO"])
        self.assertEqual(checker.check(None), ["BUNDLE_INCOMPLETO"])
        b = copy.deepcopy(self.bundle)
        del b["matriz"]
        self.assertEqual(checker.check(b), ["BUNDLE_INCOMPLETO"])

    def test_helpers_modelo(self):
        self.assertTrue(modelo.presenca_valida(None))
        self.assertFalse(modelo.presenca_valida(True))
        self.assertFalse(modelo.presenca_valida(False))
        self.assertTrue(modelo.log_valido(None))
        self.assertFalse(modelo.log_valido(""))
        self.assertTrue(modelo.alegacao_permitida(False))
        self.assertFalse(modelo.alegacao_permitida(0))

    def test_fixtures_todas_fail_com_codigo(self):
        fixtures = sorted((LANE_DIR / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for fx_path in fixtures:
            fx = json.loads(fx_path.read_text())
            self.assertIs(fx["authorizes"], False, fx_path.name)
            self.assertEqual(fx["rotulo"], "NAO-FLASHABLE")
            erros = checker.check(checker.apply_mutation(
                gen.build_bundle(), fx["mutacao"]))
            self.assertIn(fx["codigo_esperado"], erros, fx_path.name)

    def test_cli_checker_e_gen_check(self):
        for args in (["audit15_checker.py"],
                     ["audit15_gen.py", "--check"]):
            r = subprocess.run(
                [sys.executable, "-B", str(LANE_DIR / args[0])] +
                args[1:], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("PASS", r.stdout)

    def test_cli_fixture_reprova_com_codigo(self):
        fx = LANE_DIR / "fixtures" / "log-alegado.json"
        r = subprocess.run(
            [sys.executable, "-B",
             str(LANE_DIR / "audit15_checker.py"),
             "--fixture", str(fx)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("LOG_ALEGADO_SEM_LOG", r.stdout)


if __name__ == "__main__":
    unittest.main()
