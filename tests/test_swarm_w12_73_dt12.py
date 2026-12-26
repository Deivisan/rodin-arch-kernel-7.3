import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w12-73-dt12"
sys.path.insert(0, str(LANE))
from dt12_facts import BLOCKED, FIXES, GATES  # noqa: E402
from dt12_model import build_design, coverage, single_flips  # noqa: E402
from dt12_validate import Refused, validate  # noqa: E402

DESIGN = json.loads((LANE / "design.json").read_text())
FIXTURES = json.loads((LANE / "fixtures.json").read_text())


def mutated(path, value):
    d = copy.deepcopy(DESIGN)
    node = d
    for seg in path[:-1]:
        node = node[seg]
    node[path[-1]] = value
    return d


class TestDt12(unittest.TestCase):
    def test_design_valido_e_recomputa(self):
        self.assertTrue(validate(copy.deepcopy(DESIGN)))
        self.assertEqual(DESIGN, build_design())

    def test_nao_flashable_hw0(self):
        self.assertIs(DESIGN["flashable"], False)
        self.assertIs(DESIGN["authorizes"], False)
        self.assertIs(DESIGN["enableable"], False)
        self.assertEqual(DESIGN["hw"], 0)
        self.assertEqual(DESIGN["plan_current"], [])

    def test_44_fixes_travados_unicos(self):
        self.assertEqual(len(FIXES), 44)
        self.assertEqual(len({f["id"] for f in FIXES}), 44)
        self.assertTrue(all(f["locked"] for f in FIXES))
        self.assertFalse(any(f["evidence_present"] for f in FIXES))

    def test_categorias_somam_44(self):
        self.assertEqual(DESIGN["fixes_by_category"], {
            "binding": 8, "clocks_power": 8, "condicional": 8,
            "esqueleto": 8, "irq": 5, "reg": 7})

    def test_cobertura_26_a_29(self):
        cov = coverage()
        self.assertEqual(set(cov), set(BLOCKED))
        self.assertEqual(min(cov.values()), 26)
        self.assertEqual(max(cov.values()), 29)
        self.assertEqual(cov["pio"], 26)

    def test_nenhum_flip_unico_desbloqueia(self):
        flips = single_flips()
        self.assertEqual(len(flips), 53)  # 44 fixes + 8 gates + hw
        self.assertTrue(all(x["nodes_unlocked"] == [] for x in flips))
        self.assertTrue(all(x["authorizes"] is False for x in flips))

    def test_flip_de_fix_deixa_43_travados(self):
        for x in single_flips():
            if x["kind"] == "fix":
                self.assertEqual(x["remaining_locked"], 43)

    def test_min_flips_schema_26(self):
        self.assertEqual(
            DESIGN["min_flips_to_unlock_any_node_schema_only"], 26)

    def test_44_fechados_nao_autoriza(self):
        self.assertIs(DESIGN["all_44_closed_authorizes"], False)
        self.assertIs(DESIGN["all_44_and_gates_hw0_authorizes"], False)
        self.assertIs(DESIGN["schema_is_hw_evidence"], False)

    def test_schema_rascunho_fechado(self):
        sd = DESIGN["schema_draft"]
        self.assertIs(sd["additionalProperties"], False)
        self.assertIs(sd["unevaluatedProperties"], False)
        self.assertEqual(sd["properties"]["status"]["enum"], ["disabled"])
        self.assertTrue(all(e["status"] == "disabled" for e in sd["examples"]))

    def test_gates_todos_fechados(self):
        self.assertEqual(set(DESIGN["gates"]), set(GATES))
        self.assertFalse(any(DESIGN["gates"].values()))

    def test_fixtures_negativas_recusadas(self):
        self.assertGreaterEqual(len(FIXTURES), 12)
        for fx in FIXTURES:
            d = copy.deepcopy(DESIGN)
            node = d
            for seg in fx["path"][:-1]:
                node = node[seg]
            if fx["op"] == "set":
                node[fx["path"][-1]] = fx["value"]
            elif fx["op"] == "delete":
                del node[fx["path"][-1]]
            else:
                node[fx["path"][-1]].append(fx["value"])
            with self.assertRaises(Refused, msg=fx["name"]):
                validate(d)

    def test_bool_int_e_string_recusados(self):
        for path, val in [(["hw"], True), (["authorizes"], "false"),
                          (["fixes", 0, "locked"], 1),
                          (["gates", "prova_hw_73"], 0)]:
            with self.assertRaises(Refused):
                validate(mutated(path, val))

    def test_vazio_e_chave_extra_recusados(self):
        with self.assertRaises(Refused):
            validate({})
        with self.assertRaises(Refused):
            validate(mutated(["extra"], 1))

    def test_fix_destravado_recusado(self):
        with self.assertRaises(Refused):
            validate(mutated(["fixes", 0, "locked"], False))

    def test_inferencias_proibidas_fechadas(self):
        self.assertGreaterEqual(len(DESIGN["forbidden_inferences"]), 12)
        self.assertEqual(DESIGN["forbidden_open"], [])

    def test_cli_rc(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "dt12_checker.py"),
             str(LANE / "design.json"), "--fixtures",
             str(LANE / "fixtures.json")], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        io = subprocess.run(
            [sys.executable, str(LANE / "dt12_checker.py"), "/nope.json"],
            capture_output=True, text=True)
        self.assertEqual(io.returncode, 2)
        uso = subprocess.run(
            [sys.executable, str(LANE / "dt12_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(uso.returncode, 2)


if __name__ == "__main__":
    unittest.main()
