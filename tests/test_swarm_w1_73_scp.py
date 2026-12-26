import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab", "swarm", "w1-73-scp")
sys.path.insert(0, LANE)
import check_scp as chk  # noqa: E402


def load(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


class Fixtures(unittest.TestCase):
    def test_contagem_minima(self):
        self.assertGreaterEqual(
            len(glob.glob(os.path.join(LANE, "fixtures", "*.json"))), 12)

    def test_pass_e_fail(self):
        for path in sorted(glob.glob(os.path.join(LANE, "fixtures", "*.json"))):
            name = os.path.basename(path)
            with self.subTest(name=name):
                errs = chk.check(load(name))
                if name.startswith("pass-"):
                    self.assertEqual(errs, [])
                else:
                    self.assertTrue(errs, name)


class MutacoesFailClosed(unittest.TestCase):
    def setUp(self):
        self.doc = load("pass-minimo.json")

    def rejeita(self, mut):
        d = copy.deepcopy(self.doc)
        mut(d)
        self.assertTrue(chk.check(d))

    def test_vazio_e_tipos(self):
        for bad in ({}, [], None, "false", 0, True, 3.5):
            self.assertTrue(chk.check(bad))

    def test_bool_int_e_string(self):
        self.rejeita(lambda d: d.update(hw_evidence=False))
        self.rejeita(lambda d: d["cores"][0].update(id=True))
        self.rejeita(lambda d: d["channels"][0].update(max_payload="256"))
        self.rejeita(lambda d: d.update(flashable="false"))
        self.rejeita(lambda d: d["firmware"].update(present=1))
        self.rejeita(lambda d: d["firmware"].update(load_authorized=0))

    def test_estruturas_malformadas_nao_levantam(self):
        # tipos nao-hashable / aninhados errados: FAIL, nunca excecao
        self.rejeita(lambda d: d["channels"][0].update(direction=["x"]))
        self.rejeita(lambda d: d["channels"][0].update(core=["scp-core0"]))
        self.rejeita(lambda d: d["regions"][0].update(kind={"k": 1}))
        self.rejeita(lambda d: d.update(sequence="load"))
        self.rejeita(lambda d: d.update(sequence=[{"action": ["flash"],
                                                   "target": None}]))
        self.rejeita(lambda d: d.update(cores="scp-core0"))
        self.rejeita(lambda d: d.pop("sequence"))
        self.rejeita(lambda d: d["firmware"].update(extra=1))

    def test_ciclo_de_vida(self):
        self.rejeita(lambda d: d["sequence"].append(
            {"action": "unload_firmware", "target": None}))  # unload duplo
        self.rejeita(lambda d: d["sequence"].insert(
            2, {"action": "start_core", "target": "scp-core0"}))  # start duplo
        self.rejeita(lambda d: d["sequence"].insert(
            1, {"action": "open_channel", "target": "ipi-audio"}))  # core parado
        self.rejeita(lambda d: d["sequence"].__setitem__(
            0, {"action": "load_firmware", "target": "scp-core0"}))

    def test_sequence_vazia_com_firmware_e_desenho_parado(self):
        d = copy.deepcopy(self.doc)
        d["sequence"] = []
        self.assertEqual(chk.check(d), [])


class Cli(unittest.TestCase):
    def run_cli(self, arg):
        return subprocess.run(
            [sys.executable, os.path.join(LANE, "check_scp.py"), arg],
            capture_output=True, text=True)

    def test_rc(self):
        ok = self.run_cli(os.path.join(LANE, "fixtures", "pass-minimo.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout)
        bad = self.run_cli(os.path.join(LANE, "fixtures", "fail-teardown-sujo.json"))
        self.assertEqual(bad.returncode, 1)
        missing = self.run_cli(os.path.join(LANE, "fixtures", "nao-existe.json"))
        self.assertNotEqual(missing.returncode, 0)


if __name__ == "__main__":
    unittest.main()
