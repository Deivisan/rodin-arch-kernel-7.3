import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w12-73-therm12"
sys.path.insert(0, str(LANE))
from therm12_checker import verificar  # noqa: E402
from therm12_matrix import avaliar_topologia  # noqa: E402

BASE = json.loads((LANE / "atual-duas-folhas-independentes.json").read_text())


def mut(fn):
    m = copy.deepcopy(BASE)
    fn(m)
    return m


class Therm12Test(unittest.TestCase):
    def test_atual_pass(self):
        self.assertEqual(verificar(BASE), [])

    def test_fixtures_negativas_todas_fail(self):
        negs = sorted((LANE / "fixtures").glob("neg-*.json"))
        self.assertGreaterEqual(len(negs), 12)
        for f in negs:
            with self.subTest(f=f.name):
                self.assertTrue(verificar(json.loads(f.read_text())))

    def test_topologia_valida(self):
        self.assertEqual(avaliar_topologia(BASE["zonas"]), [])

    def test_zona_agregada_bloqueia(self):
        m = mut(lambda m: m["zonas"][0].__setitem__(
            "agrega", ["cpu-thermal", "gpu-thermal"]))
        self.assertIn("ZONA_AGREGADA", verificar(m))

    def test_zona_fantasma_bloqueia(self):
        m = mut(lambda m: m["zonas"][1].__setitem__("type", "skin-thermal"))
        self.assertIn("ZONA_FANTASMA", verificar(m))

    def test_canal_compartilhado_bloqueia(self):
        m = mut(lambda m: m["zonas"][1].__setitem__("canal_placeholder", 0))
        erros = verificar(m)
        self.assertIn("CANAL_COMPARTILHADO", erros)
        self.assertIn("CANAL_DIVERGENTE", erros)

    def test_sensor_compartilhado_bloqueia(self):
        m = mut(lambda m: m["zonas"][1].__setitem__(
            "sensor_ref", "placeholder-canal-0"))
        self.assertIn("SENSOR_COMPARTILHADO", verificar(m))

    def test_hierarquia_bloqueia(self):
        m = mut(lambda m: m["zonas"][1].__setitem__("pai", "cpu-thermal"))
        self.assertIn("HIERARQUIA_PAI_FILHO", verificar(m))

    def test_trip_inventado_bloqueia(self):
        m = mut(lambda m: m["zonas"][0].__setitem__(
            "trips", [{"temp_mc": 85000}]))
        self.assertIn("TRIP_INVENTADO", verificar(m))

    def test_cooling_map_bloqueia(self):
        m = mut(lambda m: m.__setitem__("cooling_maps", [{"trip": 0}]))
        self.assertIn("COOLING_MAP_NAO_AUTORIZADO", verificar(m))

    def test_authorizes_e_hw_bloqueiam(self):
        self.assertIn("AUTORIZACAO_INVALIDA",
                      verificar(mut(lambda m: m.__setitem__("authorizes", True))))
        self.assertIn("HW_PROVA_NAO_ZERO",
                      verificar(mut(lambda m: m.__setitem__("hw_prova", 1))))

    def test_tipos_estritos(self):
        # bool nao e int; "false" nao e False
        m = mut(lambda m: m["zonas"][0].__setitem__("canal_placeholder", False))
        self.assertTrue(verificar(m))
        m = mut(lambda m: m.__setitem__("flashable", "false"))
        self.assertIn("AUTORIZACAO_INVALIDA", verificar(m))
        m = mut(lambda m: m.__setitem__("hw_prova", False))
        self.assertIn("TIPO_INVALIDO", verificar(m))

    def test_lixo_nao_explode(self):
        for lixo in (None, [], "x", 42, {"zonas": "x"},
                     {"zonas": [None, 1, {"type": 9}]}):
            self.assertTrue(verificar(lixo))
        self.assertEqual(avaliar_topologia("x"), ["ZONAS_TIPO_INVALIDO"])

    def test_cli_exit_0_1_2_e_authorizes_false(self):
        checker = str(LANE / "therm12_checker.py")
        atual = str(LANE / "atual-duas-folhas-independentes.json")
        neg = str(sorted((LANE / "fixtures").glob("neg-*.json"))[0])
        for alvo, esperado in ((atual, 0), (neg, 1),
                               (str(LANE / "nao-existe.json"), 2)):
            r = subprocess.run([sys.executable, "-B", checker, alvo],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, esperado, alvo)
            self.assertIs(json.loads(r.stdout)["authorizes"], False)

    def test_doc_invariantes(self):
        doc = (ROOT / "docs/swarm/w12-73-therm12.md").read_text()
        for trecho in ("NAO-FLASHABLE", "cooling-maps=0", "authorizes=false",
                       "HW=0", "nenhum trip inventado"):
            self.assertIn(trecho, doc)


if __name__ == "__main__":
    unittest.main()
