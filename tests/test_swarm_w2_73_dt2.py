import copy, importlib.util, json, subprocess, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w2-73-dt2"
spec = importlib.util.spec_from_file_location("w2_dt2_checker",
                                              LANE / "checker.py")
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)
DESIGN = json.loads((LANE / "design.json").read_text())
FIXTURES = json.loads((LANE / "fixtures.json").read_text())


class TestW273Dt2(unittest.TestCase):
    def test_design_valido_travas(self):
        self.assertEqual(checker.check(DESIGN), [])
        for k in ("enableable", "authorizes", "flashable"):
            self.assertIs(DESIGN[k], False)
        self.assertEqual(DESIGN["hw"], 0)
        self.assertEqual(DESIGN["plan_current"], [])
        self.assertTrue(all(v is False for v in DESIGN["gates"].values()))
        self.assertIs(checker.evaluate_enable(DESIGN), False)
        self.assertIs(checker.authorizes(DESIGN), False)

    def test_enable_authorizes_variantes(self):
        for mut in (lambda d: d.update(gates={k: True for k in d["gates"]}),
                    lambda d: d.update(authorizes=True),
                    lambda d: d.update(plan_current=["ufshci"]),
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

    def test_fecho_conhecido(self):
        fecho = DESIGN["closure_conhecido"]
        self.assertEqual(fecho["ufshci"],
                         ["topckgen", "ufscfg_ao", "ufscfg_pdn", "ufsphy"])
        self.assertEqual(fecho["uart0"], ["clk26m"])
        self.assertEqual(sum(len(v) for v in fecho.values()), 5)
        for n in checker.NAMES:
            if n not in ("uart0", "ufshci"):
                self.assertEqual(fecho[n], [], n)

    def test_consumidores_reversos(self):
        cons = DESIGN["consumidores"]
        self.assertEqual(cons["clk26m"], ["uart0"])
        for p in ("ufsphy", "topckgen", "ufscfg_ao", "ufscfg_pdn"):
            self.assertEqual(cons[p], ["ufshci"])
        self.assertEqual(sum(len(v) for v in cons.values()), 5)

    def test_sem_ciclo_topo_provider_antes(self):
        self.assertEqual(DESIGN["ciclos"], [])
        ordem = DESIGN["ordem_topologica_conhecida"]
        self.assertEqual(sorted(ordem), sorted(checker.NAMES))
        pos = {n: i for i, n in enumerate(ordem)}
        for consumer, providers in checker.EDGES.items():
            for p in providers:
                self.assertLess(pos[p], pos[consumer])
        # A ordem de NAMES ja e topologica p/ o grafo conhecido; isso
        # NAO e ordem de enable (12 deps desconhecidas, ver abaixo).
        self.assertEqual(ordem, checker.NAMES)

    def test_deps_desconhecidas_nao_sao_independencia(self):
        deps = DESIGN["deps_desconhecidas"]
        self.assertEqual(len(deps), 12)
        self.assertIn("watchdog", deps)  # implicit com clocks ?
        self.assertIn("gpu", deps)
        self.assertNotIn("ufshci", deps)  # clocks via arestas, mas
        # providers bloqueados: ver test_enable_impossivel.
        disabled = [n for n in deps
                    if checker.FACTS[n]["status"] == "disabled"]
        self.assertEqual(len(disabled), 11)

    def test_enable_impossivel_13_bloqueados(self):
        imp = DESIGN["enable_impossivel"]
        self.assertEqual(len(imp), 13)  # 12 disabled + dsi_drm absent
        self.assertTrue(all(e["veredito"] == "bloqueado"
                            and e["bloqueios"] for e in imp.values()))
        self.assertEqual(sum(len(e["bloqueios"]) for e in imp.values()), 52)
        self.assertEqual(len(imp["ufshci"]["bloqueios"]), 14)
        self.assertEqual(len(imp["pio"]["bloqueios"]), 4)
        self.assertIn("reg_missing", imp["pio"]["bloqueios"])
        self.assertIn("no_ausente", imp["dsi_drm"]["bloqueios"])
        for n in ("hw_ccf", "topckgen", "scpsys", "gpu", "ufsphy"):
            self.assertEqual(len(imp[n]["bloqueios"]), 3, n)

    def test_cenarios_nao_autorizam_nem_desbloqueiam(self):
        cen = DESIGN["cenarios_hipoteticos"]
        self.assertEqual(len(cen), 5)
        for nome, c in cen.items():
            self.assertIs(c["autoriza"], False, nome)
            self.assertTrue(all(v for v in
                                c["bloqueios_restantes"].values()), nome)
        # Fingir a cadeia UFS inteira okay: ufshci ainda tem 10
        # bloqueios (fallback proprio + clocks/driver dos 4 providers).
        cadeia = cen["cadeia_ufs_inteira"]["bloqueios_restantes"]
        self.assertEqual(len(cadeia["ufshci"]), 10)
        self.assertFalse(any(b.startswith("provider_nao_okay")
                             for b in cadeia["ufshci"]))
        self.assertEqual(
            checker.scenario_blockers(["gpu"])["gpu"],
            DESIGN["enable_impossivel"]["gpu"]["bloqueios"])

    def test_reg_geometria(self):
        g = DESIGN["reg_geometria"]
        self.assertEqual(len(g["ordenados"]), 15)
        self.assertEqual(g["ordenados"][0], "gic")
        self.assertEqual(g["ordenados"][-1], "memory")
        self.assertEqual(g["footprint_mmio"], 5098240)  # 14 regs, sem memory
        self.assertEqual(g["footprint_com_memory"], 1078840064)
        self.assertEqual(g["span"], 0x73C00000)
        self.assertEqual(g["overlaps"], [])
        self.assertEqual(len(g["gaps"]), 14)
        self.assertEqual(g["adjacentes"], [["ufsphy", "ufshci"]])
        self.assertEqual(min(x["gap"] for x in g["gaps"] if x["gap"]), 0x2000)

    def test_reg_alinhamento(self):
        a = DESIGN["reg_geometria"]["alinhamento"]
        self.assertTrue(all(v["addr_mod_0x1000"] == 0 for v in a.values()))
        nao_pow2 = sorted(n for n, v in a.items() if not v["size_pow2"])
        self.assertEqual(nao_pow2, ["gpu", "ufshci"])  # 0x480000, 0x2a00

    def test_irq_geometria(self):
        q = DESIGN["irq_geometria"]
        self.assertEqual(q["total"], 13)
        self.assertEqual(q["runs"], [[646, 648], [707, 707],
                                     [716, 723], [761, 761]])
        self.assertEqual(q["gaps_entre_runs"], [58, 8, 37])
        self.assertEqual(q["duplicados"], [])
        self.assertEqual(sorted(q["por_no"]), ["gpu", "uart0", "ufshci"])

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
        doc = (ROOT / "docs/swarm/w2-73-dt2.md").read_text()
        for needle in ("NAO-FLASHABLE", "enableable=false", "ufshci",
                       "5098240", "bloqueado"):
            self.assertIn(needle, doc)
        self.assertIn("NAO-FLASHABLE", (LANE / "README.md").read_text())


if __name__ == "__main__":
    unittest.main()
