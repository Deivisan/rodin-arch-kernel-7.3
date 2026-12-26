"""Testes w6-73-dt6 (stdlib unittest). NAO-FLASHABLE HW=0."""
import copy
import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w6-73-dt6"
sys.path.insert(0, str(LANE))

from dt6_facts import BLOCKED, FACTS, NAMES  # noqa: E402
from dt6_model import (apply, blockers, build, checksum, mutations,  # noqa: E402
                       signature, silent_pairs, total_blockers)
from dt6_validate import authorizes, evaluate_enable, validate  # noqa: E402

DESIGN = json.loads((LANE / "design.json").read_text(encoding="utf-8"))
FIXTURES = json.loads((LANE / "fixtures.json").read_text(encoding="utf-8"))


class TestDt6(unittest.TestCase):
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

    def test_espaco_de_claims(self):
        c = DESIGN["claim_space"]
        self.assertEqual((c["nodes"], c["slots"]), (22, 110))
        self.assertEqual(c["single_mutations"], 242)
        self.assertEqual(c["pair_mutations_distinct_slots"], 28963)
        self.assertEqual(c["baseline_blocked"], 13)
        self.assertEqual(c["baseline_total_blockers"], 52)
        self.assertEqual(total_blockers(FACTS), 52)

    def test_reg_present_15(self):
        self.assertEqual(
            sum(FACTS[n]["reg_present"] for n in NAMES), 15)
        self.assertFalse(FACTS["pio"]["reg_present"])
        self.assertFalse(FACTS["dsi_drm"]["reg_present"])

    def test_simples_sempre_detectada_l1(self):
        sig0 = signature(FACTS, 1)
        for m in mutations():
            self.assertNotEqual(signature(apply([m]), 1), sig0, m)

    def test_silenciosos_por_nivel(self):
        sp = DESIGN["detectors"]["silent_pairs"]
        self.assertEqual(sp, {"L0": 28963, "L1": 678, "L2": 41,
                              "L3": 38, "L4": 0})
        self.assertEqual(len(silent_pairs(1)), 678)
        self.assertEqual(len(silent_pairs(2)), 41)
        self.assertEqual(len(silent_pairs(3)), 38)

    def test_aninhamento(self):
        s1 = set(silent_pairs(1))
        s2 = set(silent_pairs(2))
        s3 = set(silent_pairs(3))
        self.assertTrue(s3 <= s2 <= s1)

    def test_distancia_minima(self):
        self.assertEqual(DESIGN["detectors"]["min_silent_distance"],
                         {"L0": 1, "L1": 2, "L2": 2, "L3": 2, "L4": None})

    def test_silenciosos_l3_sao_trocas(self):
        for a, b in silent_pairs(3):
            self.assertNotEqual(a[0], b[0])
            self.assertEqual(a[1], b[1])
            # troca de valores entre os dois nos
            self.assertEqual(a[2], FACTS[b[0]][b[1]])
            self.assertEqual(b[2], FACTS[a[0]][a[1]])

    def test_silenciosos_l3_by_field(self):
        self.assertEqual(DESIGN["silent_l3_detail"]["by_field"],
                         {"status": 0, "driver": 9, "binding": 2,
                          "clocks_unknown": 1, "reg_present": 26})

    def test_estrago_silencioso_limitado(self):
        d = DESIGN["silent_l3_detail"]
        self.assertEqual(d["blocked_set_flips"], 0)
        self.assertEqual(d["blocker_vector_changed"], 12)
        self.assertEqual(d["max_per_node_blocker_delta"], 1)
        self.assertEqual(d["min_blocked_blockers"], 2)
        for p in silent_pairs(3):
            f = apply(p)
            self.assertEqual(total_blockers(f), 52)
            self.assertTrue(all(blockers(f, n) > 0 for n in BLOCKED))

    def test_corrupcao_simples_so_l0(self):
        s = DESIGN["single_corruption_if_l0_only"]
        self.assertEqual(s["blocked_count_range"], [12, 14])
        self.assertEqual(s["total_blockers_delta_range"], [-14, 4])
        self.assertEqual(s["delta_zero_count"], 109)
        self.assertIs(s["authorizes_still_false"], True)

    def test_checksum_detecta_todos_silenciosos(self):
        ck0 = checksum(FACTS)
        self.assertEqual(ck0, DESIGN["checksum_proposal"]
                         ["weighted_by_node_index"])
        for p in silent_pairs(3):
            self.assertNotEqual(checksum(apply(p)), ck0, p)
        self.assertIs(DESIGN["checksum_proposal"]["is_hw_evidence"],
                      False)

    def test_forca_bruta_amostra_pares(self):
        # Conferencia independente: pares entre as mutacoes dos 6
        # primeiros nos, assinatura L3 direta vs silent_pairs(3).
        muts = [m for m in mutations() if m[0] in NAMES[:6]]
        sig0 = signature(FACTS, 3)
        brute = {tuple(sorted((a, b), key=repr))
                 for a, b in itertools.combinations(muts, 2)
                 if a[:2] != b[:2]
                 and signature(apply((a, b)), 3) == sig0}
        self.assertEqual(brute, {p for p in silent_pairs(3)
                                 if p[0][0] in NAMES[:6]
                                 and p[1][0] in NAMES[:6]})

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
        m["hw"] = False
        self.assertTrue(validate(m))

    def test_gates_e_inferencias_fechados(self):
        self.assertTrue(all(v is False for v in DESIGN["gates"].values()))
        self.assertEqual(len(DESIGN["forbidden_inferences"]), 12)
        self.assertTrue(all(f["open"] is False
                            for f in DESIGN["forbidden_inferences"]))

    def test_cli_rc(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "dt6_checker.py"),
             str(LANE / "design.json"), "--fixtures",
             str(LANE / "fixtures.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        uso = subprocess.run([sys.executable, str(LANE / "dt6_checker.py")],
                             capture_output=True, text=True)
        self.assertEqual(uso.returncode, 2)
        io = subprocess.run(
            [sys.executable, str(LANE / "dt6_checker.py"), "nao-existe.json"],
            capture_output=True, text=True)
        self.assertEqual(io.returncode, 2)
        bad = subprocess.run(
            [sys.executable, str(LANE / "dt6_checker.py"),
             str(LANE / "fixtures.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)


if __name__ == "__main__":
    unittest.main()
