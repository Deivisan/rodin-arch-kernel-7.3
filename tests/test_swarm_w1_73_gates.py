"""Testes do checker de gates G0-G5 (w1-73-gates), fail-closed.

NAO-FLASHABLE: nenhum teste flasheia/reboota/toca UFS; so valida manifesto
em memoria e via CLI em arquivo temporario.
"""
import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "lab/swarm/w1-73-gates/check_gates.py"
_spec = importlib.util.spec_from_file_location("w1_73_gates_check", CHECKER)
mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mod)


def _sha(seed: str) -> str:
    return hashlib.sha256(seed.encode()).hexdigest()


def valid_manifest() -> dict:
    commit = hashlib.sha1(b"w1-73-gates-fixture").hexdigest()
    stamps = {f"G{i}": f"2026-12-26T0{i}:00:00-03:00" for i in range(6)}
    gates = {
        "G0": {"commit_sha": commit, "tree_clean": True,
               "source_tree": "rodin-arch-kernel-7.3",
               "artifact_sha256": _sha("artifact")},
        "G1": {"dtc_rc": 0, "checkpatch_rc": 0, "py_compile_rc": 0,
               "unit_tests_passed": 24, "unit_tests_failed": 0},
        "G2": {"build_rc": 0, "compiler": "clang 18.1.0",
               "config_sha256": _sha("config"), "objects_built": 7,
               "warnings": 0},
        "G3": {"qemu_rc": 0, "elapsed_s": 12.5,
               "milestones": list(mod.REQUIRED_MILESTONES),
               "panic_count": 0},
        "G4": {"dtb_sha256": _sha("dtb"),
               "compatible": ["xiaomi,rodin", "mediatek,mt6899"],
               "subsystems_total": 21, "subsystems_passed": 21,
               "reserved_memory_checked": True},
        "G5": {"approver": "Deivison", "approval_ref": "revisao-2026-12-26",
               "scope": "review-only",
               "rollback_plan_sha256": _sha("rollback"),
               "battery_percent": 87, "backup_verified": True},
    }
    for gid, gate in gates.items():
        gate.update(status="PASS", checked_at=stamps[gid],
                    evidence_sha256=_sha(f"evidence-{gid}"))
    return {"marker": "NAO-FLASHABLE", "flashable": False,
            "lane": "w1-73-gates", "kernel_version": "7.3.0",
            "commit_sha": commit, "gates": gates}


