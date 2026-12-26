import copy
import importlib.util
import json
import math
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-wifi"
spec = importlib.util.spec_from_file_location(
    "w1_73_wifi_checker", LANE / "w1_73_wifi_checker.py")
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)


def load(name):
    return json.loads((LANE / name).read_text())


class TestW173Wifi(unittest.TestCase):
    def test_fixtures_todas(self):
        fx = load("fixtures.json")
        self.assertGreaterEqual(len(fx), 12)
        for f in fx:
            with self.subTest(f["nome"]):
                self.assertEqual(chk.avaliar(f["manifesto"])["veredito"],
                                 f["esperado"])

    def test_modelo_honesto_bloqueia(self):
        r = chk.avaliar(load("modelo.json"))
        self.assertEqual(r["veredito"], "BLOCKED_INVENTARIO")
        self.assertFalse(r["pronto_wifi"])
        self.assertFalse(r["authorizes"])
        self.assertFalse(r["flashable"])

    def test_matriz_cobre_etapas(self):
        m = load("matriz.json")
        self.assertFalse(m["flashable"])
        self.assertEqual([e["etapa"] for e in m["etapas"]],
                         list(range(8)))

    def test_pass_etapa0_nao_e_pronto(self):
        fx = {f["nome"]: f["manifesto"] for f in load("fixtures.json")}
        r = chk.avaliar(fx["pass-etapa0-sintetico"])
        self.assertEqual(r["veredito"], "PASS_OFFLINE")
        self.assertFalse(r["pronto_wifi"])
        r7 = chk.avaliar(fx["pass-etapa7-sintetico"])
        self.assertTrue(r7["pronto_wifi"])
        self.assertFalse(r7["authorizes"])  # PASS nunca autoriza

    def test_armadilhas_fail_closed(self):
        fx = {f["nome"]: f["manifesto"] for f in load("fixtures.json")}
        base = fx["pass-etapa7-sintetico"]
        casos = []
        m = copy.deepcopy(base); m["evidencias"]["carga-coexist"][
            "throughput_mbps"] = math.nan; casos.append(m)
        m = copy.deepcopy(base); m["etapa_reivindicada"] = 8; casos.append(m)
        m = copy.deepcopy(base); m["etapa_reivindicada"] = "7"; casos.append(m)
        m = copy.deepcopy(base); del m["evidencias"]; casos.append(m)
        m = copy.deepcopy(base); m["placar_movido"] = "false"; casos.append(m)
        m = copy.deepcopy(base); m["evidencias"]["inventario"][
            "chip_connsys"] = ""; casos.append(m)
        for m in casos:
            self.assertNotEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")
        self.assertEqual(chk.avaliar(None)["veredito"], "REJECTED_FORMATO")
        self.assertEqual(chk.avaliar([])["veredito"], "REJECTED_FORMATO")

    def test_privacidade_nao_ecoa(self):
        fx = {f["nome"]: f["manifesto"] for f in load("fixtures.json")}
        m = copy.deepcopy(fx["pass-etapa7-sintetico"])
        m["evidencias"]["assoc-dhcp"]["nota"] = "aa:bb:cc:dd:ee:ff"
        r = chk.avaliar(m)
        self.assertEqual(r["veredito"], "REJECTED_PRIVACIDADE")
        self.assertNotIn("aa:bb", json.dumps(r))

    def test_ip_documentacao_ok(self):
        fx = {f["nome"]: f["manifesto"] for f in load("fixtures.json")}
        m = copy.deepcopy(fx["pass-etapa7-sintetico"])
        m["evidencias"]["assoc-dhcp"]["nota"] = "servidor 192.0.2.10"
        self.assertEqual(chk.avaliar(m)["veredito"], "PASS_OFFLINE")


if __name__ == "__main__":
    unittest.main()
