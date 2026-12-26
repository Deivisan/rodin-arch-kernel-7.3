import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab", "swarm", "w7-73-i2c7")
sys.path.insert(0, LANE)
import i2c7_txn as chk  # noqa: E402


def load(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


class Fixtures(unittest.TestCase):
    def test_contagem(self):
        fails = glob.glob(os.path.join(LANE, "fixtures", "fail-*.json"))
        passes = glob.glob(os.path.join(LANE, "fixtures", "pass-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        self.assertGreaterEqual(len(passes), 3)

    def test_pass_e_fail(self):
        for path in sorted(glob.glob(os.path.join(LANE, "fixtures", "*.json"))):
            name = os.path.basename(path)
            with self.subTest(name=name):
                errs = chk.check(load(name))
                self.assertEqual(errs, []) if name.startswith("pass-") \
                    else self.assertTrue(errs, name)


class Mutacoes(unittest.TestCase):
    def setUp(self):
        self.doc = load("pass-combinado-7bit.json")

    def rejeita(self, mut):
        d = copy.deepcopy(self.doc)
        mut(d)
        self.assertTrue(chk.check(d))

    def test_vazio_e_tipos(self):
        for bad in ({}, [], None, "false", 0, True):
            self.assertTrue(chk.check(bad))

    def test_bool_int_string(self):
        self.rejeita(lambda d: d.update(authorizes=0))
        self.rejeita(lambda d: d.update(hw_evidence=False))
        self.rejeita(lambda d: d["transactions"][0].update(retries=False))
        self.rejeita(lambda d: d["transactions"][0].update(speed_hz="400000"))
        self.rejeita(lambda d: d["transactions"][0].update(pec=0))

    def test_chave_desconhecida_e_ausente(self):
        self.rejeita(lambda d: d.update(extra=1))
        self.rejeita(lambda d: d["transactions"][0].pop("pec"))
        self.rejeita(lambda d: d["transactions"][0]["messages"][0].update(x=1))

    def test_gramatica_combinada(self):
        t = lambda d: d["transactions"][0]  # noqa: E731
        self.rejeita(lambda d: t(d).update(kind="write"))
        self.rejeita(lambda d: t(d)["messages"].pop())
        self.rejeita(lambda d: t(d)["messages"].append(
            {"direction": "read", "length": 1, "flags": ["I2C_M_RD"]}))

    def test_flags(self):
        m = lambda d: d["transactions"][0]["messages"][1]["flags"]  # noqa: E731
        self.rejeita(lambda d: m(d).append("I2C_M_RD"))          # duplicada
        self.rejeita(lambda d: m(d).append("I2C_M_NO_RD_ACK"))   # proibida
        self.rejeita(lambda d: m(d).append("I2C_M_XXX"))         # desconhecida
        self.rejeita(lambda d: m(d).remove("I2C_M_RD"))

    def test_fronteiras_endereco(self):
        for addr, ok in ((0x07, False), (0x08, True), (0x77, True),
                         (0x78, False)):
            d = copy.deepcopy(self.doc)
            d["transactions"][0]["address"] = addr
            self.assertEqual(chk.check(d) == [], ok, hex(addr))

    def test_orcamento_recomputado(self):
        t = self.doc["transactions"][0]
        bits = chk.wire_bits(t)
        self.assertEqual(bits, 9 * 2 + 9 * 3)
        for budget, ok in ((bits - 1, False), (bits, True),
                           (2 * bits, True), (2 * bits + 1, False)):
            d = copy.deepcopy(self.doc)
            d["transactions"][0]["budget_bits"] = budget
            self.assertEqual(chk.check(d) == [], ok, budget)

    def test_timeout_cobre_fio_e_stretch(self):
        d = copy.deepcopy(self.doc)
        d["transactions"][0].update(timeout_ms=1, clock_stretch_us=0)
        # 45 bits @400k = 113us < 1ms: passa; stretch estoura: falha
        self.assertEqual(chk.check(d), [])
        d["transactions"][0]["clock_stretch_us"] = 1000
        self.assertTrue(chk.check(d))

    def test_retry_nack(self):
        self.rejeita(lambda d: d["transactions"][0].update(
            retries=4, nack_policy="retry_within_budget"))
        self.rejeita(lambda d: d["transactions"][0].update(retries=-1))

    def test_smbus_lengths(self):
        doc = load("pass-smbus-pec-retry.json")
        for length in (2, 4):
            d = copy.deepcopy(doc)
            d["transactions"][0]["messages"][0]["length"] = length
            d["transactions"][0]["budget_bits"] = chk.wire_bits(
                d["transactions"][0])
            self.assertTrue(chk.check(d), length)

    def test_cli_rc(self):
        cli = os.path.join(LANE, "i2c7_check.py")
        ok = subprocess.run([sys.executable, cli, os.path.join(
            LANE, "fixtures", "pass-combinado-7bit.json")],
            capture_output=True, text=True)
        bad = subprocess.run([sys.executable, cli, os.path.join(
            LANE, "fixtures", "fail-ignore-nak.json")],
            capture_output=True, text=True)
        missing = subprocess.run([sys.executable, cli, "/nonexistent.json"],
                                 capture_output=True, text=True)
        self.assertEqual((ok.returncode, bad.returncode), (0, 1))
        self.assertNotEqual(missing.returncode, 0)


if __name__ == "__main__":
    unittest.main()
