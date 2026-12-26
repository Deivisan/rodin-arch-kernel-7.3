"""w4-73-dt4: combinatoria de conjuntos de fixes DT mt6899. NAO-FLASHABLE."""
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w4-73-dt4"
spec = importlib.util.spec_from_file_location("dt4_checker", LANE / "dt4_checker.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
DESIGN = json.loads((LANE / "design.json").read_text())
FIXTURES = json.loads((LANE / "fixtures.json").read_text())


class TestW473Dt4(unittest.TestCase):
    def test_design_e_derivado(self):
        self.assertEqual(DESIGN, checker.expected_design())
        self.assertEqual(checker.check(DESIGN), [])

    def test_travas(self):
        self.assertIs(DESIGN["flashable"], False)
        self.assertIs(DESIGN["enableable"], False)
        self.assertIs(DESIGN["authorizes"], False)
        self.assertEqual(DESIGN["hw"], 0)
        self.assertEqual(DESIGN["plan_current"], [])
        self.assertTrue(all(v is False for v in DESIGN["gates"].values()))
        self.assertFalse(checker.evaluate_enable(DESIGN))
        self.assertFalse(checker.authorizes(DESIGN))

    def test_base(self):
        b = DESIGN["base"]
        self.assertEqual((b["bloqueios_total"], b["fixes_distintos_total"]),
                         (52, 44))
        self.assertEqual(b["distribuicao_alavancagem"], {"1": 36, "2": 8})
        self.assertEqual(len(b["fixes_alavancagem_2"]), 8)
        self.assertEqual(b["distancia_por_no"]["ufshci"], 14)
        self.assertEqual(len(DESIGN["bloqueados"]), 13)
        self.assertEqual(len(DESIGN["nodes"]), 22)

    def test_combinacoes_k(self):
        ck = DESIGN["combinacoes_k"]
        self.assertEqual(ck["k2"]["total"], 946)
        self.assertEqual(ck["k2"]["combos_desbloqueiam_algum_no_modelo"], 0)
        self.assertEqual(ck["k3"]["combos_desbloqueiam_algum_no_modelo"], 10)
        self.assertEqual(ck["k3"]["fracao_desbloqueia"], [5, 6622])
        self.assertEqual(ck["k4"]["combos_desbloqueiam_algum_no_modelo"], 412)
        self.assertEqual(ck["k6"]["combos_desbloqueiam_algum_no_modelo"],
                         108115)
        self.assertEqual(ck["k6"]["residual_min_total"], 40)
        for v in ck.values():
            self.assertIs(v["autoriza"], False)
            self.assertEqual(sum(v["distribuicao_ganho"].values()),
                             v["total"])

    def test_interacao_pares_aditiva(self):
        p = DESIGN["interacao_pares"]
        self.assertEqual(p["total"], 946)
        self.assertEqual(p["distribuicao_ganho"],
                         {"2": 630, "3": 288, "4": 28})
        self.assertEqual(p["mesmo_alvo"], 55)
        self.assertEqual(p["compartilham_no_bloqueado"], 129)
        self.assertEqual(p["sinergia_max"], 0)
        self.assertIs(p["aditivo"], True)
        self.assertEqual(p["pares_desbloqueiam"], 0)

    def test_categorias_pares_nunca_desbloqueiam(self):
        cp = DESIGN["categorias_pares"]
        self.assertEqual(cp["total"], 15)
        self.assertEqual(cp["conjuntos_que_desbloqueiam_no_modelo"], [])
        self.assertEqual(cp["residual_total_min"], 26)
        self.assertEqual(
            cp["lista"]["driver+binding"]["residual_total"], 26)
        for v in cp["lista"].values():
            self.assertEqual(v["desbloqueados_no_modelo"], [])
            self.assertGreaterEqual(v["min_residual"], 1)

    def test_categorias_trios(self):
        ct = DESIGN["categorias_trios"]
        self.assertEqual(ct["total"], 20)
        self.assertEqual(ct["conjuntos_que_desbloqueiam_no_modelo"],
                         ["driver+binding+clocks",
                          "driver+binding+provider"])
        self.assertEqual(len(ct["lista"]["driver+binding+clocks"]
                             ["desbloqueados_no_modelo"]), 10)
        self.assertEqual(ct["lista"]["driver+binding+provider"]
                         ["desbloqueados_no_modelo"], ["ufshci"])
        self.assertEqual(ct["residual_total_min"], 14)
        self.assertIs(ct["autoriza"], False)

    def test_cobertura(self):
        c = DESIGN["cobertura_bloqueios"]
        self.assertEqual(len(c["ganho_max_por_m_fixes"]), 44)
        self.assertEqual(c["ganho_max_por_m_fixes"][-1], 52)
        lim = c["limiares"]
        self.assertEqual([lim[p]["fixes_min"]
                          for p in ("25%", "50%", "75%", "90%", "100%")],
                         [7, 18, 31, 39, 44])

    def test_nos_desbloqueaveis(self):
        n = DESIGN["nos_desbloqueaveis"]["por_t"]
        self.assertEqual([n[f"t{t}"]["fixes_min"] for t in range(1, 14)],
                         [3, 6, 9, 12, 15, 18, 21, 24, 27, 30, 34, 38, 44])
        self.assertEqual(n["t10"]["conjuntos_argmin"], 1)
        self.assertEqual(n["t11"]["conjuntos_argmin"], 2)
        mx = DESIGN["nos_desbloqueaveis"]["max_nos_por_m_fixes"]
        self.assertEqual((mx[2], mx[3], mx[32], mx[43], mx[44]),
                         (0, 1, 10, 12, 13))

    def test_ordem_e_garantia(self):
        og = DESIGN["ordem_e_garantia"]
        p = og["primeiro_desbloqueio_no_modelo"]
        self.assertEqual((p["mais_cedo"], p["mais_tarde"]), (3, 33))
        self.assertEqual(p["max_aplicados_sem_desbloquear"], 32)
        self.assertEqual(p["min_retidos_atingindo_todos"], 12)
        self.assertEqual(p["conjuntos_retidos_minimos"], 933120)
        self.assertEqual(p["posicao_esperada_ordem_aleatoria"], 17.796228)
        g = og["garantia_nos_por_aplicados"]
        self.assertEqual((g["32"], g["33"], g["43"], g["44"]), (0, 1, 11, 13))
        self.assertNotIn(12, [g[str(m)] for m in range(32, 44)])
        e = og["esperado_desbloqueados_subconjunto_aleatorio"]
        self.assertEqual(e["k3"], 0.000755)
        self.assertEqual(e["k33"], 4.729593)

    def test_inferencias_proibidas(self):
        inf = DESIGN["inferencias_proibidas"]
        self.assertEqual(len(inf), 12)
        for i in inf:
            self.assertIs(i["fechada"], True)
            self.assertTrue(i["testemunhas"])
        ids = [i["id"] for i in inf]
        self.assertIn("par-implica-sinergia", ids)
        self.assertIn("garantia-no-33o-implica-plano", ids)

    def test_correcao_total_nao_autoriza(self):
        ct = DESIGN["correcao_total_hipotetica"]
        self.assertEqual(ct["fixes_distintos"], 44)
        self.assertIs(ct["autoriza"], False)
        self.assertIs(ct["enableable"], False)
        self.assertEqual(ct["plan_current"], [])

    def test_fixtures_negativas(self):
        self.assertGreaterEqual(len(FIXTURES), 12)
        for f in FIXTURES:
            self.assertTrue(
                checker.check(checker.apply_fixture(DESIGN, f)), f["name"])

    def test_cli_rc(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "dt4_checker.py"),
             str(LANE / "design.json"), "--fixtures",
             str(LANE / "fixtures.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        bad = subprocess.run([sys.executable, str(LANE / "dt4_checker.py")],
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)

    def test_doc_e_readme(self):
        doc = (ROOT / "docs/swarm/w4-73-dt4.md").read_text()
        for needle in ("NAO-FLASHABLE", "enableable=false", "0/946",
                       "933120", "sinergia"):
            self.assertIn(needle, doc)
        self.assertIn("NAO-FLASHABLE", (LANE / "README.md").read_text())


if __name__ == "__main__":
    unittest.main()
