import copy
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = os.path.join(ROOT, "lab", "swarm", "w11-73-devlink11")
sys.path.insert(0, LANE)

from devlink11_checker import apply_patch  # noqa: E402
from devlink11_model import build  # noqa: E402
from devlink11_validate import validate  # noqa: E402


def load(name):
    with open(os.path.join(LANE, name), encoding="utf-8") as fh:
        return json.load(fh)


class Devlink11Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.design = load("design.json")
        cls.fixtures = load("fixtures.json")

    def test_design_valido_e_recomputa(self):
        self.assertEqual(validate(self.design), [])
        self.assertEqual(self.design, build())

    def test_travas(self):
        self.assertIs(self.design["flashable"], False)
        self.assertIs(self.design["authorizes"], False)
        self.assertIs(self.design["enableable"], False)
        self.assertEqual(self.design["hw"], 0)
        self.assertEqual(self.design["plan_current"], [])
        self.assertTrue(all(v is False for v in self.design["gates"].values()))

    def test_um_realizavel_quatro_envenenados(self):
        self.assertEqual(self.design["links_realizable_managed_now"], 1)
        self.assertEqual(self.design["links_poisoned_managed_now"], 4)
        self.assertEqual(self.design["poisoned_consumers"], ["ufshci"])
        uart = self.design["links"][0]
        self.assertEqual((uart["consumer"], uart["supplier"],
                          uart["managed_now"]),
                         ("uart0", "clk26m", "realizavel"))

    def test_supplier_disabled_sempre_envenenado(self):
        for link in self.design["links"]:
            if link["supplier_status"] == "disabled":
                self.assertEqual(link["managed_now"], "envenenado")
                self.assertIs(link["supplier_bindable"], False)
                self.assertIs(link["pm_runtime_allowed"], False)

    def test_stateless_e_sem_link_nao_sao_gate(self):
        self.assertEqual(self.design["stateless_safe_as_probe_gate"], 0)
        self.assertEqual(self.design["no_link_safe_as_probe_gate"], 0)
        self.assertEqual(self.design["pm_runtime_links_allowed_now"], 0)

    def test_extensoes_lineares(self):
        import math
        self.assertEqual(self.design["linear_extensions_known_poset"],
                         math.factorial(22) // 10)

    def test_potenciais_desconhecidas(self):
        self.assertEqual(self.design["potential_unknown_edges"], 100)
        self.assertEqual(self.design["potential_edges_to_bindable_clk26m"], 12)
        self.assertEqual(
            self.design["potential_edges_to_disabled_supplier"], 88)

    def test_cascade_e_cadeia(self):
        self.assertEqual(self.design["max_unbind_cascade_nodes"], 2)
        self.assertEqual(self.design["longest_known_chain"], 2)
        self.assertTrue(all(len(v) == 1 for v in
                            self.design["supplier_fanout"].values()))

    def test_fixtures_negativas_todas_recusadas(self):
        self.assertGreaterEqual(len(self.fixtures), 12)
        for fx in self.fixtures:
            with self.subTest(fixture=fx["name"]):
                self.assertNotEqual(validate(apply_patch(self.design, fx)), [])

    def test_mutacoes_diretas_recusadas(self):
        muts = []
        for key, val in [("authorizes", True), ("hw", "0"), ("hw", False),
                         ("flashable", 0), ("plan_current", ["x"]),
                         ("links_poisoned_managed_now", 3)]:
            d = copy.deepcopy(self.design)
            d[key] = val
            muts.append(d)
        d = copy.deepcopy(self.design)
        d["links"][1]["safe_design"] = "managed_autoprobe"
        muts.append(d)
        d = copy.deepcopy(self.design)
        del d["gates"]
        muts.append(d)
        for d in muts:
            self.assertNotEqual(validate(d), [])

    def test_vazio_e_tipos_errados(self):
        for bad in ({}, [], None, "false", 0, {"lane": "w11-73-devlink11"}):
            self.assertNotEqual(validate(bad), [])

    def test_cli_rc(self):
        checker = os.path.join(LANE, "devlink11_checker.py")
        ok = subprocess.run(
            [sys.executable, checker, os.path.join(LANE, "design.json"),
             "--fixtures", os.path.join(LANE, "fixtures.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        uso = subprocess.run([sys.executable, checker],
                             capture_output=True, text=True)
        self.assertEqual(uso.returncode, 2)
        io = subprocess.run([sys.executable, checker, "/nonexistent.json"],
                            capture_output=True, text=True)
        self.assertEqual(io.returncode, 2)


if __name__ == "__main__":
    unittest.main()
