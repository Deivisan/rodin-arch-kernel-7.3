"""Testes da lane w12-73-ufs12 (desenho link/HBA, zero escrita).

NAO-FLASHABLE, HW=0. Nenhum teste abre dispositivo: so manifestos
sinteticos em papel, RPMB sem GPT e sem caminho de acesso.
"""
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w12-73-ufs12"
FIXTURES = LANE / "fixtures"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


_load("ufs12_matrix")
checker = _load("ufs12_checker")


def base():
    return json.loads((FIXTURES / "pass-01-base.json").read_text())


class TestW12Ufs12Design(unittest.TestCase):
    def assertFails(self, manifest):
        self.assertTrue(checker.validate(manifest),
                        "esperava FAIL fail-closed")

    def test_01_all_fixtures_verdict(self):
        files = sorted(FIXTURES.glob("*.json"))
        self.assertGreaterEqual(len(files), 36)
        for f in files:
            with self.subTest(fixture=f.name):
                errs = checker.validate(json.loads(f.read_text()))
                if f.name.startswith("pass-"):
                    self.assertEqual(errs, [])
                else:
                    self.assertTrue(errs)

    def test_02_cli_pass_fail_unreadable(self):
        cli = [sys.executable, str(LANE / "ufs12_checker.py")]
        ok = subprocess.run(cli + [str(FIXTURES / "pass-01-base.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(
            cli + [str(FIXTURES / "fail-05-rpmb-gpt.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1)
        with tempfile.TemporaryDirectory() as td:
            broken = Path(td) / "broken.json"
            broken.write_text("{nao-json")
            rc = subprocess.run(cli + [str(broken)],
                                capture_output=True, text=True)
            self.assertEqual(rc.returncode, 2)
            missing = subprocess.run(cli + [str(Path(td) / "x.json")],
                                     capture_output=True, text=True)
            self.assertEqual(missing.returncode, 2)

    def test_03_authorizes_must_be_exact_false(self):
        for key in ("flashable", "authorizes", "authorizes_flash",
                    "authorizes_write"):
            for value in (True, 0, "false", None):
                m = base(); m[key] = value
                with self.subTest(key=key, value=value):
                    self.assertFails(m)

    def test_04_hw_evidence_zero_exact(self):
        for value in (1, -1, False, 0.0, "0"):
            m = base(); m["hw_evidence"] = value
            with self.subTest(value=value):
                self.assertFails(m)

    def test_05_rpmb_without_gpt_or_access(self):
        mutations = [
            {"partition_table": "gpt"}, {"gpt_entries": 1},
            {"mounted": True}, {"block_device_exposed": True},
            {"access": "read_only"}, {"read_path": True},
            {"write_path": True}, {"contents_declared": True},
            {"key_material_declared": True}, {"present": False},
            {"isolated_from_boot_lus": False},
            {"gpt_entries": False}, {"mounted": 0},
        ]
        for mut in mutations:
            m = base(); m["rpmb_isolation"].update(mut)
            with self.subTest(mut=mut):
                self.assertFails(m)

    def test_06_link_target_within_hba_and_bandwidth_exact(self):
        m = base(); m["link_target"]["declared_total_mbps"] += 1
        self.assertFails(m)
        m = base(); m["link_target"]["rate"] = "A"
        m["hba"]["rate_series"] = ["B"]
        m["link_target"]["declared_total_mbps"] = 19968
        self.assertFails(m)
        m = base(); m["link_target"]["lanes"] = 2
        m["hba"]["max_lanes"] = 1
        self.assertFails(m)

    def test_07_symmetric_design_only(self):
        m = base(); m["link_target"]["rx_gear"] = 3
        self.assertFails(m)
        m = base(); m["link_target"]["symmetry"] = "asymmetric"
        self.assertFails(m)

    def test_08_queue_budget_needs_margin(self):
        m = base(); m["queues_design"]["reserved_cmd_slots"] = 0
        self.assertFails(m)
        m = base(); m["queues_design"]["planned_task_mgmt"] = 8
        self.assertFails(m)
        m = base(); m["queues_design"]["planned_outstanding_cmds"] = 0
        self.assertFails(m)
        m = base(); m["queues_design"]["planned_outstanding_cmds"] = -1
        self.assertFails(m)

    def test_09_phases_canonical_zero_write_no_hw(self):
        m = base(); m["phases"][3]["writes"] = 1
        self.assertFails(m)
        m = base(); m["phases"][3]["hw_access"] = 0  # 0 nao e false
        self.assertFails(m)
        m = base(); m["phases"][1]["depends_on"] = []
        self.assertFails(m)
        m = base(); m["phases"][5]["exit_gate"] = "ready_to_flash"
        self.assertFails(m)
        m = base(); m["phases"] = m["phases"] + [copy.deepcopy(m["phases"][0])]
        self.assertFails(m)

    def test_10_contingency_only_descends_and_stops(self):
        m = base()
        m["contingencies"]["fallback_ladder"] = [
            {"gear": 4, "lanes": 2, "rate": "B"}]
        self.assertFails(m)  # primeiro degrau nao desce do alvo
        m = base(); m["contingencies"]["fallback_ladder"] = []
        self.assertFails(m)
        m = base(); m["contingencies"]["on_link_error"] = "reset"
        self.assertFails(m)
        m = base(); m["contingencies"]["max_retries"] = -1
        self.assertFails(m)

    def test_11_power_design_zero_write_features_off(self):
        m = base(); m["power_design"]["write_booster"] = True
        self.assertFails(m)
        m = base(); m["power_design"]["crypto_keys_planned"] = 1
        self.assertFails(m)
        m = base(); m["power_design"]["auto_hibern8_timer_ms"] = 15
        self.assertFails(m)  # fora do passo de 10 ms
        m = base(); m["hba"]["supports_auto_hibern8"] = False
        self.assertFails(m)
        m = base(); m["power_design"]["mode"] = "slow"
        self.assertFails(m)

    def test_12_forbidden_keys_any_depth(self):
        for key in ("operations", "target", "path", "command",
                    "content", "rpmb_key", "serial", "partition_name"):
            m = base(); m["safeguards"][key] = "x"
            with self.subTest(key=key):
                self.assertFails(m)
        m = base(); m["phases"][0]["evidence_kind"] = "write"
        self.assertFails(m)

    def test_13_exact_keys_and_strict_types(self):
        m = base(); del m["rpmb_isolation"]
        self.assertFails(m)
        m = base(); m["extra"] = 1
        self.assertFails(m)
        m = base(); m["hba"]["nutrs"] = 32.0
        self.assertFails(m)
        m = base(); m["link_target"]["gear"] = True
        self.assertFails(m)
        self.assertFails([])
        self.assertFails(None)
        self.assertFails("w12-73-ufs12/v1")

    def test_14_provenance_and_identity(self):
        m = base(); m["source"] = "declared_design"
        self.assertFails(m)
        m = base(); m["kernel"] = "6.6"
        self.assertFails(m)
        m = base(); m["soc"] = "mt6897"
        self.assertFails(m)
        m = base(); m["hba"]["controller"] = "ufshcd-pci"
        self.assertFails(m)
        m = base(); m["hba"]["supports_rpmb"] = False
        self.assertFails(m)

    def test_15_safeguards_all_on(self):
        for key in ("zero_write", "no_gpt_on_rpmb", "no_query_channel",
                    "no_flash", "no_slot_switch", "no_reset",
                    "fail_closed"):
            m = base(); m["safeguards"][key] = False
            with self.subTest(key=key):
                self.assertFails(m)
        m = base()
        m["safeguards"]["gpt_action_on_general_lu"] = "none_observe_only"
        self.assertEqual(checker.validate(m), [])


if __name__ == "__main__":
    unittest.main()
