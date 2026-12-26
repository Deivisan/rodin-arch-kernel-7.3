import copy
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w8-73-placar8"
sys.path.insert(0, str(LANE))
from placar8_core import (GENESIS_PREV, build_chain, check_manifest,
                          link_hash, make_link, pct_x100)

BASE = json.loads((LANE / "manifest.json").read_text())
EVIDENCE = {"ref": "lab/swarm/w9-73-exemplo/evidencia.json", "rc": 0,
            "sha256": "b" * 64}


def appended(delta, evidence, cells=None):
    m = copy.deepcopy(BASE)
    cells = BASE["offline_cells"] + delta if cells is None else cells
    m["links"].append(make_link(len(m["links"]), "w9-73-placar9", cells,
                                delta, evidence, link_hash(m["links"][-1])))
    m["offline_cells"] = cells
    m["pct_x100"] = pct_x100(cells)
    return m


class Placar8(unittest.TestCase):
    def test_manifest_pass(self):
        self.assertEqual(check_manifest(BASE), [])

    def test_placar_pinado(self):
        self.assertEqual((BASE["offline_cells"], BASE["denominator"],
                          BASE["hw_cells"], BASE["pct_x100"]),
                         (54, 190, 0, 2842))
        self.assertIs(BASE["authorizes"], False)
        self.assertEqual(BASE["verdict"], "NAO-FLASHABLE")

    def test_pct_half_up(self):
        self.assertEqual(pct_x100(54), 2842)   # 28,42%
        self.assertEqual(pct_x100(55), 2895)   # 28,95%
        self.assertEqual(pct_x100(53), 2789)   # 27,89%
        self.assertEqual(pct_x100(0), 0)
        self.assertEqual(pct_x100(190), 10000)

    def test_cadeia_real_delta_zero(self):
        self.assertEqual([l["lane"] for l in BASE["links"]],
                         ["w1-73-placar", "w3-73-placar3",
                          "w5-73-placar5", "w8-73-placar8"])
        self.assertTrue(all(l["delta_cells"] == 0 for l in BASE["links"]))
        self.assertEqual(BASE["links"][0]["prev_sha256"], GENESIS_PREV)
        for prev, link in zip(BASE["links"], BASE["links"][1:]):
            self.assertEqual(link["prev_sha256"], link_hash(prev))

    def test_reescrita_retroativa_bloqueada(self):
        m = copy.deepcopy(BASE)
        m["links"][1]["lane"] = "w3-73-placar9"  # sem refazer a cadeia
        self.assertTrue(check_manifest(m))

    def test_reordenacao_e_gap_bloqueados(self):
        m = copy.deepcopy(BASE)
        m["links"][1], m["links"][2] = m["links"][2], m["links"][1]
        self.assertTrue(check_manifest(m))
        m = copy.deepcopy(BASE)
        m["links"].pop(2)
        self.assertTrue(check_manifest(m))

    def test_bifurcacao_bloqueada(self):
        m = copy.deepcopy(BASE)
        m["links"].append(make_link(4, "w9-73-placar9", 54, 0, None,
                                    BASE["links"][3]["prev_sha256"]))
        self.assertTrue(check_manifest(m))

    def test_genesis_inflada_mesmo_refazendo_cadeia(self):
        links = build_chain([("w1-73-placar", 0, None)])
        links[0]["offline_cells"] = 55
        links[0]["pct_x100"] = pct_x100(55)
        m = copy.deepcopy(BASE)
        m["links"] = links
        m["offline_cells"], m["pct_x100"] = 55, pct_x100(55)
        self.assertTrue(check_manifest(m))

    def test_delta_com_prova_sintetico_pass(self):
        self.assertEqual(check_manifest(appended(1, EVIDENCE)), [])
        self.assertEqual(check_manifest(appended(-1, EVIDENCE)), [])

    def test_delta_sem_prova_bloqueado(self):
        self.assertTrue(check_manifest(appended(1, None)))
        self.assertTrue(check_manifest(appended(-1, None)))

    def test_evidencia_invalida_bloqueada(self):
        for ev in (dict(EVIDENCE, rc=1), dict(EVIDENCE, rc=True),
                   dict(EVIDENCE, sha256="abc"),
                   dict(EVIDENCE, sha256="B" * 64),
                   dict(EVIDENCE, ref="/tmp/x.json"),
                   dict(EVIDENCE, ref="../x.json"),
                   dict(EVIDENCE, ref="https://exemplo.invalid/x")):
            self.assertTrue(check_manifest(appended(1, ev)), ev)

    def test_hw_e_authorizes_bloqueados(self):
        m = copy.deepcopy(BASE); m["hw_cells"] = 1
        self.assertTrue(check_manifest(m))
        m = copy.deepcopy(BASE); m["authorizes"] = True
        self.assertTrue(check_manifest(m))
        m = copy.deepcopy(BASE); m["authorizes"] = "false"
        self.assertTrue(check_manifest(m))

    def test_tipos_estritos(self):
        for key, val in (("offline_cells", True), ("pct_x100", "28.42"),
                         ("denominator", 95), ("pct_x100", 2843),
                         ("kernel", "6.6"), ("verdict", "FLASHABLE")):
            m = copy.deepcopy(BASE); m[key] = val
            self.assertTrue(check_manifest(m), (key, val))

    def test_fixtures(self):
        passes = sorted((LANE / "fixtures/pass").glob("*.json"))
        fails = sorted((LANE / "fixtures/fail").glob("*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for p in passes:
            self.assertEqual(check_manifest(json.loads(p.read_text())), [],
                             p.name)
        for p in fails:
            self.assertTrue(check_manifest(json.loads(p.read_text())),
                            p.name)

    def test_cli_pass(self):
        r = subprocess.run([sys.executable, "-B",
                            str(LANE / "check_placar8.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("PASS placar8", r.stdout)
        self.assertIn("authorizes=false", r.stdout)

    def test_doc(self):
        doc = (ROOT / "docs/swarm/w8-73-placar8.md").read_text()
        for token in ("NAO-FLASHABLE", "28,42%", "54/190", "HW",
                      "authorizes=false", "hash-chain"):
            self.assertIn(token, doc)


if __name__ == "__main__":
    unittest.main()
