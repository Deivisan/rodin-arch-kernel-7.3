"""Testes w8-73-net8: integridade temporal contadores/carrier (offline)."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w8-73-net8"
sys.path.insert(0, str(LANE))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


checker = _load("net8_checker")
gen = _load("net8_gen_fixtures")


def fixture(name):
    return json.loads((LANE / "fixtures" / name).read_text(encoding="utf-8"))


class FixturesTest(unittest.TestCase):
    def test_todas_fixtures_veredito(self):
        paths = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(paths), 16)
        self.assertGreaterEqual(
            sum(p.name.startswith("fail-") for p in paths), 12)
        for p in paths:
            errs = checker.check_manifest(fixture(p.name))
            self.assertEqual(not errs, p.name.startswith("pass-"),
                             f"{p.name}: {errs}")

    def test_cli_fixtures_rc0(self):
        r = subprocess.run([sys.executable, str(LANE / "net8_checker.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_cli_arquivo_pass_e_fail(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "net8_checker.py"),
             str(LANE / "fixtures" / "pass-tudo-parado-zero.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout)
        bad = subprocess.run(
            [sys.executable, str(LANE / "net8_checker.py"),
             str(LANE / "fixtures" / "fail-flashable-true.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout)

    def test_cli_ilegivel_rc2(self):
        r = subprocess.run(
            [sys.executable, str(LANE / "net8_checker.py"),
             str(LANE / "fixtures" / "nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


class DerivadosTest(unittest.TestCase):
    def test_ppm_e_deltas_na_mao(self):
        # rx: +100 pacotes/+14000B, drop +2; tx: +50/+7000B
        # ppm = 2e6 // (100+50+2) = 13157 (conta manual, nao do checker)
        samples = [
            gen.sample(0),
            gen.sample(1000, rx_bytes=14000, tx_bytes=7000, rx_packets=100,
                       tx_packets=50, rx_dropped=2),
            gen.sample(2000, rx_bytes=14000, tx_bytes=7000, rx_packets=100,
                       tx_packets=50, rx_dropped=2),
        ]
        d = checker.compute_declared(samples)
        self.assertEqual(d["rx_bytes_delta"], 14000)
        self.assertEqual(d["dropped_delta"], 2)
        self.assertEqual(d["drop_ratio_ppm"], 13157)
        self.assertEqual(d["epochs"], 1)

    def test_epoch_nao_soma_atraves_do_reset(self):
        m = fixture("pass-reenumerate-epoch-ccmni-drop.json")
        ecm = m["traces"][0]["declared"]
        # epoch0: 14000->28000 = +14000; epoch1: 0->7000 = +7000; total 21000
        self.assertEqual(ecm["rx_bytes_delta"], 21000)
        self.assertEqual(ecm["epochs"], 2)
        self.assertEqual(ecm["carrier_flaps"], 2)

    def test_subdeclarar_drop_falha_mesmo_com_summary_coerente(self):
        m = fixture("pass-ecm-wlan-flap-declarado.json")
        m["traces"][1]["declared"]["dropped_delta"] = 0
        m["summary"]["total_dropped_delta"] = 0
        m["summary"]["any_drop"] = False
        self.assertTrue(checker.check_manifest(m))


class FailClosedTest(unittest.TestCase):
    def setUp(self):
        self.base = fixture("pass-ecm-wlan-flap-declarado.json")

    def assertFails(self, mutate):
        m = copy.deepcopy(self.base)
        mutate(m)
        self.assertTrue(checker.check_manifest(m))

    def test_tipos_nao_objeto(self):
        for bad in (None, [], "x", 0, True):
            self.assertTrue(checker.check_manifest(bad))

    def test_vazio_e_ausencias(self):
        self.assertTrue(checker.check_manifest({}))
        for key in list(self.base):
            self.assertFails(lambda m, k=key: m.pop(k))

    def test_bool_int_e_string_false(self):
        self.assertFails(lambda m: m.update(authorizes=0))
        self.assertFails(lambda m: m.update(authorizes="false"))
        self.assertFails(lambda m: m.update(hw_percent=False))
        self.assertFails(lambda m: m["summary"].update(any_drop=1))
        self.assertFails(lambda m: m["traces"][0].update(mtu=False))

    def test_contador_negativo_e_float(self):
        self.assertFails(
            lambda m: m["traces"][0]["samples"][1].update(rx_bytes=-1))
        self.assertFails(
            lambda m: m["traces"][0]["samples"][1].update(rx_bytes=1.5))

    def test_identidade_embutida_string(self):
        fake_ip = ".".join(["10", "0", "0", "1"])
        self.assertFails(lambda m: m.update(mode=fake_ip))
        fake_mac = ":".join(["aa"] * 6)
        self.assertFails(lambda m: m["traces"][0].update(kind=fake_mac))

    def test_authorizes_aninhado_true(self):
        self.assertFails(
            lambda m: m["control_channel"].update(authorizes_write=True))

    def test_resume_sem_suspend(self):
        self.assertFails(
            lambda m: m["traces"][0]["samples"][1].update(event="resume"))

    def test_epoch_salto_dois(self):
        def mut(m):
            s = m["traces"][0]["samples"][2]
            s.update(epoch=2, event="reset")
        self.assertFails(mut)

    def test_traces_vazias_e_amostras_curtas(self):
        self.assertFails(lambda m: m.update(traces=[]))
        self.assertFails(
            lambda m: m["traces"][0].update(
                samples=m["traces"][0]["samples"][:2]))

    def test_referencia_66_nao_e_prova(self):
        m = copy.deepcopy(self.base)
        self.assertEqual(checker.check_manifest(m), [])
        self.assertIs(m["reference_66"]["proves_73"], False)
        self.assertEqual(m["hw_percent"], 0)
        self.assertIs(m["authorizes"], False)


if __name__ == "__main__":
    unittest.main()
