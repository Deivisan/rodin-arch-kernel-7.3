import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab", "swarm", "w3-73-nfc3")
sys.path.insert(0, LANE)
import check_nfc3 as chk  # noqa: E402


def load(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


class Fixtures(unittest.TestCase):
    def test_contagem_minima(self):
        self.assertGreaterEqual(
            len(glob.glob(os.path.join(LANE, "fixtures", "*.json"))), 12)

    def test_tres_pass(self):
        passes = glob.glob(os.path.join(LANE, "fixtures", "pass-*.json"))
        self.assertGreaterEqual(len(passes), 3)

    def test_pass_e_fail(self):
        for path in sorted(glob.glob(os.path.join(LANE, "fixtures",
                                                  "*.json"))):
            name = os.path.basename(path)
            with self.subTest(name=name):
                errs = chk.check(load(name))
                if name.startswith("pass-"):
                    self.assertEqual(errs, [])
                else:
                    self.assertTrue(errs, name)


class MutacoesFailClosed(unittest.TestCase):
    def setUp(self):
        self.doc = load("pass-completo-ese-aid.json")

    def rejeita(self, mut, src=None):
        d = copy.deepcopy(src or self.doc)
        mut(d)
        self.assertTrue(chk.check(d))

    def aceita(self, mut):
        d = copy.deepcopy(self.doc)
        mut(d)
        self.assertEqual(chk.check(d), [])

    def test_vazio_e_tipos(self):
        for bad in ({}, [], None, "false", 0, True):
            self.assertTrue(chk.check(bad))

    def test_envelope(self):
        self.rejeita(lambda d: d.update(lane="w1-73-nfc"))
        self.rejeita(lambda d: d.update(flashable="false"))
        self.rejeita(lambda d: d.update(hw_evidence=True))
        self.rejeita(lambda d: d.pop("session"))

    def test_bool_int_e_string(self):
        s = lambda d: d["session"]  # noqa: E731
        self.rejeita(lambda d: s(d)["steps"][0].update(timeout_ms="500"))
        self.rejeita(lambda d: s(d)["routing"][0].update(priority=True))
        self.rejeita(lambda d: s(d)["power_states"]["screen-off"]
                     .update(discovery=0))
        self.rejeita(lambda d: s(d)["discovery"][0]
                     .update(bitrate_kbps=106.0))

    def test_ordem_fases(self):
        s = lambda d: d["session"]  # noqa: E731
        self.rejeita(lambda d: s(d)["steps"].pop(3))  # sem routing-set
        self.rejeita(lambda d: s(d)["steps"].__setitem__(
            slice(4, 6), [s(d)["steps"][5], s(d)["steps"][4]]))
        self.aceita(lambda d: s(d)["steps"].pop(2))  # config-set opcional

    def test_discovery_bitrates(self):
        s = lambda d: d["session"]  # noqa: E731
        self.rejeita(lambda d: s(d)["discovery"][0]
                     .update(bitrate_kbps=212, tech="nfc-v"))
        self.aceita(lambda d: s(d)["discovery"].append(
            {"tech": "nfc-v", "mode": "poll", "bitrate_kbps": 26}))

    def test_routing(self):
        s = lambda d: d["session"]  # noqa: E731
        self.rejeita(lambda d: s(d)["routing"][2]
                     .update(value="A000000004101"))  # AID impar
        self.rejeita(lambda d: s(d)["routing"][0]
                     .update(destination="sim"))
        self.rejeita(lambda d: s(d)["routing"][1].update(priority=256))

    def test_power_states(self):
        s = lambda d: d["session"]  # noqa: E731
        self.rejeita(lambda d: s(d)["power_states"].pop("screen-off"))
        self.rejeita(lambda d: s(d)["power_states"]["screen-off"]
                     .update(listen_routing="uicc"))  # sem rota uicc

    def test_rf_interfaces(self):
        s = lambda d: d["session"]  # noqa: E731
        self.rejeita(lambda d: s(d)["rf_interfaces"].append(
            {"name": "frame", "max_payload_bytes": 64}))
        self.rejeita(lambda d: s(d)["rf_interfaces"][0]
                     .update(max_payload_bytes=31))


class Cli(unittest.TestCase):
    def run_cli(self, arg):
        return subprocess.run(
            [sys.executable, os.path.join(LANE, "check_nfc3.py"), arg],
            capture_output=True, text=True)

    def test_rc_pass(self):
        ok = self.run_cli(os.path.join(LANE, "fixtures",
                                       "pass-minimo.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout)
        self.assertIn("NAO-FLASHABLE", ok.stdout)

    def test_rc_fail(self):
        bad = self.run_cli(os.path.join(
            LANE, "fixtures", "fail-steps-fora-de-ordem.json"))
        self.assertEqual(bad.returncode, 1)
        self.assertIn("FAIL", bad.stdout)

    def test_rc_ausente_e_sem_arg(self):
        missing = self.run_cli(os.path.join(LANE, "fixtures",
                                            "nao-existe.json"))
        self.assertNotEqual(missing.returncode, 0)
        noarg = subprocess.run(
            [sys.executable, os.path.join(LANE, "check_nfc3.py")],
            capture_output=True, text=True)
        self.assertEqual(noarg.returncode, 2)


if __name__ == "__main__":
    unittest.main()
