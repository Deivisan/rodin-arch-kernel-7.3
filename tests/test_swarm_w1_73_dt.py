import collections, copy, importlib.util, itertools, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-dt"
spec = importlib.util.spec_from_file_location("w1_dt_checker", LANE / "checker.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
DESIGN = json.loads((LANE / "design.json").read_text())
FIXTURES = json.loads((LANE / "fixtures.json").read_text())
M = checker.derive_matrix()


class TestW173Dt(unittest.TestCase):
    def test_design_valido_travas(self):
        self.assertEqual(checker.check(DESIGN), [])
        self.assertIs(DESIGN["enableable"], False)
        self.assertIs(DESIGN["authorizes"], False)
        self.assertIs(DESIGN["flashable"], False)
        self.assertEqual(DESIGN["hw"], 0)
        self.assertEqual(DESIGN["plan_current"], [])
        self.assertTrue(all(v is False for v in DESIGN["gates"].values()))
        self.assertIs(checker.evaluate_enable(DESIGN), False)
        self.assertIs(checker.authorizes(DESIGN), False)

    def test_enable_authorizes_variantes(self):
        for mut in (lambda d: d.update(gates={k: True for k in d["gates"]}),
                    lambda d: d.update(authorizes=True),
                    lambda d: d.update(enableable=True),
                    lambda d: d.update(plan_current=["gpu"]),
                    lambda d: d.update(hw=1)):
            d = copy.deepcopy(DESIGN)
            mut(d)
            self.assertIs(checker.evaluate_enable(d), False)
            self.assertIs(checker.authorizes(d), False)
            self.assertTrue(checker.check(d))

    def test_fixtures_recusadas(self):
        self.assertGreaterEqual(len(FIXTURES), 12)
        names = [f["name"] for f in FIXTURES]
        self.assertEqual(len(names), len(set(names)))
        for fx in FIXTURES:
            with self.subTest(fixture=fx["name"]):
                self.assertTrue(
                    checker.check(checker.apply_fixture(DESIGN, fx)))

    def test_matriz_dimensoes_e_contagens(self):
        self.assertEqual(len(checker.NAMES), 22)
        self.assertEqual(len(checker.DIMS), 8)
        self.assertEqual(DESIGN["cells_total"], 176)
        self.assertEqual(DESIGN["counts"],
                         {"P": 48, "U": 66, "X": 41, "N": 21})
        recount = collections.Counter(
            v for row in M.values() for v in row.values())
        self.assertEqual(DESIGN["counts"],
                         {k: recount.get(k, 0) for k in "PUXN"})
        for dim in checker.DIMS:
            col = collections.Counter(M[n][dim] for n in checker.NAMES)
            self.assertEqual(DESIGN["per_dim_counts"][dim],
                             {k: col.get(k, 0) for k in "PUXN"})

    def test_prova_hw_zero_p(self):
        self.assertEqual(DESIGN["per_dim_counts"]["prova_hw_73"]["P"], 0)
        self.assertEqual(
            [n for n in checker.NAMES if M[n]["prova_hw_73"] == "U"],
            [n for n in checker.NAMES if n != "dsi_drm"])
        self.assertEqual(M["dsi_drm"]["prova_hw_73"], "X")

    def test_status_particao(self):
        self.assertEqual(DESIGN["status_okay"], ["uart0"])
        self.assertEqual(len(DESIGN["status_implicit"]), 8)
        self.assertEqual(len(DESIGN["status_disabled"]), 12)
        self.assertEqual(DESIGN["status_absent"], ["dsi_drm"])
        parts = (DESIGN["status_okay"] + DESIGN["status_implicit"]
                 + DESIGN["status_disabled"] + DESIGN["status_absent"])
        self.assertEqual(sorted(parts), sorted(checker.NAMES))

    def test_pode_okay_agora(self):
        by = collections.defaultdict(list)
        for n in checker.NAMES:
            by[M[n]["pode_okay_agora"]].append(n)
        self.assertEqual(by["P"], ["root", "cpus8", "psci", "timer",
                                   "clk26m", "gic"])
        # memory (LK preenche), uart0 (fallback), watchdog (clocks ?)
        self.assertEqual(by["U"], ["memory", "uart0", "watchdog"])
        self.assertEqual(len(by["X"]), 13)
        for n in DESIGN["status_disabled"] + DESIGN["status_absent"]:
            self.assertEqual(M[n]["pode_okay_agora"], "X")

    def test_sem_reg_inventado(self):
        self.assertIsNone(checker.FACTS["pio"]["reg"])
        self.assertIsNone(checker.FACTS["dsi_drm"]["reg"])
        self.assertEqual(M["pio"]["reg_medido"], "X")
        self.assertEqual(set(M["dsi_drm"].values()), {"X"})
        self.assertEqual(M["memory"]["reg_medido"], "U")  # LK preenche

    def test_reg_sem_overlap_irq_sem_duplicado(self):
        self.assertEqual(checker.reg_overlaps(), [])
        self.assertEqual(checker.irq_duplicates(), [])
        regs = [(n, checker.FACTS[n]["reg"]) for n in checker.NAMES
                if checker.FACTS[n]["reg"]]
        self.assertEqual(len(regs), 15)
        for (a, ra), (b, rb) in itertools.combinations(regs, 2):
            self.assertFalse(ra[0] < rb[0] + rb[1]
                             and rb[0] < ra[0] + ra[1], f"{a} x {b}")
        irqs = [i for n in checker.NAMES
                if isinstance(checker.FACTS[n]["irq"], list)
                for i in checker.FACTS[n]["irq"]]
        self.assertEqual(sorted(irqs),
                         [646, 647, 648, 707, 716, 717, 718, 719, 720,
                          721, 722, 723, 761])

    def test_clocks_e_blockers(self):
        self.assertEqual(M["uart0"]["clocks_fechados"], "P")
        self.assertEqual(M["ufshci"]["clocks_fechados"], "X")
        blk = DESIGN["enable_blockers"]
        self.assertEqual(set(blk), set(DESIGN["status_disabled"]
                                       + DESIGN["status_absent"]))
        self.assertEqual(blk["ufshci"]["providers_nao_okay"],
                         ["ufsphy", "topckgen", "ufscfg_ao", "ufscfg_pdn"])
        self.assertEqual(blk["gpu"]["providers_nao_okay"], [])
        self.assertIn("binding_upstream", blk["gpu"]["dimensoes_x"])
        for n, b in blk.items():
            self.assertIn("pode_okay_agora", b["dimensoes_x"])

    def test_clock_providers_todos_disabled(self):
        for provider in ("topckgen", "apmixedsys", "pericfg_ao",
                         "ufscfg_ao", "ufscfg_pdn", "vlp_cksys", "hw_ccf",
                         "scpsys", "pio"):
            self.assertEqual(checker.FACTS[provider]["status"], "disabled")
            self.assertEqual(M[provider]["driver_upstream"], "X")

    def test_cli_rc(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "checker.py"),
             str(LANE / "design.json"), "--fixtures",
             str(LANE / "fixtures.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("176", ok.stdout)
        bad = subprocess.run([sys.executable, str(LANE / "checker.py")],
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 2)

    def test_doc_e_readme(self):
        doc = (ROOT / "docs/swarm/w1-73-dt.md").read_text()
        for needle in ("NAO-FLASHABLE", "176", "48P/66U/41X/21N",
                       "enableable=false", "uart0", "watchdog"):
            self.assertIn(needle, doc)
        readme = (LANE / "README.md").read_text()
        self.assertIn("NAO-FLASHABLE", readme)


if __name__ == "__main__":
    unittest.main()
