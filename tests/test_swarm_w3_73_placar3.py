#!/usr/bin/env python3
"""Testes da lane w3-73-placar3 (ledger de deltas, NAO-FLASHABLE)."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w3-73-placar3"
sys.path.insert(0, str(LANE))
import check_placar3 as ck  # noqa: E402


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


class Placar3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = load(LANE / "manifest.json")
        cls.fixtures = sorted((LANE / "fixtures").glob("*.json"))

    def test_01_manifest_honesto_passa(self):
        self.assertEqual(ck.check(self.manifest), [])

    def test_02_manifest_zero_deltas_score_igual_baseline(self):
        self.assertEqual(self.manifest["deltas"], [])
        self.assertEqual(self.manifest["current"], self.manifest["baseline"])
        self.assertEqual(self.manifest["current"]["offline_numerator"], 54)
        self.assertEqual(self.manifest["current"]["offline_percent"], 28.42)

    def test_03_hw_zero_e_nao_flashable(self):
        m = self.manifest
        self.assertEqual(m["current"]["hw_numerator"], 0)
        self.assertIs(m["flashable"], False)
        self.assertIs(m["authorizes_flash"], False)
        self.assertIs(m["executes_hardware"], False)
        self.assertEqual(m["claimed_verdict"], "NAO-FLASHABLE")
        self.assertEqual(m["gates"][-1], {"id": "G5", "status": "blocked"})

    def test_04_fixtures_pass_passam(self):
        ps = [p for p in self.fixtures if p.name.startswith("pass-")]
        self.assertGreaterEqual(len(ps), 3)
        for p in ps:
            self.assertEqual(ck.check(load(p)), [], p.name)

    def test_05_fixtures_fail_falham(self):
        fs = [p for p in self.fixtures if p.name.startswith("fail-")]
        self.assertGreaterEqual(len(fs), 12)
        for p in fs:
            self.assertTrue(ck.check(load(p)), p.name)

    def test_06_credito_sintetico_fecha_ledger(self):
        m = load(LANE / "fixtures/pass-credito-sintetico.json")
        self.assertEqual(m["current"]["offline_numerator"],
                         54 + sum(d["cells"] for d in m["deltas"]))
        self.assertEqual(m["current"]["offline_percent"], 29.47)

    def test_07_retracao_sintetica_fecha_ledger(self):
        m = load(LANE / "fixtures/pass-retracao-sintetica.json")
        self.assertEqual(m["current"]["offline_numerator"], 53)
        self.assertEqual(m["current"]["offline_percent"], 27.89)
        self.assertTrue(m["deltas"][0]["reason"])

    def test_08_score_sem_delta_e_fail(self):
        m = copy.deepcopy(self.manifest)
        m["current"]["offline_numerator"] = 55
        m["current"]["offline_percent"] = round(100 * 55 / 190, 2)
        self.assertTrue(any("ledger nao fecha" in e for e in ck.check(m)))

    def test_09_delta_hw_sempre_fail(self):
        m = load(LANE / "fixtures/pass-credito-sintetico.json")
        m["deltas"][0]["axis"] = "hw"
        self.assertTrue(ck.check(m))

    def test_10_celula_duplicada_e_fail(self):
        m = load(LANE / "fixtures/pass-credito-sintetico.json")
        d2 = copy.deepcopy(m["deltas"][0])
        d2["id"], d2["cells"] = "d-002", 1
        d2["cell_ids"] = ["clocks:01"]
        m["deltas"].append(d2)
        m["current"]["offline_numerator"] = 57
        m["current"]["offline_percent"] = 30.0
        self.assertTrue(any("duplicado" in e for e in ck.check(m)))

    def test_11_tipos_estritos_bool_e_string(self):
        for key, val in [("offline_numerator", True),
                         ("offline_percent", "28.42"),
                         ("hw_numerator", False)]:
            m = copy.deepcopy(self.manifest)
            m["current"][key] = val
            self.assertTrue(ck.check(m), (key, val))

    def test_12_baseline_adulterada_e_fail(self):
        m = copy.deepcopy(self.manifest)
        m["baseline"]["offline_numerator"] = 53
        m["baseline"]["offline_percent"] = 27.89
        self.assertTrue(ck.check(m))

    def test_13_evidencia_sem_sha_e_fail(self):
        m = load(LANE / "fixtures/pass-credito-sintetico.json")
        m["deltas"][0]["evidence"][0]["sha256"] = None
        self.assertTrue(ck.check(m))

    def test_14_placar_nao_credita_a_si_mesmo(self):
        m = load(LANE / "fixtures/pass-credito-sintetico.json")
        for k in ("source_lane", "reaudited_by"):
            mm = copy.deepcopy(m)
            mm["deltas"][0][k] = "w3-73-placar3"
            self.assertTrue(ck.check(mm), k)

    def test_15_cli_manifest_rc0_e_fail_rc1(self):
        ok = subprocess.run([sys.executable, str(LANE / "check_placar3.py")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        bad = subprocess.run(
            [sys.executable, str(LANE / "check_placar3.py"),
             str(LANE / "fixtures/fail-ledger-nao-fecha.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)

    def test_16_cli_arquivo_ilegivel_fail_closed(self):
        r = subprocess.run([sys.executable, str(LANE / "check_placar3.py"),
                            str(LANE / "fixtures/nao-existe.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)
        self.assertIn("FAIL", r.stdout)

    def test_17_docs_declaram_nao_flashable_e_ledger(self):
        doc = (ROOT / "docs/swarm/w3-73-placar3.md").read_text()
        for s in ("NAO-FLASHABLE", "54/190", "28,42%", "HW 0/190",
                  "ledger", "G5"):
            self.assertIn(s, doc)

    def test_18_matriz_21_subsistemas_exata(self):
        self.assertEqual(len(self.manifest["subsystems"]), 21)
        self.assertEqual(self.manifest["subsystems"], ck.SUBSYSTEMS)


if __name__ == "__main__":
    unittest.main()
