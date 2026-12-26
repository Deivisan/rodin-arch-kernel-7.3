#!/usr/bin/env python3
"""Testes offline w1-73-touch: desenho Goodix, quarentena chip/compatible."""
import copy, importlib.util, json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-touch"
spec = importlib.util.spec_from_file_location("check_touch", LANE / "check_touch.py")
ck = importlib.util.module_from_spec(spec); spec.loader.exec_module(ck)
load = lambda n: json.loads((LANE / "fixtures" / n).read_text())  # noqa: E731

class Touch73(unittest.TestCase):
    def avaliar(self, p):
        r = ck.avaliar(p)
        for f in ("executar", "authorizes", "declares_fix",
                  "flash_reboot_ufs_autorizado", "escrita_spi_real_autorizada",
                  "raw_forcado_autorizado"):
            self.assertIs(r[f], False, f)
        self.assertIs(r["hypothesis_only"], True)
        return r
    def test_pass_teto_offline(self):
        r = self.avaliar(load("pass-desenho.json"))
        self.assertEqual(r["veredito"], "DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA")
        self.assertEqual(r["bloqueadores"], [])
    def test_todas_fixtures_fail_bloqueiam(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            r = self.avaliar(json.loads(f.read_text()))
            self.assertTrue(r["bloqueadores"], f.name)
            self.assertEqual(r["veredito"], "BLOQUEADO_NAO_FLASHABLE_TOUCH", f.name)
    def test_matriz_completa(self):
        m = json.loads((LANE / "matriz.json").read_text())
        self.assertIs(m["executar"], False); self.assertIs(m["authorizes"], False)
        self.assertIs(m["declares_fix"], False); self.assertIs(m["hypothesis_only"], True)
        self.assertEqual(set(m["proibidos_sempre"]),
                         {"flash_reboot_ufs", "escrita_spi_real",
                          "raw_forcado", "declarar_fix"})
        ids = [i["id"] for i in m["itens"]]
        self.assertEqual(len(ids), len(set(ids))); self.assertGreaterEqual(len(ids), 12)
        for i in m["itens"]:
            self.assertTrue(i["gate"].strip() and i["evidencia"].strip(), i["id"])
            self.assertIn(i["estado"], ("quarentena", "desenho"), i["id"])
            self.assertEqual(i["acoes_permitidas"], [], i["id"])
    def test_quarentena_chip_e_compatible(self):
        m = json.loads((LANE / "matriz.json").read_text())
        q = {i["id"] for i in m["itens"] if i["estado"] == "quarentena"}
        self.assertTrue({"modelo-chip", "dt-binding-compatible"} <= q)
    def test_chip_ou_compatible_chutado_bloqueia(self):
        p = load("pass-desenho.json"); p["chip_assertado"] = "GT0000"
        self.assertIn("chip_assertado_sem_fonte", self.avaliar(p)["bloqueadores"])
        p = load("pass-desenho.json"); p["compatible_assertado"] = "goodix,x"
        self.assertIn("compatible_assertado_sem_fonte", self.avaliar(p)["bloqueadores"])
    def test_vazio_e_tipos_errados_fail_closed(self):
        for p in ({}, None, [], {"itens": "goodix"}, {"executar": 0, "authorizes": 0}):
            self.assertTrue(self.avaliar(copy.deepcopy(p))["bloqueadores"], repr(p))
if __name__ == "__main__":
    unittest.main()
