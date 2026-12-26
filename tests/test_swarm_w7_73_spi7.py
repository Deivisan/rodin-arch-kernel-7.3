"""Testes w7-73-spi7: header-zero quarentena, fail-closed, HW=0."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w7-73-spi7"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(LANE))
    spec.loader.exec_module(mod)
    return mod


spi7_modelo = _load("spi7_modelo")
spi7_check = _load("spi7_check")


class TestSpi7(unittest.TestCase):
    def setUp(self):
        self.m = spi7_modelo.matriz_canonica()

    def test_matriz_arquivo_pass(self):
        data = json.loads((LANE / "matriz.json").read_text())
        self.assertEqual(spi7_check.check(data), [])

    def test_fixture_valida_pass(self):
        data = json.loads((LANE / "fixtures/valida.json").read_text())
        self.assertEqual(spi7_check.check(data), [])

    def test_fixtures_negativas_todas_fail(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            with self.subTest(fixture=f.name):
                self.assertTrue(spi7_check.check(json.loads(f.read_text())))

    def test_nao_flashable_hw0(self):
        self.assertIs(self.m["flashable"], False)
        self.assertEqual(self.m["hw"], 0)
        self.assertIs(type(self.m["hw"]), int)
        self.assertIs(self.m["authorizes"], False)

    def test_conclusao_nula(self):
        self.assertIsNone(self.m["conclusao"])
        d = copy.deepcopy(self.m); d["conclusao"] = "device_ausente"
        self.assertTrue(spi7_check.check(d))

    def test_nenhuma_causa_eliminada_ou_confirmada(self):
        for c in self.m["causas_compativeis"]:
            self.assertIs(c["eliminada"], False)
            self.assertIs(c["confirmada"], False)
            self.assertIsNone(c["probabilidade"])

    def test_parametros_todos_nulos(self):
        self.assertTrue(all(v is None
                            for v in self.m["parametros_nulos"].values()))

    def test_sem_acoes_permitidas(self):
        self.assertEqual(self.m["acoes_permitidas"], [])
        d = copy.deepcopy(self.m); d["acoes_permitidas"] = ["probe"]
        self.assertTrue(spi7_check.check(d))

    def test_controladores_disabled_spi3_sem_dono(self):
        spi1, spi3 = self.m["controladores"]
        self.assertEqual((spi1["reg"], spi1["irq"], spi1["status"]),
                         ("0x11011800", 753, "disabled"))
        self.assertEqual((spi3["reg"], spi3["irq"], spi3["status"]),
                         ("0x11013800", 755, "disabled"))
        self.assertIsNone(spi3["owner"])

    def test_gates_nao_executados_nao_autorizam(self):
        for g in self.m["gates"]:
            self.assertIs(g["executado"], False)
            self.assertIs(g["autoriza"], False)

    def test_bool_nao_e_int(self):
        d = copy.deepcopy(self.m); d["hw"] = False
        self.assertTrue(spi7_check.check(d))
        d = copy.deepcopy(self.m); d["authorizes"] = 0
        self.assertTrue(spi7_check.check(d))

    def test_campo_extra_e_ausente_fail(self):
        d = copy.deepcopy(self.m); d["extra"] = 1
        self.assertTrue(spi7_check.check(d))
        d = copy.deepcopy(self.m); del d["blockers"]
        self.assertTrue(spi7_check.check(d))

    def test_raiz_malformada_fail(self):
        for bad in (None, [], "false", 0, True):
            self.assertTrue(spi7_check.check(bad))

    def test_okay_e_ip_e_home_fail(self):
        for val in ("okay", ".".join(["10","0","0","1"]), "/ho" + "me/x"):
            d = copy.deepcopy(self.m); d["eixo"] = val
            self.assertTrue(spi7_check.check(d), val)

    def test_cli_pass_e_fail(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE / "spi7_check.py"),
             str(LANE / "matriz.json")], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout)
        bad = subprocess.run(
            [sys.executable, "-B", str(LANE / "spi7_check.py"),
             str(LANE / "fixtures/fail-conclusao-bus-morto.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        missing = subprocess.run(
            [sys.executable, "-B", str(LANE / "spi7_check.py"),
             str(LANE / "fixtures/inexistente.json")],
            capture_output=True, text=True)
        self.assertEqual(missing.returncode, 1)


if __name__ == "__main__":
    unittest.main()
