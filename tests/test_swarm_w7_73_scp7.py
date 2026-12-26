import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w7-73-scp7"
_spec = importlib.util.spec_from_file_location(
    "scp7_absence_check", LANE / "scp7_absence_check.py")
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)
CONTRACT = json.loads((LANE / "contract.json").read_text(encoding="utf-8"))


def mutated(fn):
    doc = copy.deepcopy(CONTRACT)
    fn(doc)
    return doc


class Scp7AbsenceTest(unittest.TestCase):
    def test_contract_valid(self):
        self.assertEqual(check.validate(CONTRACT), [])

    def test_envelope_nao_flashable_hw0(self):
        self.assertIs(CONTRACT["flashable"], False)
        self.assertIs(CONTRACT["authorizes"], False)
        self.assertIs(type(CONTRACT["hw_evidence"]), int)
        self.assertEqual(CONTRACT["hw_evidence"], 0)
        self.assertEqual(CONTRACT["scp_assumption"],
                         "absent_or_unresponsive")

    def test_fixtures_pass_e_fail(self):
        passes = sorted((LANE / "fixtures").glob("pass-*.json"))
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(passes), 3)
        self.assertGreaterEqual(len(fails), 12)
        for f in passes:
            with self.subTest(f=f.name):
                self.assertEqual(
                    check.validate(json.loads(f.read_text())), [])
        for f in fails:
            with self.subTest(f=f.name):
                self.assertNotEqual(
                    check.validate(json.loads(f.read_text())), [])

    def test_sensorhub_nao_bloqueia_boot(self):
        sh = [c for c in CONTRACT["consumers"] if c["name"] == "sensorhub"]
        self.assertEqual(len(sh), 1)
        self.assertIs(sh[0]["boot_blocking"], False)
        bad = mutated(lambda d: d["consumers"][0].update(boot_blocking=True))
        self.assertNotEqual(check.validate(bad), [])

    def test_sem_dado_fabricado_nem_zero_valido(self):
        for c in CONTRACT["consumers"]:
            self.assertIs(c["fabricated_data_allowed"], False)
            self.assertIs(c["zero_fill_as_valid"], False)
            self.assertIs(c["wakeup_source_allowed"], False)

    def test_required_falha_visivel(self):
        def add(d, fb, es="propagate_enodev"):
            c = copy.deepcopy(d["consumers"][1])
            c.update(name="consumer_req", criticality="required",
                     fallback=fb, error_surface=es, probe_order=9,
                     depends_on=[])
            if fb == "last_known_flagged":
                c.update(data_policy=fb, stale_max_ms=1000,
                         stale_flag_required=True)
            d["consumers"].append(c)
        self.assertEqual(check.validate(mutated(
            lambda d: add(d, "fail_visible"))), [])
        for fb in ("disable_cleanly", "last_known_flagged"):
            self.assertNotEqual(check.validate(mutated(
                lambda d, fb=fb: add(d, fb))), [])
        self.assertNotEqual(check.validate(mutated(
            lambda d: add(d, "fail_visible", "status_unavailable"))), [])

    def test_stale_so_sinalizado_e_limitado(self):
        def stale(d, **kw):
            c = d["consumers"][0]
            c.update(fallback="last_known_flagged",
                     data_policy="last_known_flagged",
                     stale_max_ms=5000, stale_flag_required=True)
            c.update(kw)
        self.assertEqual(check.validate(mutated(stale)), [])
        for kw in ({"stale_flag_required": False},
                   {"stale_max_ms": None}, {"stale_max_ms": 0},
                   {"stale_max_ms": 60001}, {"stale_max_ms": "5000"}):
            self.assertNotEqual(check.validate(mutated(
                lambda d, kw=kw: stale(d, **kw))), [], kw)

    def test_orcamento_de_espera_somado(self):
        # Cada consumidor sozinho cabe; a soma estoura o budget.
        def blow(d):
            for c in d["consumers"]:
                c.update(timeout_ms=3000, max_retries=1,
                         retry_backoff_ms=100)
        self.assertNotEqual(check.validate(mutated(blow)), [])
        ok = mutated(lambda d: d.update(boot_budget_ms=20000))
        # budget maior sozinho nao salva se a soma original ja cabia:
        self.assertEqual(check.validate(ok), [])

    def test_retry_e_backoff_coerentes(self):
        for kw in ({"max_retries": 4}, {"max_retries": -1},
                   {"max_retries": 0, "retry_backoff_ms": 100},
                   {"timeout_ms": 9}, {"timeout_ms": 5001}):
            self.assertNotEqual(check.validate(mutated(
                lambda d, kw=kw: d["consumers"][0].update(kw))), [], kw)

    def test_dependencias_aciclicas_e_ordenadas(self):
        cyc = mutated(lambda d: d["consumers"][0].update(
            depends_on=["consumer_aux"]))
        self.assertNotEqual(check.validate(cyc), [])
        unk = mutated(lambda d: d["consumers"][1].update(
            depends_on=["fantasma"]))
        self.assertNotEqual(check.validate(unk), [])
        inv = mutated(lambda d: d["consumers"][0].update(probe_order=3))
        self.assertNotEqual(check.validate(inv), [])

    def test_recovery_sem_loop(self):
        self.assertIs(CONTRACT["recovery"]["infinite_retry"], False)
        self.assertIs(CONTRACT["recovery"]["power_cycle_scp"], False)
        for kw in ({"infinite_retry": True}, {"power_cycle_scp": True},
                   {"max_reprobe": 6}, {"reprobe_interval_ms": 999},
                   {"reprobe_requires_presence_proof": False}):
            self.assertNotEqual(check.validate(mutated(
                lambda d, kw=kw: d["recovery"].update(kw))), [], kw)

    def test_actions_e_gates_fechados(self):
        self.assertTrue(all(v is False
                            for v in CONTRACT["actions"].values()))
        for g in CONTRACT["gates"]:
            self.assertEqual(g["status"], "pending")
            self.assertIs(g["proof"], False)
            self.assertIs(g["authorizes"], False)

    def test_tipos_estritos(self):
        for fn in (lambda d: d.update(authorizes="false"),
                   lambda d: d.update(hw_evidence=False),
                   lambda d: d.update(flashable=0),
                   lambda d: d["consumers"][0].update(timeout_ms=True),
                   lambda d: d["consumers"][0].update(log_budget="1"),
                   lambda d: d.update(extra=1),
                   lambda d: d["consumers"][0].pop("fallback")):
            self.assertNotEqual(check.validate(mutated(fn)), [])

    def test_malformado_nao_explode(self):
        for bad in (None, [], "x", 0, {"consumers": [{"name": ["x"]}]},
                    mutated(lambda d: d["consumers"][1].update(
                        depends_on=[["sensorhub"]])),
                    mutated(lambda d: d.update(consumers="sensorhub"))):
            self.assertNotEqual(check.validate(bad), [])

    def test_presenca_afirmada_reprova(self):
        for v in ("present", "absent_proven", True, None):
            self.assertNotEqual(check.validate(mutated(
                lambda d, v=v: d.update(scp_assumption=v))), [], v)

    def test_cli_rc(self):
        cli = [sys.executable, str(LANE / "scp7_absence_check.py")]
        ok = subprocess.run(cli + [str(LANE / "contract.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(
            cli + [str(LANE / "fixtures" / "fail-boot-blocking.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        missing = subprocess.run(cli + [str(LANE / "nao-existe.json")],
                                 capture_output=True, text=True)
        self.assertNotEqual(missing.returncode, 0)

    def test_doc_declara_limites(self):
        doc = (ROOT / "docs" / "swarm" / "w7-73-scp7.md").read_text(
            encoding="utf-8")
        for needle in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "w1-73-scp", "sensorhub"):
            self.assertIn(needle, doc)


if __name__ == "__main__":
    unittest.main()
