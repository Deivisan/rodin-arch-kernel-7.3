import copy
import glob
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab", "swarm", "w7-73-nfc7")
sys.path.insert(0, LANE)
import nfc7_check as chk  # noqa: E402


def load(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


class Fixtures(unittest.TestCase):
    def test_contagem_negativas(self):
        fails = glob.glob(os.path.join(LANE, "fixtures", "fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)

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
        for bad in ({}, [], None, "false", 0, True, 7.3):
            self.assertTrue(chk.check(bad))

    def test_envelope(self):
        self.rejeita(lambda d: d.update(lane="w3-73-nfc3"))
        self.rejeita(lambda d: d.update(flashable="false"))
        self.rejeita(lambda d: d.update(hw_evidence=False))
        self.rejeita(lambda d: d.pop("device"))
        self.rejeita(lambda d: d["device"].update(extra=1))

    def test_identidade_66(self):
        self.rejeita(lambda d: d["device"].update(node="/dev/nq-nci0"))
        self.rejeita(lambda d: d["device"].update(driver="nxp_spi"))
        self.rejeita(lambda d: d["device"].update(bus="uart"))

    def test_ese_fora(self):
        self.rejeita(lambda d: d["device"].update(ese_present="false"))
        self.rejeita(lambda d: d["device"].update(nfcee=["host", "ese"]))
        self.aceita(lambda d: d["device"].update(nfcee=["host", "uicc"]))

    def test_permissoes(self):
        for bad in ("0666", "0600", "660", 660, "rwx------"):
            self.rejeita(lambda d, b=bad: d["device"].update(permissions=b))
        self.aceita(lambda d: d["device"].update(permissions="0640"))
        self.rejeita(lambda d: d["device"].update(group="root"))

    def test_open_exclusivo(self):
        self.rejeita(lambda d: d["device"]["open"].update(max_openers=0))
        self.rejeita(lambda d: d["device"]["open"].update(max_openers=-1))
        self.rejeita(lambda d: d["device"]["open"].update(blocking=1))
        self.rejeita(lambda d: d["device"]["open"].update(nonblocking=False))

    def test_framing(self):
        f = lambda d: d["device"]["framing"]  # noqa: E731
        self.rejeita(lambda d: f(d).update(length_field_offset=1))
        self.rejeita(lambda d: f(d).update(max_payload_bytes="255"))
        self.rejeita(lambda d: f(d).update(max_payload_bytes=255.0))
        self.rejeita(lambda d: f(d).update(write_atomic=False))
        self.rejeita(lambda d: f(d).update(oid_max=64))
        self.aceita(lambda d: f(d).update(max_payload_bytes=32,
                                          max_packet_bytes=35))

    def test_mt(self):
        f = lambda d: d["device"]["framing"]  # noqa: E731
        self.rejeita(lambda d: f(d).update(mt_values=[0, 1, 2, 4]))
        self.rejeita(lambda d: f(d).update(mt_values=[0, 1, 2, True]))
        self.rejeita(lambda d: f(d).update(mt_values=[]))

    def test_poll_e_ioctls(self):
        self.rejeita(lambda d: d["device"].update(poll_events=["err"]))
        self.rejeita(lambda d: d["device"].update(
            poll_events=["in", "err", "x"]))
        self.rejeita(lambda d: d["device"]["ioctls"][1].update(arg_bytes=0))
        self.rejeita(lambda d: d["device"]["ioctls"][1].update(
            direction="sideways"))
        self.rejeita(lambda d: d["device"].update(ioctls=[]))

    def test_erros(self):
        self.rejeita(lambda d: d["device"]["errors"][0].update(errno=True))
        self.rejeita(lambda d: d["device"]["errors"].append(
            {"condition": "desconhecida", "errno": -1}))
        self.rejeita(lambda d: d["device"]["errors"].append(
            dict(d["device"]["errors"][0])))

    def test_power(self):
        self.rejeita(lambda d: d["device"]["power"].update(
            resume_requires_reopen=0))
        self.rejeita(lambda d: d["device"]["power"].pop("wake_on_irq"))


class Cli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, os.path.join(LANE, "nfc7_check.py"), *args],
            capture_output=True, text=True)

    def test_rc_pass(self):
        ok = self.run_cli(os.path.join(LANE, "fixtures", "pass-minimo.json"))
        self.assertEqual(ok.returncode, 0, ok.stdout)
        self.assertIn("NAO-FLASHABLE", ok.stdout)

    def test_rc_fail(self):
        bad = self.run_cli(os.path.join(LANE, "fixtures",
                                        "fail-ese-presente.json"))
        self.assertEqual(bad.returncode, 1)
        self.assertIn("FAIL", bad.stdout)

    def test_rc_ausente_e_sem_arg(self):
        missing = self.run_cli(os.path.join(LANE, "fixtures",
                                            "nao-existe.json"))
        self.assertNotEqual(missing.returncode, 0)
        self.assertEqual(self.run_cli().returncode, 2)


if __name__ == "__main__":
    unittest.main()
