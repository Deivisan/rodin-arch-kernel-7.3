import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w7-73-rtc7"
sys.path.insert(0, str(LANE))
from rtc7_check import check  # noqa: E402
from rtc7_model import delta32, erro_drift_ns, ticks_ate_wrap64, ticks_para_ns  # noqa: E402

SPEC = json.loads((LANE / "spec.json").read_text(encoding="utf-8"))


class TestRtc7(unittest.TestCase):
    def test_spec_pass(self):
        self.assertEqual(check(copy.deepcopy(SPEC)), [])

    def test_cli_pass(self):
        r = subprocess.run([sys.executable, str(LANE / "rtc7_check.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("NO_GO", r.stdout)

    def test_fixtures_negativas(self):
        fx = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for f in fx:
            with self.subTest(fixture=f.name):
                self.assertNotEqual(check(json.loads(f.read_text(encoding="utf-8"))), [])
                r = subprocess.run([sys.executable, str(LANE / "rtc7_check.py"),
                                    "--fixture", str(f)], capture_output=True, text=True)
                self.assertEqual(r.returncode, 1)

    def test_um_tick_racional(self):
        self.assertEqual(ticks_para_ns(1), (76, 12))  # 1000 = 76*13 + 12

    def test_treze_ticks_1us(self):
        self.assertEqual(ticks_para_ns(13), (1000, 0))

    def test_um_segundo(self):
        self.assertEqual(ticks_para_ns(13_000_000), (1_000_000_000, 0))

    def test_drift_hora_20ppm(self):
        self.assertEqual(erro_drift_ns(3600, 20), 72_000_000)

    def test_drift_negativo(self):
        self.assertEqual(erro_drift_ns(86400, -50), -4_320_000_000)

    def test_wrap64(self):
        self.assertEqual(ticks_ate_wrap64((1 << 64) - 13_000_000), 13_000_000)
        self.assertEqual(ticks_ate_wrap64(0), 1 << 64)

    def test_delta32_wrap(self):
        self.assertEqual(delta32(0xFFFFFFF0, 0x10), 32)
        self.assertEqual(delta32(10, 5), -5)

    def test_delta32_meia_faixa_ambigua(self):
        self.assertEqual(delta32(0, 1 << 31), -(1 << 31))

    def test_authorizes_false(self):
        for k in ("authorizes", "rtcwake_authorized", "rtc_write_authorized",
                  "flash_authorized", "cntfrq_provado_hw"):
            self.assertIs(SPEC[k], False)
        self.assertEqual(SPEC["hw"], 0)
        self.assertEqual(SPEC["status"], "NAO-FLASHABLE")

    def test_ip_e_home_rejeitados_em_memoria(self):
        s = copy.deepcopy(SPEC)
        s["nao_prova"].append("host " + ".".join(["10", "0", "0", "1"]))
        self.assertNotEqual(check(s), [])
        s = copy.deepcopy(SPEC)
        s["nao_prova"].append("/" + "home" + "/alguem/x")
        self.assertNotEqual(check(s), [])

    def test_vazio_e_tipos_rejeitados(self):
        self.assertNotEqual(check({}), [])
        s = copy.deepcopy(SPEC)
        s["conversoes"] = []
        self.assertNotEqual(check(s), [])
        s = copy.deepcopy(SPEC)
        s["cntfrq_hz"] = "13000000"
        self.assertNotEqual(check(s), [])

    def test_gates_pendentes(self):
        self.assertTrue(all(g["estado"] == "pendente" and g["authorizes"] is False
                            for g in SPEC["gates"]))


if __name__ == "__main__":
    unittest.main()
