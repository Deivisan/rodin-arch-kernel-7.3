import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab", "swarm", "w1-73-gpio")
sys.path.insert(0, LANE)
import check_gpio as chk  # noqa: E402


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
        for bad in ({}, [], None, "false", 0, True):
            self.assertTrue(chk.check(bad))

    def test_bool_int_e_string(self):
        self.rejeita(lambda d: d.update(ngpio=True))
        self.rejeita(lambda d: d["lines"][0].update(offset=False))
        self.rejeita(lambda d: d["lines"][2].update(initial="0"))
        self.rejeita(lambda d: d.update(flashable="false"))
        self.rejeita(lambda d: d.update(hw_evidence=1))
        self.rejeita(lambda d: d["consumers"][0].update(wakeup=1))

    def test_estruturas(self):
        self.rejeita(lambda d: d.update(lines=[]))
        self.rejeita(lambda d: d["lines"][0].update(offset=-1))
        self.rejeita(lambda d: d.pop("consumers"))
        self.rejeita(lambda d: d["lines"][0].update(extra=1))
        self.rejeita(lambda d: d["consumers"][0].update(
            flags=["input", "output"]))
        self.rejeita(lambda d: d.update(reserved_offsets=[31, 31]))


class Cli(unittest.TestCase):
    def run_cli(self, arg):
        return subprocess.run(
            [sys.executable, os.path.join(LANE, "check_gpio.py"), arg],
            capture_output=True, text=True)

    def test_rc(self):
        ok = self.run_cli(os.path.join(LANE, "fixtures", "pass-minimo.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout)
        bad = self.run_cli(os.path.join(
            LANE, "fixtures", "fail-wakeup-sem-trigger.json"))
        self.assertEqual(bad.returncode, 1)
        missing = self.run_cli(os.path.join(LANE, "fixtures", "nao-existe.json"))
        self.assertNotEqual(missing.returncode, 0)


if __name__ == "__main__":
    unittest.main()