class GatesTest(unittest.TestCase):
    def setUp(self):
        self.m = valid_manifest()

    def assertFails(self, mutate):
        m = copy.deepcopy(self.m)
        mutate(m)
        with self.assertRaises(mod.CheckFail):
            mod.validate_manifest(m)

    # --- caminho feliz -------------------------------------------------
    def test_valid_manifest_passes_nao_flashable(self):
        r = mod.validate_manifest(self.m)
        self.assertEqual(r["verdict"], "PASS-NAO-FLASHABLE")
        self.assertIs(r["flashable"], False)
        self.assertEqual(set(r["gates"].values()), {"PASS"})

    def test_kernel_version_variants(self):
        for v in ("7.3", "7.3.12", "7.3.0-rodin1"):
            m = copy.deepcopy(self.m); m["kernel_version"] = v
            self.assertEqual(mod.validate_manifest(m)["kernel_version"], v)

    # --- topo / fail-closed generico -----------------------------------
    def test_flashable_true_string_zero_rejected(self):
        for bad in (True, "false", 0, "NAO-FLASHABLE", None):
            self.assertFails(lambda m, b=bad: m.update(flashable=b))

    def test_marker_and_lane_exact(self):
        self.assertFails(lambda m: m.update(marker="FLASHABLE"))
        self.assertFails(lambda m: m.update(lane="w1-73-qemu"))
        self.assertFails(lambda m: m.update(marker=""))

    def test_kernel_66_rejected(self):
        self.assertFails(lambda m: m.update(kernel_version="6.6.166"))
        self.assertFails(lambda m: m.update(kernel_version=7.3))

    def test_commit_malformed_uppercase_placeholder(self):
        for bad in ("abc123", "A" * 40, "0" * 40, "", 123, None):
            self.assertFails(lambda m, b=bad: m.update(commit_sha=b))

    def test_unknown_and_missing_top_keys(self):
        self.assertFails(lambda m: m.update(extra=1))
        self.assertFails(lambda m: m.pop("gates"))

    def test_non_dict_manifest(self):
        for bad in (None, [], "PASS", 0, True):
            with self.assertRaises(mod.CheckFail):
                mod.validate_manifest(bad)

    def test_forbidden_token_anywhere(self):
        self.assertFails(
            lambda m: m["gates"]["G2"].update(compiler="fastboot-clang"))
        self.assertFails(
            lambda m: m["gates"]["G5"].update(approval_ref="boot.img ok"))

    # --- estrutura dos gates -------------------------------------------
    def test_missing_and_extra_gate(self):
        self.assertFails(lambda m: m["gates"].pop("G3"))
        self.assertFails(lambda m: m["gates"].update(G6=dict(m["gates"]["G5"])))

    def test_status_must_be_pass_exact(self):
        for bad in ("pass", "FAIL", True, 1, "", None):
            self.assertFails(
                lambda m, b=bad: m["gates"]["G1"].update(status=b))

    def test_gate_unknown_and_missing_field(self):
        self.assertFails(lambda m: m["gates"]["G0"].update(extra=1))
        self.assertFails(lambda m: m["gates"]["G0"].pop("artifact_sha256"))

    def test_evidence_sha_malformed_or_placeholder(self):
        for bad in ("xyz", "0" * 64, "AB" * 32, "", None):
            self.assertFails(
                lambda m, b=bad: m["gates"]["G4"].update(evidence_sha256=b))

    def test_timestamps_sequential_and_tz_aware(self):
        self.assertFails(lambda m: m["gates"]["G3"].update(
            checked_at="2026-12-26T01:00:00-03:00"))  # antes do G2
        self.assertFails(lambda m: m["gates"]["G0"].update(
            checked_at="2026-12-26T00:00:00"))  # sem timezone
        self.assertFails(lambda m: m["gates"]["G0"].update(checked_at="ontem"))

    # --- G0 -------------------------------------------------------------
    def test_g0_commit_mismatch_dirty_wrong_tree(self):
        other = hashlib.sha1(b"outro").hexdigest()
        self.assertFails(lambda m: m["gates"]["G0"].update(commit_sha=other))
        for bad in (False, "true", 1):
            self.assertFails(
                lambda m, b=bad: m["gates"]["G0"].update(tree_clean=b))
        self.assertFails(lambda m: m["gates"]["G0"].update(
            source_tree="arch-linux-rodin"))

    # --- G1 -------------------------------------------------------------
    def test_g1_rc_nonzero_bool_string(self):
        for field in ("dtc_rc", "checkpatch_rc", "py_compile_rc"):
            for bad in (1, -1, False, "0", None):
                self.assertFails(
                    lambda m, f=field, b=bad: m["gates"]["G1"].update({f: b}))

    def test_g1_unit_tests_floor_and_failures(self):
        self.assertFails(lambda m: m["gates"]["G1"].update(unit_tests_passed=11))
        self.assertFails(lambda m: m["gates"]["G1"].update(unit_tests_failed=1))
        self.assertFails(lambda m: m["gates"]["G1"].update(unit_tests_passed=True))

    # --- G2 -------------------------------------------------------------
    def test_g2_build_objects_warnings_compiler(self):
        self.assertFails(lambda m: m["gates"]["G2"].update(build_rc=2))
        self.assertFails(lambda m: m["gates"]["G2"].update(objects_built=0))
        self.assertFails(lambda m: m["gates"]["G2"].update(objects_built=-3))
        self.assertFails(lambda m: m["gates"]["G2"].update(warnings=1))
        self.assertFails(lambda m: m["gates"]["G2"].update(compiler="  "))

    # --- G3 -------------------------------------------------------------
    def test_g3_elapsed_bounds_and_types(self):
        for bad in (0, -1, 60.1, 3600, True, "12", float("nan"), float("inf")):
            self.assertFails(
                lambda m, b=bad: m["gates"]["G3"].update(elapsed_s=b))
        m = copy.deepcopy(self.m); m["gates"]["G3"]["elapsed_s"] = 60
        mod.validate_manifest(m)  # teto exato passa

    def test_g3_milestones_order_and_panic(self):
        rev = list(reversed(mod.REQUIRED_MILESTONES))
        self.assertFails(lambda m: m["gates"]["G3"].update(milestones=rev))
        self.assertFails(lambda m: m["gates"]["G3"].update(
            milestones=list(mod.REQUIRED_MILESTONES)[:-1]))
        self.assertFails(lambda m: m["gates"]["G3"].update(panic_count=1))
        self.assertFails(lambda m: m["gates"]["G3"].update(qemu_rc=-9))

    # --- G4 -------------------------------------------------------------
    def test_g4_compatible_and_matrix(self):
        self.assertFails(lambda m: m["gates"]["G4"].update(
            compatible=["mediatek,mt6899"]))  # sem xiaomi,rodin
        self.assertFails(lambda m: m["gates"]["G4"].update(compatible=[]))
        self.assertFails(lambda m: m["gates"]["G4"].update(
            subsystems_passed=20))  # 20/21 reprova
        self.assertFails(lambda m: m["gates"]["G4"].update(
            subsystems_total=0, subsystems_passed=0))
        self.assertFails(lambda m: m["gates"]["G4"].update(
            reserved_memory_checked="true"))

    # --- G5 -------------------------------------------------------------
    def test_g5_approver_scope_battery_backup(self):
        self.assertFails(lambda m: m["gates"]["G5"].update(approver="grok bot"))
        self.assertFails(lambda m: m["gates"]["G5"].update(scope="flash"))
        self.assertFails(lambda m: m["gates"]["G5"].update(approval_ref=""))
        for bad in (49, 101, -1, True, "87"):
            self.assertFails(
                lambda m, b=bad: m["gates"]["G5"].update(battery_percent=b))
        self.assertFails(lambda m: m["gates"]["G5"].update(
            backup_verified=False))

    # --- CLI / arquivo ---------------------------------------------------
    def _cli(self, *args):
        return subprocess.run([sys.executable, str(CHECKER), *args],
                              capture_output=True, text=True, timeout=30)

    def test_cli_pass_and_fail_exit_codes(self):
        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / "manifest.json"
            good.write_text(json.dumps(self.m), encoding="utf-8")
            r = self._cli("check", "--manifest", str(good))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("PASS-NAO-FLASHABLE", r.stdout)
            bad_m = copy.deepcopy(self.m)
            bad_m["gates"]["G5"]["battery_percent"] = 10
            bad = Path(td) / "bad.json"
            bad.write_text(json.dumps(bad_m), encoding="utf-8")
            r = self._cli("check", "--manifest", str(bad))
            self.assertEqual(r.returncode, 2)
            self.assertIn("FAIL NAO-FLASHABLE", r.stderr)

    def test_cli_missing_and_invalid_json(self):
        with tempfile.TemporaryDirectory() as td:
            r = self._cli("check", "--manifest", str(Path(td) / "nada.json"))
            self.assertEqual(r.returncode, 2)
            junk = Path(td) / "junk.json"
            junk.write_text("{nao-json", encoding="utf-8")
            self.assertEqual(
                self._cli("check", "--manifest", str(junk)).returncode, 2)
            arr = Path(td) / "arr.json"
            arr.write_text("[]", encoding="utf-8")
            self.assertEqual(
                self._cli("check", "--manifest", str(arr)).returncode, 2)

    def test_cli_gates_listing(self):
        r = self._cli("gates")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = json.loads(r.stdout)
        self.assertEqual(list(data["gates"]), list(mod.GATE_IDS))
        self.assertEqual(data["verdict_on_pass"], "PASS-NAO-FLASHABLE")

    def test_example_manifest_fails_closed(self):
        example = ROOT / "lab/swarm/w1-73-gates/manifest.example.json"
        r = self._cli("check", "--manifest", str(example))
        self.assertEqual(r.returncode, 2)  # placeholder nunca passa


if __name__ == "__main__":
    unittest.main()
