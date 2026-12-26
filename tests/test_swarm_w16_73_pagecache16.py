"""Testes w16-73-pagecache16: page cache, presenca null, sem hit/writeback.

Offline, stdlib. NAO-FLASHABLE/NO_GO_PAGECACHE16, prova_hw=0,
authorizes=false; presenca null honesto (nem true nem false) e
nenhuma metrica de hit/writeback alegada. Fail-closed: vazio/
"false"/bool-como-int/negativo/metrica numerica/contrabando
reprovam.
"""
import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE_DIR = ROOT / "lab" / "swarm" / "w16-73-pagecache16"
sys.path.insert(0, str(LANE_DIR))


def _load(name):
    spec = importlib.util.spec_from_file_location(
        name, LANE_DIR / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


modelo = _load("pagecache16_modelo")
gen = _load("pagecache16_gen")
checker = _load("pagecache16_checker")


def mut(bundle, caminho, valor):
    return checker.apply_mutation(
        bundle, {"op": "set", "caminho": caminho, "valor": valor})


class TestPagecache16(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = checker.load_bundle()

    def test_bundle_em_disco_passa_no_go(self):
        self.assertEqual(checker.check(self.bundle), [])
        for doc in self.bundle.values():
            self.assertEqual(doc["rotulo"], "NAO-FLASHABLE")
            self.assertEqual(doc["veredito"], "NO_GO_PAGECACHE16")
            self.assertIs(doc["authorizes"], False)
            self.assertIs(doc["flashable"], False)
            self.assertEqual(doc["prova_hw"], 0)
            self.assertIs(type(doc["prova_hw"]), int)

    def test_gen_igual_aos_arquivos(self):
        self.assertEqual(gen.build_bundle(), self.bundle)

    def test_presenca_null_em_todo_lugar(self):
        self.assertIsNone(self.bundle["desenho"]["presente_rodin"])
        for linha in self.bundle["matriz"]["matriz"]:
            self.assertIsNone(linha["presente_rodin"])
            self.assertIsNone(linha["metrica"])
            self.assertIsNone(linha["resultado_hw"])
            self.assertIs(linha["provado_rodin"], False)

    def test_metricas_e_sysctl_null(self):
        for campo in modelo.CAMPOS_NULL:
            self.assertIsNone(self.bundle["desenho"][campo], campo)
        self.assertIs(self.bundle["desenho"]["hit_executado_hw"],
                      False)
        self.assertIs(
            self.bundle["desenho"]["writeback_executado_hw"], False)

    def test_presenca_true_e_false_reprovam_igual(self):
        for valor in (True, False, "y", 1, 0):
            erros = checker.check(mut(self.bundle,
                                      "desenho.presente_rodin", valor))
            self.assertTrue(any(e.startswith("PRESENCA_AFIRMADA")
                                for e in erros), (valor, erros))

    def test_hit_numerico_reprova_mesmo_zero(self):
        for campo, valor in (("taxa_hit_cache", 0.0),
                             ("hits_cache", 0),
                             ("misses_cache", 42),
                             ("paginas_cache", 1024)):
            erros = checker.check(mut(self.bundle, f"desenho.{campo}",
                                      valor))
            self.assertTrue(any(e.startswith("METRICA_OU_SYSCTL")
                                for e in erros), (campo, erros))

    def test_writeback_numerico_reprova_mesmo_zero(self):
        for campo, valor in (("paginas_sujas", 0),
                             ("paginas_writeback", 7),
                             ("bytes_writeback", 4096),
                             ("sysctl_vm_dirty_ratio", 20),
                             ("proc_vmstat", "lido")):
            erros = checker.check(mut(self.bundle, f"desenho.{campo}",
                                      valor))
            self.assertTrue(any(e.startswith("METRICA_OU_SYSCTL")
                                for e in erros), (campo, erros))

    def test_flags_de_alegacao_so_false_exato(self):
        for campo in ("presenca_alegada", "hit_alegado",
                      "writeback_alegado"):
            for valor in (True, 0, "false", None):
                erros = checker.check(mut(self.bundle,
                                          f"desenho.{campo}", valor))
                self.assertTrue(erros, (campo, valor))

    def test_authorizes_todos_false_exato(self):
        for campo in ("authorizes", "authorizes_flash",
                      "authorizes_probe", "authorizes_write",
                      "flashable"):
            for valor in (True, 0, "false"):
                erros = checker.check(mut(self.bundle,
                                          f"matriz.{campo}", valor))
                self.assertTrue(any(e.startswith("AUTORIZACAO")
                                    for e in erros), (campo, valor))

    def test_prova_hw_tipo_estrito(self):
        for valor, cod in ((1, "PROVA_HW_NAO_ZERO"),
                           (-1, "PROVA_HW_NAO_ZERO"),
                           (True, "PROVA_HW_TIPO"),
                           ("0", "PROVA_HW_TIPO")):
            erros = checker.check(mut(self.bundle, "desenho.prova_hw",
                                      valor))
            self.assertTrue(any(e.startswith(cod) for e in erros),
                            (valor, erros))

    def test_contrabando_em_notas_reprova(self):
        for nota in ("hit rate de 90%", "cache hit no rodin",
                     "writeback medido no aparelho",
                     "nr_dirty alto", "pgpgout subindo",
                     "vm.dirty_ratio lido", "Cached: 1024",
                     "512 paginas sujas", "/proc/vmstat lido"):
            erros = checker.check(mut(self.bundle, "desenho.notas",
                                      nota))
            self.assertTrue(any(e.startswith("CONTRABANDO")
                                for e in erros), (nota, erros))

    def test_notas_vazias_e_bundle_vazio_reprovam(self):
        self.assertTrue(checker.check(mut(self.bundle, "desenho.notas",
                                          "")))
        self.assertEqual(checker.check({}), ["BUNDLE_VAZIO"])
        self.assertTrue(checker.check({"desenho": {}}))

    def test_campo_extra_e_ausente_reprovam(self):
        b = copy.deepcopy(self.bundle)
        b["desenho"]["extra"] = 1
        self.assertTrue(checker.check(b))
        b = copy.deepcopy(self.bundle)
        del b["desenho"]["presente_rodin"]
        self.assertTrue(checker.check(b))

    def test_regra_e_proibicao_removidas_reprovam(self):
        b = checker.apply_mutation(self.bundle, {
            "op": "remove_valor", "caminho": "desenho.regras",
            "valor": modelo.REGRAS[3]})
        self.assertIn("REGRAS_DIVERGEM", checker.check(b))
        b = checker.apply_mutation(self.bundle, {
            "op": "remove_valor", "caminho": "proibicoes.proibidas",
            "valor": modelo.PROIBIDAS[3]})
        self.assertIn("PROIBIDAS_DIVERGEM", checker.check(b))

    def test_matriz_eixo_alvo_desenho(self):
        linhas = self.bundle["matriz"]["matriz"]
        self.assertGreaterEqual(len(linhas), 12)
        self.assertEqual(self.bundle["matriz"]["eixos"], modelo.EIXOS)
        for linha in linhas:
            self.assertIn(linha["eixo"], modelo.EIXOS)
            self.assertIn(linha["alvo"], modelo.ALVOS)

    def test_helpers_do_modelo(self):
        self.assertTrue(modelo.presenca_valida(None))
        self.assertFalse(modelo.presenca_valida(True))
        self.assertFalse(modelo.presenca_valida(False))
        self.assertTrue(modelo.metrica_valida(None))
        self.assertFalse(modelo.metrica_valida(0))
        self.assertTrue(modelo.alegacao_permitida(False))
        self.assertFalse(modelo.alegacao_permitida(0))

    def test_fixtures_todas_falham_com_codigo(self):
        fixtures = sorted((LANE_DIR / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for fx_path in fixtures:
            fx = json.loads(fx_path.read_text())
            self.assertEqual(fx["lane"], "w16-73-pagecache16")
            self.assertIs(fx["authorizes"], False)
            bundle = checker.apply_mutation(self.bundle, fx["mutacao"])
            erros = checker.check(bundle)
            self.assertTrue(any(e.startswith(fx["codigo_esperado"])
                                for e in erros), (fx_path.name, erros))

    def test_cli_checker_e_gen_check(self):
        for cmd in ([sys.executable, "-B",
                     str(LANE_DIR / "pagecache16_checker.py")],
                    [sys.executable, "-B",
                     str(LANE_DIR / "pagecache16_gen.py"), "--check"]):
            r = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("PASS", r.stdout)


if __name__ == "__main__":
    unittest.main()
