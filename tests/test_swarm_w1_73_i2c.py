import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab", "swarm", "w1-73-i2c")
sys.path.insert(0, LANE)
import check_i2c as chk  # noqa: E402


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

    def aceita(self, mut):
        d = copy.deepcopy(self.doc)
        mut(d)
        self.assertEqual(chk.check(d), [])

    def test_vazio_e_tipos(self):
        for bad in ({}, [], None, "false", 0, True):
            self.assertTrue(chk.check(bad))

    def test_bool_int_e_string(self):
        self.rejeita(lambda d: d["buses"][0].update(id=False))
        self.rejeita(lambda d: d["buses"][0].update(irq=True))
        self.rejeita(lambda d: d["buses"][0].update(speed_hz="400000"))
        self.rejeita(lambda d: d.update(flashable="false"))
        self.rejeita(lambda d: d.update(authorizes=0))
        self.rejeita(lambda d: d.update(hw_evidence=False))

    def test_envelope(self):
        self.rejeita(lambda d: d.update(kernel="6.6"))
        self.rejeita(lambda d: d.pop("buses"))
        self.rejeita(lambda d: d["buses"][0].update(extra=1))
        self.rejeita(lambda d: d["buses"][0].pop("timing"))

    def test_fronteiras_endereco_7bit(self):
        self.aceita(lambda d: d["buses"][0]["devices"][0].update(addr=0x08))
        self.aceita(lambda d: d["buses"][0]["devices"][0].update(addr=0x77))
        self.rejeita(lambda d: d["buses"][0]["devices"][0].update(addr=0x07))
        self.rejeita(lambda d: d["buses"][0]["devices"][0].update(addr=0x78))

    def test_endereco_10bit(self):
        def dez(d, addr):
            d["buses"][0].update(addressing_bits=10)
            d["buses"][0]["devices"][0].update(addr=addr)
        self.aceita(lambda d: dez(d, 0x3FF))
        self.rejeita(lambda d: dez(d, 0x400))

    def test_mesmo_addr_outro_barramento_passa(self):
        self.aceita(lambda d: d["buses"][1]["devices"][0].update(addr=0x38))

    def test_timing_fronteiras(self):
        # 400k: periodo 2500ns; minimos hi600/lo1300
        self.aceita(lambda d: d["buses"][0]["timing"].update(
            scl_high_ns=1200, scl_low_ns=1300))
        self.rejeita(lambda d: d["buses"][0]["timing"].update(
            scl_high_ns=599, scl_low_ns=1901))
        self.rejeita(lambda d: d["buses"][0]["timing"].update(
            scl_high_ns=600, scl_low_ns=1300))  # soma 1900 < periodo
        self.rejeita(lambda d: d["buses"][0]["timing"].update(
            scl_high_ns=3000, scl_low_ns=3000))  # soma > 2x periodo

    def test_clock_e_velocidade(self):
        self.rejeita(lambda d: d["buses"][0].update(clock_hz=400000))
        self.rejeita(lambda d: d["buses"][0].update(speed_hz=3400000,
                                                    clock_hz=26000000))
        self.rejeita(lambda d: d["buses"][0].update(speed_hz=0))

    def test_dma_e_pullup(self):
        self.aceita(lambda d: d["buses"][0].update(dma_channels=[]))
        self.rejeita(lambda d: d["buses"][0].update(dma_channels=[0, 0]))
        self.rejeita(lambda d: d["buses"][0].update(dma_channels=[-1]))
        self.aceita(lambda d: d["buses"][0].update(pullup_ohms=500))
        self.rejeita(lambda d: d["buses"][0].update(pullup_ohms=499))

    def test_compatible_malformado(self):
        # Contrato DT 'vendor,part': exatamente uma virgula, os dois
        # lados nao-vazios, minusculas, sem espaco. Antes o checker so
        # exigia uma virgula e aceitava todos estes mutantes.
        for bad in (",touch", "vendor,", "vendor,touch,extra",
                    "vendor,,touch", "vendor, touch", "VENDOR,Touch",
                    "-vendor,touch", "vendor,-touch"):
            self.rejeita(
                lambda d, b=bad: d["buses"][0]["devices"][0].update(
                    compatible=b))
        self.aceita(lambda d: d["buses"][0]["devices"][0].update(
            compatible="mediatek,mt6375"))
        self.aceita(lambda d: d["buses"][0]["devices"][0].update(
            compatible="vendor,fuel-gauge"))

    def test_reg_irq_id(self):
        self.rejeita(lambda d: d["buses"][0].update(reg=[0, 0]))
        self.rejeita(lambda d: d["buses"][0].update(irq=0))
        self.rejeita(lambda d: d["buses"][0].update(id=-1))
        self.rejeita(lambda d: d["buses"][0].update(name=" i2c0"))


class Cli(unittest.TestCase):
    def run_cli(self, arg):
        return subprocess.run(
            [sys.executable, os.path.join(LANE, "check_i2c.py"), arg],
            capture_output=True, text=True)

    def test_rc_pass(self):
        ok = self.run_cli(os.path.join(LANE, "fixtures", "pass-minimo.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout)
        self.assertIn("NAO-FLASHABLE", ok.stdout)

    def test_rc_fail_e_ausente(self):
        bad = self.run_cli(os.path.join(
            LANE, "fixtures", "fail-addr-reservado-alto.json"))
        self.assertEqual(bad.returncode, 1)
        missing = self.run_cli(os.path.join(LANE, "fixtures", "nao-existe.json"))
        self.assertNotEqual(missing.returncode, 0)


if __name__ == "__main__":
    unittest.main()
