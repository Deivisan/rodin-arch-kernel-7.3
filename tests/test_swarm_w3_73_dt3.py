"""w3-73-dt3: sensibilidade/estrutura do bloqueio DT mt6899. NAO-FLASHABLE."""
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w3-73-dt3"
spec = importlib.util.spec_from_file_location("checker", LANE / "checker.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
DESIGN = json.loads((LANE / "design.json").read_text())
FIXTURES = json.loads((LANE / "fixtures.json").read_text())


class TestW373Dt3(unittest.TestCase):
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

    def test_bloqueados_13(self):
        self.assertEqual(len(DESIGN["bloqueados"]), 13)
        self.assertEqual(len(DESIGN["nodes"]), 22)
        self.assertIn("dsi_drm", DESIGN["bloqueados"])
        self.assertNotIn("watchdog", DESIGN["bloqueados"])

    def test_mutacao_unica(self):
        mu = DESIGN["mutacao_unica"]
        self.assertEqual(mu["total_flips"], 65)
        self.assertEqual(mu["min_residual_global"], 2)
        self.assertEqual(mu["ganho_max_global"], 1)
        self.assertIs(mu["algum_desbloqueia"], False)
        for n, v in mu["por_no"].items():
            self.assertEqual(v["ganho_flip_status"], 0, n)
            self.assertGreaterEqual(v["min_residual"], 2, n)
            self.assertTrue(all(f["residual"] > 0 for f in v["flips"]), n)

    def test_distancia(self):
        d = DESIGN["distancia_minima"]
        self.assertEqual(sum(v["distancia"] for v in d.values()), 52)
        self.assertEqual(d["ufshci"]["distancia"], 14)
        self.assertEqual(d["pio"]["distancia"], 4)
        self.assertEqual(d["dsi_drm"]["distancia"], 4)
        self.assertEqual(min(v["distancia"] for v in d.values()), 3)
        for v in d.values():
            self.assertEqual(v["distancia"], len(v["fixes"]))
            self.assertEqual(v["veredito"], "bloqueado")
            self.assertGreaterEqual(len(v["categorias"]), 3)

    def test_k_flips(self):
        self.assertEqual(DESIGN["k_flips"]["k1"]["alcanca_no_modelo"], [])
        self.assertEqual(DESIGN["k_flips"]["k2"]["alcanca_no_modelo"], [])
        self.assertEqual(len(DESIGN["k_flips"]["k3"]["alcanca_no_modelo"]), 10)
        for v in DESIGN["k_flips"].values():
            self.assertIs(v["autoriza"], False)

    def test_redundancia(self):
        r = DESIGN["redundancia_categorias"]
        self.assertEqual({k: v["residual_total"] for k, v in r.items()},
                         {"driver": 39, "binding": 39, "clocks": 41,
                          "provider": 40, "reg": 50, "no": 51})
        for v in r.values():
            self.assertEqual(v["desbloqueados"], [])
            self.assertGreaterEqual(v["min_residual"], 2)

    def test_gargalos_alavancagem(self):
        g = DESIGN["gargalos"]
        self.assertEqual(g["bloqueios_total"], 52)
        self.assertEqual(g["fixes_distintos_total"], 44)
        self.assertEqual(g["alavancagem_max"], 2)
        self.assertEqual(g["distribuicao_alavancagem"], {"1": 36, "2": 8})
        self.assertEqual(len(g["fixes_alavancagem_max"]), 8)
        self.assertEqual(g["por_tipo"]["binding_missing"], 11)
        self.assertEqual(g["por_tipo"]["clocks_desconhecidos"], 11)
        self.assertEqual(g["provider_bloqueia"],
                         {p: ["ufshci"] for p in
                          ("topckgen", "ufscfg_ao", "ufscfg_pdn", "ufsphy")})

    def test_classes(self):
        c = DESIGN["classes_equivalencia"]
        self.assertEqual((c["total"], c["maior"], c["singletons"]), (11, 8, 8))
        self.assertEqual(c["lista"][0]["nos"],
                         ["hw_ccf", "topckgen", "apmixedsys", "pericfg_ao",
                          "ufscfg_ao", "ufscfg_pdn", "vlp_cksys", "scpsys"])
        todos = [n for cl in c["lista"] for n in cl["nos"]]
        self.assertEqual(sorted(todos), sorted(DESIGN["nodes"]))

    def test_janelas(self):
        j = DESIGN["janelas_endereco"]
        self.assertEqual(j["sem_memory"], 14)
        self.assertEqual(j["janela_16mib_total"], 5)
        self.assertEqual(j["janela_1mib_total"], 7)
        self.assertEqual(j["janela_1mib_multiplas"]["0x11200000"],
                         ["ufscfg_ao", "ufscfg_pdn", "ufsphy", "ufshci"])
        self.assertNotIn("memory",
                         [n for v in j["janela_16mib"].values() for n in v])

    def test_inferencias_proibidas(self):
        inf = DESIGN["inferencias_proibidas"]
        self.assertEqual(len(inf), 12)
        for i in inf:
            self.assertIs(i["fechada"], True)
            self.assertTrue(i["testemunhas"])
        ids = [i["id"] for i in inf]
        self.assertIn("distancia-3-implica-quase-pronto", ids)
        self.assertIn("zerar-bloqueios-implica-autoriza", ids)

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
            [sys.executable, str(LANE / "checker.py"),
             str(LANE / "design.json"), "--fixtures",
             str(LANE / "fixtures.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        bad = subprocess.run([sys.executable, str(LANE / "checker.py")],
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)

    def test_doc_e_readme(self):
        doc = (ROOT / "docs/swarm/w3-73-dt3.md").read_text()
        for needle in ("NAO-FLASHABLE", "enableable=false", "65 flips",
                       "44 fixes", "alavancagem"):
            self.assertIn(needle, doc)
        self.assertIn("NAO-FLASHABLE", (LANE / "README.md").read_text())


if __name__ == "__main__":
    unittest.main()
