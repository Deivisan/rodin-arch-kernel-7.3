#!/usr/bin/env python3
"""Testes w7-73-bt7: identidade BD_ADDR/privacidade BT 7.3 (HW0)."""
import copy
import importlib.util
import json
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LANE = os.path.join(ROOT, "lab", "swarm", "w7-73-bt7")
spec = importlib.util.spec_from_file_location(
    "bt7_checker", os.path.join(LANE, "bt7_checker.py"))
bt7 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt7)


def load(name):
    with open(os.path.join(LANE, name), encoding="utf-8") as fh:
        return json.load(fh)


class Bt7Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.example = load("evidence.example.json")
        cls.fixtures = load("fixtures.json")["fixtures"]
        cls.matriz = load("matriz.json")

    def variant(self, fn):
        ev = copy.deepcopy(self.example)
        fn(ev)
        return bt7.check(ev)[0]

    def test_example_pass_nao_flashable(self):
        self.assertEqual(bt7.check(self.example)[0], "PASS")
        self.assertIs(self.example["flashable"], False)
        self.assertIs(self.example["authorizes"], False)

    def test_fixtures_all_and_negative_count(self):
        neg = [f for f in self.fixtures if f["expect"] == "BLOCK"]
        self.assertGreaterEqual(len(neg), 12)
        for fx in self.fixtures:
            self.assertEqual(bt7.check(fx["evidence"])[0], fx["expect"],
                             fx["name"])

    def test_generator_deterministic(self):
        before = {n: open(os.path.join(LANE, n), "rb").read()
                  for n in ("fixtures.json", "matriz.json",
                            "evidence.example.json")}
        subprocess.run([sys.executable,
                        os.path.join(LANE, "bt7_gen_fixtures.py")],
                       check=True, capture_output=True)
        for n, blob in before.items():
            self.assertEqual(open(os.path.join(LANE, n), "rb").read(), blob)

    def test_placeholder_defer_never_pass(self):
        def ph(ev):
            ev["bd_addr"].update(state="placeholder",
                                 value_token="BD_ADDR_PLACEHOLDER",
                                 address_type="unassigned",
                                 source="unprovisioned",
                                 persisted_across_reboot=False,
                                 unique_per_unit=False,
                                 collision_check_done=False)
            ev["bluez"].update(adapter_claimed_ready=False,
                               pairable_claimed=False,
                               bonding_persistence_claimed=False)
        self.assertEqual(self.variant(ph), "DEFER")

    def test_placeholder_with_bluez_claim_blocks(self):
        self.assertEqual(self.variant(lambda e: e["bd_addr"].update(
            state="placeholder", value_token="BD_ADDR_PLACEHOLDER",
            address_type="unassigned", source="unprovisioned",
            persisted_across_reboot=False, unique_per_unit=False)), "BLOCK")

    def test_rpa_requires_irk_and_rotation_bounds(self):
        for rot, irk, want in ((900, True, "PASS"), (59, True, "BLOCK"),
                               (3601, True, "BLOCK"), (900, False, "BLOCK"),
                               (True, True, "BLOCK")):
            got = self.variant(lambda e, r=rot, i=irk: (
                e["bd_addr"].update(address_type="resolvable_private"),
                e["privacy"].update(rpa_rotation_s=r,
                                    irk_present_redacted=i)))
            self.assertEqual(got, want, (rot, irk))

    def test_bonding_requires_persistence(self):
        self.assertEqual(self.variant(lambda e: e["bd_addr"].update(
            persisted_across_reboot=False)), "BLOCK")

    def test_reference_66_not_transferable(self):
        self.assertEqual(self.variant(lambda e: e["reference_66"].update(
            transferable_to_73=True)), "BLOCK")
        self.assertEqual(self.example["reference_66"]["bt_version"], "5.3")

    def test_hw0_claims_block(self):
        for field in ("hw_validated", "hci0_73_claimed", "bt53_on_73_claimed"):
            self.assertEqual(self.variant(
                lambda e, f=field: e["claims"].update({f: True})), "BLOCK")

    def test_strict_types(self):
        self.assertEqual(self.variant(lambda e: e["bd_addr"].update(
            unique_per_unit=1)), "BLOCK")
        self.assertEqual(self.variant(lambda e: e["bluez"].update(
            pairable_claimed="false")), "BLOCK")
        self.assertEqual(self.variant(lambda e: e.update(authorizes=0)),
                         "BLOCK")

    def test_leak_scan_dynamic(self):
        mac = ":".join(["aa"] * 6)
        ip = ".".join(["10", "0", "0", "1"])
        home = "/" + "home" + "/alguem/x"
        for bad in (mac, ip, home):
            self.assertEqual(self.variant(
                lambda e, b=bad: e["bd_addr"].update(value_token=b)),
                "BLOCK", bad)

    def test_age_bounds(self):
        for age, want in ((0, "PASS"), (86400, "PASS"), (86401, "BLOCK"),
                          (-1, "BLOCK"), (True, "BLOCK")):
            self.assertEqual(self.variant(
                lambda e, a=age: e["provenance"].update(age_s=a)), want, age)

    def test_block_beats_defer(self):
        def both(ev):
            ev["bd_addr"].update(collision_check_done=False)
            ev["safety"].update(radio_opened=True)
        self.assertEqual(self.variant(both), "BLOCK")

    def test_matriz_coherent(self):
        self.assertEqual(self.matriz["lane"], "w7-73-bt7")
        self.assertIs(self.matriz["authorizes"], False)
        self.assertEqual(self.matriz["hw_pct"], 0)
        total = sum(self.matriz["fixture_counts"].values())
        self.assertEqual(total, len(self.fixtures))

    def test_no_real_address_in_lane_files(self):
        import re
        mac = re.compile(r"(?i)\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b")
        for name in os.listdir(LANE):
            path = os.path.join(LANE, name)
            if not os.path.isfile(path):
                continue
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            self.assertIsNone(mac.search(text), name)

    def test_cli_exit_codes(self):
        cli = [sys.executable, os.path.join(LANE, "bt7_checker.py")]
        ok = subprocess.run(cli + [os.path.join(LANE,
                                                "evidence.example.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        fx = subprocess.run(cli + ["--fixtures",
                                   os.path.join(LANE, "fixtures.json")],
                            capture_output=True, text=True)
        self.assertEqual(fx.returncode, 0, fx.stdout)


if __name__ == "__main__":
    unittest.main()
