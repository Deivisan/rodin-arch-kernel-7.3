"""Testes w1-73-sens: calibracao x evento x armazenamento, null."""
import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LAB = ROOT / "lab" / "swarm" / "w1-73-sens"
spec = importlib.util.spec_from_file_location("sens_check",
                                              LAB / "sens_check.py")
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)
CONTRACT = json.loads((LAB / "contract.json").read_text())
FIXTURES = json.loads((LAB / "fixtures" / "negative.json").read_text())
MATRIX = CONTRACT["matrix"]


def cell(sensor, event, store):
    return next(c for c in MATRIX if (c["sensor"], c["event"],
                                      c["store"]) == (sensor, event, store))


class TestContratoBase(unittest.TestCase):
    def test_contrato_valido(self):
        self.assertEqual(chk.validate(CONTRACT), [])

    def test_nao_flashable_hw0_nulls(self):
        self.assertFalse(CONTRACT["flashable"])
        self.assertEqual(CONTRACT["hw"], 0)
        self.assertIsNone(CONTRACT["selected"])
        self.assertIsNone(CONTRACT["unit"])
        self.assertFalse(CONTRACT["authorizes"])

    def test_sem_enable_nem_acoes(self):
        self.assertTrue(all(v is False for v in CONTRACT["enable"].values()))
        self.assertTrue(all(v is False for v in CONTRACT["actions"].values()))

    def test_gates_e_requisitos_pending(self):
        self.assertGreaterEqual(len(CONTRACT["gates"]), 8)
        for item in CONTRACT["gates"] + CONTRACT["requirements"]:
            self.assertEqual(item["state"], "pending", item["id"])
            self.assertIsNone(item["evidence_ref"], item["id"])

    def test_vazio_e_tipos_rejeitados(self):
        for bad in ({}, [], None, "false", 0, True):
            self.assertTrue(chk.validate(bad), repr(bad))


class TestMatriz(unittest.TestCase):
    def test_288_celulas_240_48(self):
        self.assertEqual(len(MATRIX), 6 * 8 * 6)
        self.assertEqual(sum(c["role"] == "applicable" for c in MATRIX), 240)
        self.assertEqual(
            sum(c["role"] == "non_applicable" for c in MATRIX), 48)
        self.assertEqual(CONTRACT["summary"]["cells"], 288)

    def test_null_em_todas_as_celulas(self):
        for c in MATRIX:
            tag = f"{c['sensor']}/{c['event']}/{c['store']}"
            self.assertIsNone(c["value"], tag)
            self.assertIsNone(c["selected_store"], tag)
            self.assertIsNone(c["survives"], tag)
            self.assertIsNone(c["applied"], tag)
            self.assertFalse(c["proof"], tag)
            self.assertFalse(c["authorizes"], tag)

    def test_armadilhas_fechadas(self):
        for c in MATRIX:
            for k in ("zero_is_neutral", "file_exists_proves_read",
                      "survival_infers_other_event",
                      "transfers_to_new_chip"):
                self.assertFalse(c[k], (c["sensor"], k))
            self.assertTrue(c["event_trap"] and c["store_trap"])

    def test_timestamp_nao_calibravel(self):
        for e in chk.EVENTS:
            for st in chk.STORES:
                c = cell("timestamp", e, st)
                self.assertEqual(c["role"], "non_applicable")
                self.assertIsNone(c["calibration_kind"])

    def test_kinds_por_sensor(self):
        self.assertEqual(cell("gyro", "reboot", "scp_ram")
                         ["calibration_kind"], "bias_xyz")
        self.assertEqual(cell("mag", "factory_reset", "vendor_nvram")
                         ["calibration_kind"], "hard_iron_xyz")
        self.assertEqual(cell("proximity", "suspend", "none")
                         ["calibration_kind"], "threshold_hysteresis")

    def test_cobertura_total_sem_duplicata(self):
        keys = {(c["sensor"], c["event"], c["store"]) for c in MATRIX}
        self.assertEqual(len(keys), 288)

    def test_mutacao_qualquer_celula_rejeita(self):
        idx = MATRIX.index(cell("accel", "ota_update", "persist_partition"))
        for field, val in (("survives", True), ("value", 0),
                           ("selected_store", "persist_partition"),
                           ("role", "non_applicable")):
            bad = chk.apply_patch(CONTRACT, {f"matrix.{idx}.{field}": val})
            self.assertTrue(chk.validate(bad), field)


class TestFixturesNegativas(unittest.TestCase):
    def test_pelo_menos_12_fixtures(self):
        self.assertGreaterEqual(len(FIXTURES), 12)

    def test_todas_rejeitadas(self):
        for f in FIXTURES:
            with self.subTest(fixture=f["id"]):
                self.assertTrue(
                    chk.validate(chk.apply_patch(CONTRACT, f["patch"])),
                    f"fixture aceita: {f['id']}")

    def test_ids_unicos(self):
        ids = [f["id"] for f in FIXTURES]
        self.assertEqual(len(ids), len(set(ids)))


class TestDoc(unittest.TestCase):
    def test_doc_menciona_matriz_e_travas(self):
        doc = (ROOT / "docs" / "swarm" / "w1-73-sens.md").read_text()
        for needle in ("NAO-FLASHABLE", "288", "240 applicable",
                       "selected_store=null", "authorizes=false",
                       "zero_is_neutral=false", "scp_restart",
                       "sensor_replace"):
            self.assertIn(needle, doc)


if __name__ == "__main__":
    unittest.main()
