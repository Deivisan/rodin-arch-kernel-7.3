import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab", "swarm", "w8-73-iommu8")
sys.path.insert(0, LANE)
import iommu8_checker as chk  # noqa: E402


def load(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


class Fixtures(unittest.TestCase):
    def test_contagem_minima(self):
        names = [os.path.basename(p)
                 for p in glob.glob(os.path.join(LANE, "fixtures", "*.json"))]
        self.assertGreaterEqual(len([n for n in names
                                     if n.startswith("fail-")]), 12)
        self.assertGreaterEqual(len([n for n in names
                                     if n.startswith("pass-")]), 1)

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
        self.rejeita(lambda d: d.update(hw_evidence=False))
        self.rejeita(lambda d: d["domains"][0].update(asid=True))
        self.rejeita(lambda d: d["operations"][1].update(size="8192"))
        self.rejeita(lambda d: d.update(authorizes="false"))
        self.rejeita(lambda d: d.update(its_present=0))

    def test_envelope_e_gic_sem_its(self):
        self.rejeita(lambda d: d.update(lane="w1-73-iommu"))
        self.rejeita(lambda d: d.update(kernel="6.6"))
        self.rejeita(lambda d: d.update(flashable=True))
        self.rejeita(lambda d: d.update(msi_via_iommu=True))
        self.rejeita(lambda d: d.pop("operations"))
        self.rejeita(lambda d: d["domains"][0].update(extra=1))

    def test_regime_traducao(self):
        self.rejeita(lambda d: d["domains"][0].update(stage=0))
        self.rejeita(lambda d: d["domains"][0].update(asid=256))
        self.rejeita(lambda d: d["domains"][0].update(asid=-1))
        self.rejeita(lambda d: d["domains"][0].update(granule=2048))
        self.rejeita(lambda d: d["domains"][0].update(page_sizes=[]))
        self.rejeita(lambda d: d["domains"][0].update(
            page_sizes=[2097152, 4096]))
        self.rejeita(lambda d: d["domains"][0].update(iova_bits=64))

    def test_isolamento(self):
        self.rejeita(lambda d: d["groups"][0].update(devices=[]))
        self.rejeita(lambda d: d["groups"][0].update(
            devices=["disp0", "disp0"]))
        self.rejeita(lambda d: d["groups"][0].update(domain="dom-x"))
        self.rejeita(lambda d: d["groups"][0].update(id=-1))

    def test_ciclo_attach_detach(self):
        self.rejeita(lambda d: d["operations"].insert(
            1, {"op": "attach", "group": "grp-disp"}))
        self.rejeita(lambda d: d["operations"].insert(
            0, {"op": "detach", "group": "grp-disp"}))
        self.rejeita(lambda d: d.update(operations=[]))
        self.rejeita(lambda d: d["operations"].append(
            {"op": "attach", "group": "grp-x"}))

    def test_map_unmap(self):
        self.rejeita(lambda d: d["operations"][1].update(prot="x"))
        self.rejeita(lambda d: d["operations"][1].update(size=0))
        self.rejeita(lambda d: d["operations"][1].update(va=-4096))
        self.rejeita(lambda d: d["operations"][1].update(domain="dom-x"))
        self.rejeita(lambda d: d["operations"][3].update(va=536870912))

    def test_invalidate_e_sync(self):
        # invalidate antes do unmap: mapping ainda vivo
        def move(d):
            inv = d["operations"].pop(4)
            d["operations"].insert(2, inv)
        self.rejeita(move)
        self.rejeita(lambda d: d["operations"][2].update(size=4096))
        self.rejeita(lambda d: d["operations"][2].update(direction="DMA_TO_DEVICE"))

    def test_vazamentos(self):
        self.rejeita(lambda d: d["operations"].pop(4))  # sem invalidate
        self.rejeita(lambda d: d["operations"].pop(3))  # sem unmap
        self.rejeita(lambda d: d["operations"].pop(5))  # sem detach

    def test_op_desconhecida_e_chaves(self):
        self.rejeita(lambda d: d["operations"].append({"op": "fault"}))
        self.rejeita(lambda d: d["operations"][0].update(extra=1))
        self.rejeita(lambda d: d["operations"][1].pop("prot"))


class Cli(unittest.TestCase):
    def run_cli(self, arg):
        return subprocess.run(
            [sys.executable, os.path.join(LANE, "iommu8_checker.py"), arg],
            capture_output=True, text=True)

    def test_rc_pass(self):
        ok = self.run_cli(os.path.join(LANE, "fixtures", "pass-minimo.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout)

    def test_rc_fail(self):
        bad = self.run_cli(os.path.join(
            LANE, "fixtures", "fail-remap-sem-invalidate.json"))
        self.assertEqual(bad.returncode, 1)

    def test_rc_ausente_e_sem_arg(self):
        missing = self.run_cli(os.path.join(LANE, "fixtures", "nao-existe.json"))
        self.assertNotEqual(missing.returncode, 0)
        noarg = subprocess.run(
            [sys.executable, os.path.join(LANE, "iommu8_checker.py")],
            capture_output=True, text=True)
        self.assertNotEqual(noarg.returncode, 0)


if __name__ == "__main__":
    unittest.main()
