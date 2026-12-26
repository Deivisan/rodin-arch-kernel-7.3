import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab", "swarm", "w1-73-iommu")
sys.path.insert(0, LANE)
import check_iommu_smi as chk  # noqa: E402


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
        self.rejeita(lambda d: d.update(address_bits=True))
        self.rejeita(lambda d: d["larbs"][0].update(id=False))
        self.rejeita(lambda d: d["consumers"][0]["iova"].update(size="4096"))
        self.rejeita(lambda d: d.update(flashable="false"))
        self.rejeita(lambda d: d.update(hw_evidence=1))

    def test_estruturas(self):
        self.rejeita(lambda d: d.update(larbs=[]))
        self.rejeita(lambda d: d["larbs"][0].update(ports=[]))
        self.rejeita(lambda d: d["consumers"][0].update(mode="identity"))
        self.rejeita(lambda d: d.pop("reserved"))
        self.rejeita(lambda d: d["larbs"][0].update(extra=1))


class Cli(unittest.TestCase):
    def run_cli(self, arg):
        return subprocess.run(
            [sys.executable, os.path.join(LANE, "check_iommu_smi.py"), arg],
            capture_output=True, text=True)

    def test_rc(self):
        ok = self.run_cli(os.path.join(LANE, "fixtures", "pass-minimo.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout)
        bad = self.run_cli(os.path.join(LANE, "fixtures", "fail-mode-bypass.json"))
        self.assertEqual(bad.returncode, 1)
        missing = self.run_cli(os.path.join(LANE, "fixtures", "nao-existe.json"))
        self.assertNotEqual(missing.returncode, 0)


if __name__ == "__main__":
    unittest.main()
