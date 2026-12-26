"""Testes w12-73-gps12: desenho GNSS, privacidade total (offline).

NAO-FLASHABLE, HW=0. Nenhum teste abre dispositivo/coletar posicao.
"""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w12-73-gps12"
sys.path.insert(0, str(LANE))
from gps12_checker import validate_manifest  # noqa: E402
from gps12_matrix import DESIGN_OPS, FALSE_FLAGS, REQUIRED_OPS  # noqa: E402

FIXTURES = sorted((LANE / "fixtures").glob("*.json"))


def valid():
    return json.loads((LANE / "fixtures" / "pass-01-desenho-completo.json")
                      .read_text(encoding="utf-8"))


class TestGps12(unittest.TestCase):
    def test_01_fixtures_veredito(self):
        self.assertGreaterEqual(len(FIXTURES), 40)
        for path in FIXTURES:
            with self.subTest(path.name):
                errors = validate_manifest(json.loads(path.read_text()))
                if path.name.startswith("pass-"):
                    self.assertEqual(errors, [])
                else:
                    self.assertTrue(errors, path.name)

    def test_02_doze_categorias_obrigatorias(self):
        self.assertEqual(len(REQUIRED_OPS), 12)
        for op in REQUIRED_OPS:
            m = valid()
            m["operations"] = [o for o in m["operations"] if o["op"] != op]
            self.assertTrue(validate_manifest(m), op)

    def test_03_flags_bool_exato(self):
        for flag in FALSE_FLAGS:
            for bad in (True, 0, "false", None, 0.0):
                m = valid(); m[flag] = bad
                self.assertTrue(validate_manifest(m), (flag, bad))
            m = valid(); del m[flag]
            self.assertTrue(validate_manifest(m), flag)

    def test_04_hw_zero_int_exato(self):
        for bad in (1, -1, False, True, 0.0, "0", None):
            m = valid(); m["hw_evidence"] = bad
            self.assertTrue(validate_manifest(m), bad)

    def test_05_estados_que_coletam_falham(self):
        # "Bom mas coleta" nao e privacidade total nesta lane.
        for state in ("on_device_only", "coarse_only", "emergency_only",
                      "opt_in_granted", "shared_anonymized", "pseudonymous",
                      "inferred_locally", "encrypted_at_rest", "enabled",
                      "unknown", "present", "running", ""):
            m = valid(); m["operations"][0]["state"] = state
            self.assertTrue(validate_manifest(m), state)

    def test_06_ops_proibidas_e_desconhecidas(self):
        for op in ("collect_location", "track", "geofence", "gnss_start",
                   "supl_connect", "inject_location", "nmea_read", "flash",
                   "check_vibes", ""):
            m = valid()
            m["operations"].append({"op": op, "target": "gnss_fix",
                                    "state": "absent", "mode": "design_only"})
            self.assertTrue(validate_manifest(m), op)

    def test_07_mode_so_design_only(self):
        for mode in ("rw", "ro", "readonly", "execute", "", None, 0):
            m = valid(); m["operations"][0]["mode"] = mode
            self.assertTrue(validate_manifest(m), mode)

    def test_08_campos_estritos_e_duplicada(self):
        m = valid(); m["operations"][0]["extra"] = "x"
        self.assertTrue(validate_manifest(m))
        m = valid(); del m["operations"][0]["state"]
        self.assertTrue(validate_manifest(m))
        m = valid(); m["operations"].append(copy.deepcopy(m["operations"][0]))
        self.assertTrue(validate_manifest(m))
        m = valid(); m["extra"] = 1
        self.assertTrue(validate_manifest(m))

    def test_09_chaves_proibidas_qualquer_profundidade(self):
        for key in ("latitude", "nmea", "imei", "bssid", "cell_id",
                    "consent-granted", "retention_days", "home_address",
                    "timestamp", "payload", "token"):
            m = valid(); m["operations"][0][key] = "x"
            self.assertTrue(validate_manifest(m), key)

    def test_10_valores_vazantes_falham(self):
        for val in ("-12.3456, -38.1234", "https://example.invalid",
                    "a@b.example", "aa:bb:cc:dd:ee:ff", "192.0.2.1",
                    "123456789012345", "$GPGGA", "/data/x", "fastboot"):
            m = valid(); m["operations"][0]["target"] = val
            self.assertTrue(validate_manifest(m), val)

    def test_11_tipos_e_ausencias_fail_closed(self):
        for bad in (None, [], "x", 0, True, {}):
            self.assertTrue(validate_manifest(bad), bad)
        for bad_ops in (None, {}, "x", [], [None], ["x"], [{}]):
            m = valid(); m["operations"] = bad_ops
            self.assertTrue(validate_manifest(m), bad_ops)

    def test_12_teto_operacoes(self):
        m = valid()
        extra = [{"op": "check_alternative_source", "target": t,
                  "state": "denied", "mode": "design_only"}
                 for t in DESIGN_OPS["check_alternative_source"]]
        m["operations"] = (m["operations"] + extra) * 4
        self.assertGreater(len(m["operations"]), 32)
        self.assertTrue(validate_manifest(m))

    def test_13_identidade_manifesto(self):
        for field, bad in (("schema", "w7-73-gps7/v1"), ("kernel", "6.6"),
                           ("device", "outro"), ("soc", "mt0000"),
                           ("kernel", 7.3), ("device", None)):
            m = valid(); m[field] = bad
            self.assertTrue(validate_manifest(m), (field, bad))

    def test_14_cli_pass_fail_ilegivel(self):
        cli = [sys.executable, str(LANE / "gps12_checker.py")]
        ok = subprocess.run(cli + [str(LANE / "fixtures" /
                            "pass-01-desenho-completo.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(cli + [str(LANE / "fixtures" /
                             "fail-01-authorizes-location-true.json")],
                             capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        ileg = subprocess.run(cli + ["-"], input="{quebrado",
                              capture_output=True, text=True)
        self.assertEqual(ileg.returncode, 2)
        grande = subprocess.run(cli + ["-"], input=" " * (64 * 1024 + 1),
                                capture_output=True, text=True)
        self.assertEqual(grande.returncode, 1)

    def test_15_alternativas_e_sensiveis_cobertos(self):
        self.assertIn("ip_geolocation",
                      DESIGN_OPS["check_alternative_source"])
        self.assertIn("sensor_dead_reckoning",
                      DESIGN_OPS["check_alternative_source"])
        for target in ("home", "work", "health", "worship", "school"):
            self.assertIn(target, DESIGN_OPS["check_sensitive_place_design"])


if __name__ == "__main__":
    unittest.main()
