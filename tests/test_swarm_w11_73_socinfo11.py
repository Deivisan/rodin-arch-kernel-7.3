#!/usr/bin/env python3
"""Testes w11-73-socinfo11 (unittest, offline, NAO-FLASHABLE HW=0)."""
import copy, json, pathlib, subprocess, sys, unittest

LANE_DIR = (pathlib.Path(__file__).resolve().parents[1]
            / "lab/swarm/w11-73-socinfo11")
sys.path.insert(0, str(LANE_DIR))
import socinfo11_check as check
import socinfo11_model as m
import socinfo11_mutate as mutate

INV = json.loads((LANE_DIR / "inventory.json").read_text())
BASE = {k: v for k, v in INV.items() if k != "notes"}
FX = json.loads((LANE_DIR / "fixtures.json").read_text())["fixtures"]
MX = json.loads((LANE_DIR / "matrix.json").read_text())
BY = {f["id"]: f for f in FX}


def attr(d, name):
    return next(a for a in d["attributes"] if a["name"] == name)


class TestSocinfo11(unittest.TestCase):
    def test_01_base_ok_nao_flashable_hw0(self):
        self.assertEqual(m.validate_design(BASE), [])
        self.assertIs(BASE["flashable"], False)
        self.assertIs(BASE["authorizes"], False)
        self.assertIs(BASE["probe"], False)
        self.assertEqual(BASE["hw"], 0)
        self.assertEqual(BASE["status"], "disabled")

    def test_02_revision_e_soc_id_null(self):
        self.assertIsNone(BASE["revision"])
        self.assertIsNone(BASE["soc_id"])
        for n in ("revision", "soc_id"):
            self.assertIs(attr(BASE, n)["present"], False)
            self.assertIsNone(attr(BASE, n)["value"])

    def test_03_nenhum_atributo_presente_sem_gate(self):
        self.assertTrue(all(a["present"] is False for a in BASE["attributes"]))
        self.assertTrue(all(g["satisfied"] is False for g in BASE["enable_gates"]))
        self.assertEqual(len(BASE["enable_gates"]), 7)

    def test_04_fixtures_minimo_negativas_e_outcomes(self):
        neg = [f for f in FX if f["expected"] == "refused"]
        self.assertGreaterEqual(len(neg), 12)
        for f in FX:
            self.assertEqual(m.classify(f["design"]), f["expected"], f["id"])

    def test_05_serial_imei_uid_sempre_proibidos(self):
        for fid in ("neg_serial_number_presente", "neg_serial_root_only_0400",
                    "neg_imei_atributo", "neg_chip_uid_extra_vendor"):
            self.assertEqual(m.classify(BY[fid]["design"]), "refused", fid)

    def test_06_hash_e_fonte_de_serial_proibidos(self):
        for fid in ("neg_machine_hash_de_serial",
                    "neg_family_fonte_cmdline_serialno"):
            self.assertEqual(m.classify(BY[fid]["design"]), "refused", fid)

    def test_07_revision_soc_id_inventados_recusados(self):
        for fid in ("neg_revision_inventada", "neg_revision_presente_sem_gate",
                    "neg_revision_zero_int", "neg_soc_id_inventado",
                    "neg_soc_id_bool"):
            self.assertEqual(m.classify(BY[fid]["design"]), "refused", fid)

    def test_08_placeholder_vazio_sem_fonte_recusados(self):
        for fid in ("neg_family_sem_fonte", "neg_family_placeholder_unknown",
                    "neg_family_vazia", "neg_ausente_com_value"):
            self.assertEqual(m.classify(BY[fid]["design"]), "refused", fid)

    def test_09_modo_somente_leitura_0444(self):
        self.assertTrue(all(a["mode"] == 0o444 for a in BASE["attributes"]))
        for fid in ("neg_atributo_gravavel_0666", "neg_mode_string"):
            self.assertEqual(m.classify(BY[fid]["design"]), "refused", fid)

    def test_10_formato_valor_seguro(self):
        for fid in ("neg_value_newline_injection", "neg_value_longo"):
            self.assertEqual(m.classify(BY[fid]["design"]), "refused", fid)
        d = copy.deepcopy(BASE)
        attr(d, "machine").update(present=True, value=" rodin ",
                                  source="board_dt_model")
        self.assertTrue(m.validate_design(d))

    def test_11_tipos_estritos_bool_string_int(self):
        for fid in ("neg_authorizes_true", "neg_authorizes_string_false",
                    "neg_flashable_true", "neg_hw_bool", "neg_hw_positivo",
                    "neg_hw_negativo", "neg_present_string",
                    "neg_gate_satisfied_true"):
            self.assertEqual(m.classify(BY[fid]["design"]), "refused", fid)

    def test_12_duplicado_debugfs_path_vendor_recusados(self):
        for fid in ("neg_atributo_duplicado", "neg_debugfs_mirror",
                    "neg_sysfs_path_vendor"):
            self.assertEqual(m.classify(BY[fid]["design"]), "refused", fid)

    def test_13_matrix_privacidade(self):
        rows = {r["name"]: r for r in MX["rows"]}
        for n in ("serial_number", "imei", "chip_uid"):
            self.assertEqual(rows[n]["class"], "unique_identifier_forbidden")
            self.assertIsNone(rows[n]["value"])
            self.assertIsNone(rows[n]["mode"])
        for n in m.ATTRS:
            self.assertIs(rows[n]["present"], False)
            self.assertEqual(rows[n]["mode"], 0o444)

    def test_14_mutacoes_todas_recusadas(self):
        self.assertGreaterEqual(len(mutate.mutations()), 12)
        self.assertEqual(mutate.run(), 0)

    def test_15_checker_lane_ok_e_cli_rc0(self):
        errs, stats = check.run()
        self.assertEqual(errs, [])
        self.assertGreaterEqual(stats["negativas"], 12)
        r = subprocess.run([sys.executable, str(LANE_DIR / "socinfo11_check.py"),
                            "--json"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads(r.stdout)
        self.assertIs(out["ok"], True)
        self.assertIs(out["authorizes"], False)
        self.assertEqual(out["hw"], 0)

    def test_16_higiene_sem_identificador_real(self):
        errs = []
        for p in check.lane_files():
            self.assertNotEqual(p.suffix, ".pyc")
            m.hygiene(p.read_text(), errs, p.name)
        self.assertEqual(errs, [])

    def test_17_pass_desenho_nao_habilita_nada(self):
        # family com fonte = desenho bem-formado, mas enable segue bloqueado
        d = BY["pass_family_com_fonte_desenho"]["design"]
        self.assertEqual(m.classify(d), "pass")
        self.assertIs(d["authorizes"], False)
        self.assertEqual(d["status"], "disabled")
        self.assertTrue(all(g["satisfied"] is False for g in d["enable_gates"]))


if __name__ == "__main__":
    unittest.main()
