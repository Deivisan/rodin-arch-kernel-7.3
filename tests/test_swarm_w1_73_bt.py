import copy, json, os, subprocess, sys, unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = os.path.join(ROOT, "lab", "swarm", "w1-73-bt")
sys.path.insert(0, LANE)
import check_w1_73_bt as ck  # noqa: E402
import gen_fixtures as gen  # noqa: E402


def load(name):
    with open(os.path.join(LANE, name), encoding="utf-8") as fh:
        return json.load(fh)


class TestW173Bt(unittest.TestCase):
    def test_01_example_pass_nao_flashable(self):
        out = ck.verdict_obj(load("evidence.example.json"))
        self.assertEqual(out["verdict"], "PASS")
        self.assertFalse(out["flashable"])
        self.assertFalse(out["authorizes"])
        self.assertFalse(out["executes"])
        self.assertEqual(out["hw_pct"], 0)

    def test_02_fixtures_ge12_e_todas_batem(self):
        fxs = load("fixtures.json")["fixtures"]
        self.assertGreaterEqual(len(fxs), 12)
        for fx in fxs:
            self.assertEqual(ck.check(fx["evidence"])[0], fx["expect"], fx["id"])
        kinds = {fx["expect"] for fx in fxs}
        self.assertEqual(kinds, {"PASS", "DEFER", "BLOCK"})

    def test_03_gerador_deterministico(self):
        self.assertEqual(load("evidence.example.json"), gen.BASE)
        self.assertEqual(len(load("fixtures.json")["fixtures"]),
                         len(gen.FIXTURES))
        self.assertEqual(load("matriz.json"), gen.MATRIZ)

    def test_04_matriz_gates_cenarios(self):
        m = load("matriz.json")
        self.assertEqual(sorted(m["gates"]), ck.GATES)
        self.assertGreaterEqual(len(m["scenarios"]), 8)
        self.assertFalse(m["flashable"])

    def test_05_chrdev_nao_e_hci(self):
        for k in ("bluez_claimed_ready", "hci0_claimed"):
            ev = copy.deepcopy(gen.BASE)
            ev["transport"][k] = True
            self.assertEqual(ck.check(ev), ("BLOCK", ["G2"]))

    def test_06_vhci_exige_desenho_e_config(self):
        ev = gen.vhci(**{"transport.bridge_design_reviewed": False})
        self.assertIn("G2", ck.check(ev)[1])
        ev = gen.vhci(**{"config.BT_HCIVHCI": "n"})
        self.assertIn("G2", ck.check(ev)[1])
        self.assertEqual(ck.check(gen.vhci())[0], "PASS")

    def test_07_hci_uart_sem_no_bloqueia(self):
        ev = gen.mut(["transport", "selected"], "hci_uart")
        self.assertEqual(ck.check(ev)[0], "BLOCK")
        ev["transport"]["uart_node_proven"] = True
        self.assertEqual(ck.check(ev)[0], "PASS")

    def test_08_dono_unico_sem_dual_open(self):
        self.assertEqual(ck.check(gen.mut(
            ["transport", "dual_open"], True))[0], "BLOCK")
        self.assertEqual(ck.check(gen.mut(
            ["transport", "exclusive_owner"], False))[0], "BLOCK")

    def test_09_defer_bms_l3_e_block_vence_defer(self):
        for k in ("bms_genuine", "l3_correlated", "recovery_usb",
                  "single_operator"):
            ev = gen.mut(["prerequisites", k], False)
            self.assertEqual(ck.check(ev), ("DEFER", ["G4"]), k)
        ev = gen.mut(["prerequisites", "bms_genuine"], False)
        ev["safety"]["radio_opened"] = True
        self.assertEqual(ck.check(ev)[0], "BLOCK")

    def test_10_inventario_pinado(self):
        self.assertIn("G4", ck.check(gen.mut(
            ["prerequisites", "emi_fw_version_pinned"], False))[1])
        self.assertIn("G4", ck.check(gen.mut(
            ["prerequisites", "bt_fw_cfg_bytes"], 998))[1])

    def test_11_tipos_estritos_fail_closed(self):
        for path, val in ((["authorizes"], "false"), (["executes"], 0),
                          (["flashable"], None),
                          (["vendor", "support_beif"], True),
                          (["claims", "placar_hw_pct"], False),
                          (["provenance", "age_s"], "3600")):
            self.assertEqual(ck.check(gen.mut(path, val))[0], "BLOCK", path)
        self.assertEqual(ck.check({})[0], "BLOCK")
        self.assertEqual(ck.check(None)[0], "BLOCK")
        self.assertEqual(ck.check("false")[0], "BLOCK")

    def test_12_claims_hw0(self):
        for path, val in ((["claims", "hw_validated"], True),
                          (["claims", "precal_as_hci"], True),
                          (["claims", "placar_hw_pct"], 1)):
            self.assertIn("G6", ck.check(gen.mut(path, val))[1])

    def test_13_fronteiras_idade(self):
        self.assertEqual(ck.check(gen.mut(["provenance", "age_s"], 86400))[0],
                         "PASS")
        self.assertEqual(ck.check(gen.mut(["provenance", "age_s"], 86401))[0],
                         "BLOCK")
        self.assertEqual(ck.check(gen.mut(["provenance", "age_s"], -1))[0],
                         "BLOCK")

    def test_14_sem_vazamento_nos_arquivos(self):
        # endereco montado em runtime, nunca literal na lane
        ev = copy.deepcopy(gen.BASE)
        ev["device"] = ":".join(["aa"] * 6)
        self.assertIn("G0", ck.check(ev)[1])
        for name in os.listdir(LANE):
            if name.endswith((".py", ".json", ".md")):
                with open(os.path.join(LANE, name), encoding="utf-8") as fh:
                    txt = fh.read()
                self.assertNotIn("/" + "home" + "/", txt, name)

    def test_15_cli_pass_defer_block_fixtures(self):
        def run(*args):
            return subprocess.run(
                [sys.executable, os.path.join(LANE, "check_w1_73_bt.py"),
                 *args], capture_output=True, text=True)
        r = run(os.path.join(LANE, "evidence.example.json"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('"authorizes": false', r.stdout)
        r = run("--fixtures", os.path.join(LANE, "fixtures.json"))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = run("--log")
        self.assertEqual(r.returncode, 2)
        self.assertIn('"executes": false', r.stdout)
        r = run(os.path.join(LANE, "nao-existe.json"))
        self.assertEqual(r.returncode, 2)

    def test_16_doc_marca_nao_flashable(self):
        with open(os.path.join(ROOT, "docs", "swarm", "w1-73-bt.md"),
                  encoding="utf-8") as fh:
            doc = fh.read()
        self.assertIn("NAO-FLASHABLE", doc)
        self.assertIn("w1-73-bt", doc)


if __name__ == "__main__":
    unittest.main()
