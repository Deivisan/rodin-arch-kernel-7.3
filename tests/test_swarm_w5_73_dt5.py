"""Testes w5-73-dt5 (stdlib unittest). NAO-FLASHABLE HW=0."""
import copy
import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w5-73-dt5"
sys.path.insert(0, str(LANE))

from dt5_facts import BLOCKED, CANDIDATES, UNKNOWN  # noqa: E402
from dt5_model import (base_blockers, blockers_in, build, dag_count,  # noqa: E402
                       potential_edges)
from dt5_validate import authorizes, evaluate_enable, validate  # noqa: E402

DESIGN = json.loads((LANE / "design.json").read_text(encoding="utf-8"))
FIXTURES = json.loads((LANE / "fixtures.json").read_text(encoding="utf-8"))


class TestDt5(unittest.TestCase):
    def test_design_valido_e_igual_modelo(self):
        self.assertEqual(validate(DESIGN), [])
        self.assertEqual(DESIGN, build())

    def test_travas(self):
        self.assertIs(DESIGN["authorizes"], False)
        self.assertIs(DESIGN["flashable"], False)
        self.assertIs(DESIGN["enableable"], False)
        self.assertEqual(DESIGN["hw"], 0)
        self.assertEqual(DESIGN["plan_current"], [])
        self.assertFalse(authorizes(DESIGN))
        self.assertFalse(evaluate_enable(DESIGN))

    def test_100_bits_2_100_completamentos(self):
        c = DESIGN["completions"]
        self.assertEqual(len(UNKNOWN), 12)
        self.assertEqual(c["uncertainty_bits"], 100)
        self.assertEqual(c["total"], 2 ** 100)
        self.assertEqual(sum(c["per_node_bits"].values()), 100)

    def test_per_node_bits(self):
        pb = DESIGN["completions"]["per_node_bits"]
        for n in CANDIDATES[1:]:
            self.assertEqual(pb[n], 8, n)
        for n in ("pio", "watchdog", "ufsphy", "gpu"):
            self.assertEqual(pb[n], 9, n)

    def test_vazio_reproduz_w2_52(self):
        self.assertEqual(sum(len(base_blockers(n)) for n in BLOCKED), 52)
        self.assertEqual(len(base_blockers("ufshci")), 14)

    def test_cheio_292_e_ranges(self):
        inv = DESIGN["invariants"]
        self.assertEqual(inv["max_total_blockers"], 292)
        self.assertEqual(inv["per_node_blocker_range"]["gpu"], [3, 27])
        self.assertEqual(inv["per_node_blocker_range"]["pio"], [4, 28])
        self.assertEqual(inv["per_node_blocker_range"]["hw_ccf"], [3, 24])
        self.assertEqual(inv["per_node_blocker_range"]["ufshci"], [14, 14])
        self.assertEqual(inv["per_node_blocker_range"]["dsi_drm"], [4, 4])

    def test_monotonicidade_amostrada(self):
        # Toda aresta extra so adiciona bloqueios (amostra exaustiva
        # nos subconjuntos de gpu: 2^9 completamentos).
        base = len(blockers_in("gpu", []))
        for r in range(10):
            for sub in itertools.combinations(potential_edges("gpu"), r):
                self.assertGreaterEqual(len(blockers_in("gpu", sub)), base)
                self.assertGreater(len(blockers_in("gpu", sub)), 0)

    def test_nenhum_completamento_desbloqueia_amostra(self):
        for n in BLOCKED:
            self.assertGreater(len(blockers_in(n, [])), 0, n)
            self.assertGreater(
                len(blockers_in(n, potential_edges(n))), 0, n)

    def test_aciclicos(self):
        c = DESIGN["completions"]
        self.assertEqual(dag_count(8), 783702329343)
        self.assertEqual(c["acyclic"] + c["cyclic"], c["total"])
        self.assertGreater(c["acyclic"], 0)
        self.assertGreater(c["cyclic"], 0)
        num, den = c["acyclic_fraction"]
        self.assertEqual(num * c["total"], den * c["acyclic"])

    def test_dag_pequenos_conhecidos(self):
        self.assertEqual([dag_count(n) for n in range(6)],
                         [1, 1, 3, 25, 543, 29281])

    def test_contingente(self):
        ct = DESIGN["contingent"]
        self.assertIs(ct["topological_order_guaranteed"], False)
        self.assertIs(ct["cycle_possible"], True)
        self.assertEqual(ct["watchdog_blockers_range"], [3, 27])
        self.assertEqual(ct["provider_consumer_range"]["clk26m"], [1, 13])
        self.assertEqual(ct["provider_consumer_range"]["topckgen"], [1, 12])

    def test_evidencia_necessaria(self):
        ev = DESIGN["evidence_needed"]
        self.assertEqual(ev["binary_observations_min"], 100)
        self.assertEqual(ev["clock_properties_to_read"], 12)
        self.assertEqual(ev["expanded_candidate_bits"], 252)

    def test_fixtures_todas_recusadas(self):
        self.assertGreaterEqual(len(FIXTURES), 12)
        for fx in FIXTURES:
            self.assertTrue(validate(fx["mutacao"]), fx["id"])

    def test_tipos_estritos(self):
        for bad in ("false", 0, None):
            m = copy.deepcopy(DESIGN)
            m["authorizes"] = bad
            self.assertTrue(validate(m), repr(bad))
        m = copy.deepcopy(DESIGN)
        m["hw"] = False  # bool nao e int 0
        self.assertTrue(validate(m))

    def test_gates_e_inferencias_fechados(self):
        self.assertTrue(all(v is False for v in DESIGN["gates"].values()))
        self.assertEqual(len(DESIGN["forbidden_inferences"]), 12)
        self.assertTrue(all(f["open"] is False
                            for f in DESIGN["forbidden_inferences"]))

    def test_cli_rc(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "dt5_checker.py"),
             str(LANE / "design.json"), "--fixtures",
             str(LANE / "fixtures.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        uso = subprocess.run([sys.executable, str(LANE / "dt5_checker.py")],
                             capture_output=True, text=True)
        self.assertEqual(uso.returncode, 2)
        io = subprocess.run(
            [sys.executable, str(LANE / "dt5_checker.py"), "nao-existe.json"],
            capture_output=True, text=True)
        self.assertEqual(io.returncode, 2)


if __name__ == "__main__":
    unittest.main()
