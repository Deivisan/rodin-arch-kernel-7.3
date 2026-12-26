"""Testes w12-73-modem12: CCIF UNBOUND, HS1 nunca alegado.

NAO-FLASHABLE, HW=0, authorizes=false. Offline/sintetico.
"""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w12-73-modem12"
sys.path.insert(0, str(LAB))
from modem12_checker import check  # noqa: E402

BASE = json.loads((LAB / "fixtures/pass_unbound.json").read_text())


def mut(fn):
    m = copy.deepcopy(BASE)
    fn(m)
    return m


class TestFixtures(unittest.TestCase):
    def test_all_fixtures_verdict(self):
        files = sorted((LAB / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(files), 16)
        for p in files:
            with self.subTest(p=p.name):
                errs = check(json.loads(p.read_text()))
                if p.name.startswith("pass_"):
                    self.assertEqual(errs, [], p.name)
                else:
                    self.assertTrue(errs, p.name)

    def test_base_passes(self):
        self.assertEqual(check(copy.deepcopy(BASE)), [])


class TestUnboundDesign(unittest.TestCase):
    def test_bound_fails(self):
        self.assertTrue(check(mut(lambda m: m["ccif"].update(binding_state="bound"))))

    def test_driver_match_fails(self):
        self.assertTrue(check(mut(lambda m: m["ccif"].update(driver_match="mtk_ccif"))))

    def test_probe_invoked_fails(self):
        self.assertTrue(check(mut(lambda m: m["ccif"].update(probe="invoked"))))

    def test_bind_performed_fails(self):
        self.assertTrue(check(mut(lambda m: m["ccif"].update(bind="performed"))))

    def test_unbind_claim_fails(self):
        # UNBOUND de desenho nao e "desligado depois": unbind nao se aplica.
        self.assertTrue(check(mut(lambda m: m["ccif"].update(unbind="performed"))))

    def test_channels_open_fails(self):
        for v in (1, -1, True, "0"):
            with self.subTest(v=v):
                self.assertTrue(check(mut(lambda m, v=v: m["ccif"].update(channels_open=v))))

    def test_resource_claims_fail(self):
        for k in ("irq_claimed", "dma_mapped", "shared_memory_mapped",
                  "clocks_enabled", "power_domain_on", "reset_released",
                  "md_boot_claimed", "ccci_nodes_created"):
            with self.subTest(k=k):
                self.assertTrue(check(mut(lambda m, k=k: m["ccif"].update({k: True}))))

    def test_resource_claim_int_zero_fails(self):
        # 0 nao e False exato.
        self.assertTrue(check(mut(lambda m: m["ccif"].update(irq_claimed=0))))


class TestHs1NeverClaimed(unittest.TestCase):
    def test_hs1_claimed_true_fails(self):
        self.assertTrue(check(mut(lambda m: m["ccif"].update(hs1_claimed=True))))

    def test_hs1_claimed_int_fails(self):
        self.assertTrue(check(mut(lambda m: m["ccif"].update(hs1_claimed=0))))

    def test_hs1_state_variants_fail(self):
        for v in ("hs1_complete", "complete", "done", "pending", "expected"):
            with self.subTest(v=v):
                self.assertTrue(check(mut(lambda m, v=v: m["ccif"].update(hs1_state=v))))

    def test_hs2_and_handshake_fail(self):
        self.assertTrue(check(mut(lambda m: m["ccif"].update(hs2_claimed=True))))
        self.assertTrue(check(mut(lambda m: m["ccif"].update(handshake="hs1_complete"))))
        self.assertTrue(check(mut(lambda m: m["ccif"].update(handshake="in_progress"))))

    def test_hs1_smuggled_in_fallback_fails(self):
        self.assertTrue(check(mut(lambda m: m["fallback"].update(on_unbound="hs1_done"))))

    def test_missing_hs1_invariant_fails(self):
        m = mut(lambda m: m.update(
            invariants=[x for x in m["invariants"] if x != "hs1_never_claimed"]))
        self.assertTrue(check(m))


class TestFailClosed(unittest.TestCase):
    def test_authorizes_variants_fail(self):
        for k in ("flashable", "authorizes_flash", "authorizes_write",
                  "authorizes_reset", "authorizes_power", "authorizes_bind"):
            for v in (True, 0, "false", None):
                with self.subTest(k=k, v=v):
                    self.assertTrue(check(mut(lambda m, k=k, v=v: m.update({k: v}))))

    def test_hw_must_be_int_zero(self):
        for v in (1, -1, False, "0", None):
            with self.subTest(v=v):
                self.assertTrue(check(mut(lambda m, v=v: m.update(hw=v))))

    def test_synthetic_and_target(self):
        self.assertTrue(check(mut(lambda m: m.update(synthetic=1))))
        self.assertTrue(check(mut(lambda m: m.update(kernel="6.6"))))
        self.assertTrue(check(mut(lambda m: m.update(soc="mt6897"))))
        self.assertTrue(check(mut(lambda m: m.update(schema="w12-73-modem12/v2"))))

    def test_unknown_and_missing_keys(self):
        self.assertTrue(check(mut(lambda m: m.update(extra=1))))
        self.assertTrue(check(mut(lambda m: m.pop("ccif"))))
        self.assertTrue(check(mut(lambda m: m["ccif"].pop("hs1_state"))))
        self.assertTrue(check(mut(lambda m: m["retention"].update(extra=1))))

    def test_forbidden_identity_keys_any_depth(self):
        for k in ("imei", "imsi", "iccid", "cell_id", "serial", "base64"):
            with self.subTest(k=k):
                self.assertTrue(check(mut(lambda m, k=k: m["nvram"].update({k: "x"}))))

    def test_nvram_sagrada(self):
        self.assertTrue(check(mut(lambda m: m["nvram"].update(mode="metadata_only"))))
        self.assertTrue(check(mut(lambda m: m["nvram"].update(sacred_write=True))))
        self.assertTrue(check(mut(lambda m: m["nvram"].update(contains_raw=True))))

    def test_invariants_dup_unknown_empty(self):
        self.assertTrue(check(mut(lambda m: m.update(invariants=[]))))
        self.assertTrue(check(mut(lambda m: m["invariants"].append("ccif_remains_unbound"))))
        self.assertTrue(check(mut(lambda m: m["invariants"].append("bind_when_ready"))))
        self.assertTrue(check(mut(lambda m: m.update(invariants="ccif_remains_unbound"))))

    def test_fallback_no_auto(self):
        for k in ("auto_bind", "auto_probe", "auto_reset"):
            with self.subTest(k=k):
                self.assertTrue(check(mut(lambda m, k=k: m["fallback"].update({k: True}))))
        self.assertTrue(check(mut(lambda m: m["fallback"].update(max_auto_attempts=1))))
        self.assertTrue(check(mut(lambda m: m["fallback"].update(max_auto_attempts=False))))
        self.assertTrue(check(mut(lambda m: m["fallback"].update(on_unbound="retry_bind"))))

    def test_retention_bounds(self):
        for v in (0, 91, True, "30"):
            with self.subTest(v=v):
                self.assertTrue(check(mut(lambda m, v=v: m["retention"].update(days=v))))
        self.assertTrue(check(mut(lambda m: m["retention"].update(include=["fallback"]))))
        self.assertTrue(check(mut(lambda m: m["retention"].update(include_raw=True))))
        self.assertTrue(check(mut(lambda m: m["retention"].update(export="raw"))))

    def test_proposal_id_synthetic_only(self):
        for v in ("real-serial-1", "synthetic-XYZ", "synthetic-0123abc", ""):
            with self.subTest(v=v):
                self.assertTrue(check(mut(lambda m, v=v: m.update(proposal_id=v))))

    def test_non_object_and_empty(self):
        for v in (None, [], "", 0, {}):
            with self.subTest(v=v):
                self.assertTrue(check(v))


class TestCli(unittest.TestCase):
    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(LAB / "modem12_checker.py"), *args],
            capture_output=True, text=True, timeout=30)

    def test_cli_pass_fail_unreadable(self):
        self.assertEqual(self.run_cli(str(LAB / "fixtures/pass_unbound.json")).returncode, 0)
        self.assertEqual(self.run_cli(str(LAB / "fixtures/fail_hs1_claimed.json")).returncode, 1)
        self.assertEqual(self.run_cli(str(LAB / "fixtures/fail_bound.json")).returncode, 1)
        self.assertEqual(self.run_cli("/nonexistent-w12.json").returncode, 2)
        self.assertEqual(self.run_cli().returncode, 2)


if __name__ == "__main__":
    unittest.main()
