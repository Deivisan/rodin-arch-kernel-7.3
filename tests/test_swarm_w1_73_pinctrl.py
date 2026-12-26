"""Gate w1-73-pinctrl: estados pinctrl x config eletrica (offline, HW0).

NAO-FLASHABLE, authorizes=false. PASS = forma apenas, nao autoriza
flash/reboot/UFS/DL0/escrita no rodin; PR #44 intocado.
"""
import collections
import copy
import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w1-73-pinctrl"
_spec = importlib.util.spec_from_file_location(
    "check_pinctrl_w1", LANE / "check_pinctrl.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)
MATRIX = json.loads((LANE / "matrix.json").read_text())
FIXTURES = json.loads((LANE / "fixtures.json").read_text())["fixtures"]
DOC = (ROOT / "docs" / "swarm" / "w1-73-pinctrl.md").read_text()


class TestPinctrlW1(unittest.TestCase):
    def test_forma_e_travas(self):
        self.assertEqual(checker.validate(MATRIX), [])
        self.assertIs(MATRIX["authorizes"], False)
        self.assertIs(MATRIX["flashable"], False)
        self.assertIs(MATRIX["hw_authorized"], False)
        self.assertEqual(MATRIX["eint_wakeup"], "forbidden-unproven")
        self.assertIn("w36-73-pinctrl8", MATRIX["predecessor"])

    def test_contagens(self):
        c = MATRIX["counts"]
        self.assertEqual(c["cube_config_cells"], 22 * 8 * 4)
        self.assertEqual(c["cube_transition_cells"], 22 * 4 * 4)
        self.assertEqual(c["new_cells"], 704 + 352)
        self.assertEqual(c["total_accounted_cells"], 7631 + 1056)
        self.assertEqual(c["allowed_cells"], 0)

    def test_histograma_config(self):
        hist = collections.Counter(
            v for st in MATRIX["cube_config"].values()
            for prop in st.values() for v in prop.values())
        self.assertEqual(hist, {"FORBIDDEN-CONFLICT": 160,
                                "BLOQUEADO": 51, "NAO-RODADO": 493})

    def test_histograma_transicao(self):
        hist = collections.Counter(
            v for frm in MATRIX["cube_transition"].values()
            for to in frm.values() for v in to.values())
        self.assertEqual(hist, {"FORBIDDEN-CONFLICT": 80,
                                "FORBIDDEN-SLEEP-UNPROVEN": 102,
                                "BLOQUEADO": 170})

    def test_spot_config(self):
        cube = MATRIX["cube_config"]
        self.assertEqual(cube["default"]["function-select"]["41"],
                         "BLOQUEADO")
        self.assertEqual(cube["default"]["bias-pull-up"]["41"],
                         "NAO-RODADO")
        self.assertEqual(cube["sleep"]["function-select"]["41"],
                         "NAO-RODADO")
        # ocupado domina eletrica e estado
        self.assertEqual(cube["sleep"]["drive-strength"]["9"],
                         "FORBIDDEN-CONFLICT")
        self.assertEqual(cube["default"]["output-value"]["253"],
                         "FORBIDDEN-CONFLICT")

    def test_spot_transicao(self):
        tc = MATRIX["cube_transition"]
        self.assertEqual(tc["default"]["sleep"]["41"],
                         "FORBIDDEN-SLEEP-UNPROVEN")
        self.assertEqual(tc["sleep"]["default"]["41"],
                         "FORBIDDEN-SLEEP-UNPROVEN")
        self.assertEqual(tc["sleep"]["sleep"]["41"], "BLOQUEADO")
        self.assertEqual(tc["init"]["default"]["41"], "BLOQUEADO")
        self.assertEqual(tc["default"]["idle"]["134"],
                         "FORBIDDEN-CONFLICT")

    def test_estados_e_config_null(self):
        for d in MATRIX["demand"]:
            self.assertEqual(d["states_defined"], [])
            for k in checker.DEMAND_NULL:
                self.assertIsNone(d[k], f"{d['id']}.{k}")
        for r in MATRIX["rows"]:
            self.assertEqual(r["states_defined"], [])
            for k in checker.ROW_NULL:
                self.assertIsNone(r[k], f"pin{r['pin']}.{k}")

    def test_gates_fechados_g11_g12(self):
        self.assertEqual(set(MATRIX["gates"]), checker.GATES)
        self.assertTrue(all(v in checker.CLOSED
                            for v in MATRIX["gates"].values()))
        self.assertEqual(
            MATRIX["gates"]["G11_estados_transicoes_pinctrl"], "BLOQUEADO")
        self.assertEqual(MATRIX["gates"]["G12_config_eletrica"],
                         "NAO-RODADO")

    def test_fixtures(self):
        self.assertGreaterEqual(len(FIXTURES), 12)
        results = checker.run_fixtures(MATRIX, FIXTURES)
        bad = [r for r in results if not r[3]]
        self.assertEqual(bad, [], f"fixtures mismatch: {bad}")

    def test_mutacoes_diretas(self):
        for path, value in [
                ("cube.default.function-select.41", "PASS"),
                ("tcube.default.sleep.41", "okay"),
                ("demand.uart0.pinctrl_names", ["default"]),
                ("rows.41.bias", "pull-down"),
                ("rows.41.drive_ma", 4),
                ("top.authorizes", "false"),
                ("counts.allowed_cells", True)]:
            m = checker.mutate(copy.deepcopy(MATRIX), path, value)
            self.assertTrue(checker.validate(m), path)

    def test_doc(self):
        for needle in ("NAO-FLASHABLE", "HW0", "authorizes=false",
                       "704", "352", "1.056", "8.687",
                       "FORBIDDEN-CONFLICT", "FORBIDDEN-SLEEP-UNPROVEN",
                       "G11", "G12", "PR #44", "mux alt = null",
                       "forbidden-unproven"):
            self.assertIn(needle, DOC)

    def test_owns_existem(self):
        for name in ("matrix.json", "fixtures.json", "check_pinctrl.py",
                     "gen_matrix.py", "README.md"):
            self.assertTrue((LANE / name).is_file(), name)


if __name__ == "__main__":
    unittest.main()
