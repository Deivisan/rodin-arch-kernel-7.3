import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab", "swarm", "w1-73-mailbox")
sys.path.insert(0, LANE)
import check_mailbox as chk  # noqa: E402


def load(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


class Fixtures(unittest.TestCase):
    def test_contagem_minima(self):
        self.assertGreaterEqual(len(glob.glob(os.path.join(LANE, "fixtures", "*.json"))), 12)

    def test_pass_e_fail(self):
        for path in sorted(glob.glob(os.path.join(LANE, "fixtures", "*.json"))):
            name = os.path.basename(path)
            with self.subTest(name=name):
                errs = chk.check(load(name))
                if name.startswith("pass-"):
                    self.assertEqual(errs, [])
                else:
                    self.assertTrue(errs, name)

    def test_fail_uma_violacao(self):
        for path in sorted(glob.glob(os.path.join(LANE, "fixtures", "fail-*.json"))):
            with self.subTest(name=os.path.basename(path)):
                self.assertEqual(len(chk.check(load(os.path.basename(path)))), 1)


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
        self.rejeita(lambda d: d["clients"][0].update(channel=True))
        self.rejeita(lambda d: d["clients"][0].update(ack_required=1))
        self.rejeita(lambda d: d["clients"][0].update(timeout_ms="100"))
        self.rejeita(lambda d: d.update(flashable="false"))
        self.rejeita(lambda d: d.update(hw_evidence=1))
        self.rejeita(lambda d: d["clients"][0].update(shmem=0))

    def test_estruturas(self):
        self.rejeita(lambda d: d.update(controllers=[]))
        self.rejeita(lambda d: d.update(clients=[]))
        self.rejeita(lambda d: d.update(remotes=[]))
        self.rejeita(lambda d: d.pop("shmem"))
        self.rejeita(lambda d: d["clients"][0].update(extra=1))
        self.rejeita(lambda d: d["controllers"][0].update(num_channels=0))
        self.rejeita(lambda d: d["clients"][0].update(timeout_ms=5001))


class Cli(unittest.TestCase):
    def run_cli(self, arg):
        return subprocess.run(
            [sys.executable, os.path.join(LANE, "check_mailbox.py"), arg],
            capture_output=True, text=True)

    def test_rc(self):
        ok = self.run_cli(os.path.join(LANE, "fixtures", "pass-minimo.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        bad = self.run_cli(os.path.join(LANE, "fixtures", "fail-canal-duplicado.json"))
        self.assertEqual(bad.returncode, 1)
        missing = self.run_cli(os.path.join(LANE, "fixtures", "nao-existe.json"))
        self.assertNotEqual(missing.returncode, 0)


if __name__ == "__main__":
    unittest.main()
