import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab", "swarm", "w10-73-pinctrl10")
sys.path.insert(0, LANE)
import pinctrl10_check as chk  # noqa: E402
import pinctrl10_model as model  # noqa: E402


def load(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


class Fixtures(unittest.TestCase):
    def test_contagem_negativas_minima(self):
        fails = glob.glob(os.path.join(LANE, "fixtures", "fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)

    def test_pass_e_fail(self):
        for path in sorted(glob.glob(os.path.join(LANE, "fixtures", "*.json"))):
            name = os.path.basename(path)
            with self.subTest(name=name):
                errs = chk.check(load(name))
                if name.startswith("pass-"):
                    self.assertEqual(errs, [])
                else:
                    self.assertTrue(errs, name)


class Modelo(unittest.TestCase):
    def test_parse_name_canonico(self):
        self.assertEqual(model.parse_name("GPIO0"), 0)
        self.assertEqual(model.parse_name("GPIO234"), 234)

    def test_parse_name_rejeita_nao_canonico(self):
        for bad in ("GPIO021", "gpio21", "GPIO", "GPIO-1", "GPIO1234", 21, None):
            self.assertIsNone(model.parse_name(bad), bad)

    def test_conjunto_provado_tem_17(self):
        self.assertEqual(len(model.PROVEN_MUX0), 17)
        self.assertNotIn(9, model.PROVEN_MUX0)  # ocupado touch, nao provado

    def test_recount_completo(self):
        doc = load("pass-completo-17.json")
        self.assertEqual(model.recount(doc["defines"])["complete_proven_set"], True)
        self.assertEqual(model.recount(doc["defines"])["alt_functions"], 0)


class MutacoesFailClosed(unittest.TestCase):
    def setUp(self):
        self.doc = load("pass-parcial-unknown.json")

    def rejeita(self, mut):
        d = copy.deepcopy(self.doc)
        mut(d)
        self.assertTrue(chk.check(d))

    def test_vazio_e_tipos(self):
        for bad in ({}, [], None, "false", 0, True):
            self.assertTrue(chk.check(bad))

    def test_bool_nao_e_int(self):
        self.rejeita(lambda d: d.update(hw_evidence=False))
        self.rejeita(lambda d: d["defines"][1].update(mux=False))
        self.rejeita(lambda d: d["claimed"].update(total=True))

    def test_string_false_nao_e_bool(self):
        self.rejeita(lambda d: d.update(authorizes="false"))
        self.rejeita(lambda d: d["source"].update(in_corpus="false"))

    def test_funcao_alt_inventada(self):
        self.rejeita(lambda d: d["defines"][1].update(mux=2))
        self.rejeita(lambda d: d["defines"][1].update(function="uart"))

    def test_proven_fora_dos_17(self):
        def mut(d):
            d["defines"][0].update(mux=0, function="gpio",
                                   status="proven-mux0", citation=model.CITATION)
            d["claimed"] = model.recount(d["defines"])
        self.rejeita(mut)

    def test_duplicado_e_ordem(self):
        self.rejeita(lambda d: d["defines"].append(dict(d["defines"][1])))
        self.rejeita(lambda d: d["defines"].reverse())

    def test_fonte_primaria(self):
        self.rejeita(lambda d: d["source"].update(header="pinfunc.h"))
        self.rejeita(lambda d: d["source"].update(in_corpus=True))

    def test_claimed_mente(self):
        self.rejeita(lambda d: d["claimed"].update(unknown=0))
        self.rejeita(lambda d: d["claimed"].update(complete_proven_set=True))

    def test_pin_fora_de_faixa(self):
        self.rejeita(lambda d: d["defines"].append(
            {"name": "GPIO253", "pin": 253, "mux": None, "function": None,
             "status": "unknown", "citation": None}))


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, "-B", os.path.join(LANE, "pinctrl10_check.py"), *args],
            capture_output=True, text=True)

    def test_cli_fixtures_rc0(self):
        self.assertEqual(self.run_cli("--fixtures").returncode, 0)

    def test_cli_arquivo_fail_rc1(self):
        path = os.path.join(LANE, "fixtures", "fail-alt-mux1.json")
        self.assertEqual(self.run_cli(path).returncode, 1)

    def test_cli_ausente_e_uso(self):
        self.assertNotEqual(self.run_cli("nao-existe.json").returncode, 0)
        self.assertEqual(self.run_cli("--bogus").returncode, 2)


if __name__ == "__main__":
    unittest.main()
