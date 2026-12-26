#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Negatives for check-rodin-can-wireless-disabled.py (NAO-FLASHABLE)."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-can-wireless-disabled.py"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
SEED = "arch/arm64/configs/seed-off.config"


def run(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=30)


class CanWirelessFence(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for rel in (DEFCONFIG, SEED):
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text((ROOT / rel).read_text())
        frag = self.tmp / "arch/arm64/configs/rodin-73-connsys.config"
        frag.write_text("# CONFIG_CFG80211 is not set\n"
                        "# CONFIG_MAC80211 is not set\n"
                        "# CONFIG_BT is not set\n")

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        text = p.read_text()
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1))

    def test_real_tree_passes(self):
        self.assertEqual(run(ROOT).returncode, 0)

    def test_fixture_passes(self):
        self.assertEqual(run(self.tmp).returncode, 0)

    def test_can_reenabled_fails(self):
        self.mutate(DEFCONFIG, "# CONFIG_CAN is not set", "CONFIG_CAN=m")
        self.assertNotEqual(run(self.tmp).returncode, 0)

    def test_foreign_can_driver_in_fragment_fails(self):
        frag = self.tmp / "arch/arm64/configs/rodin-73-connsys.config"
        frag.write_text(frag.read_text() + "CONFIG_CAN_FLEXCAN=m\n")
        self.assertNotEqual(run(self.tmp).returncode, 0)

    def test_rfkill_gpio_reenabled_fails(self):
        self.mutate(SEED, "# CONFIG_RFKILL_GPIO is not set",
                    "CONFIG_RFKILL_GPIO=m")
        self.assertNotEqual(run(self.tmp).returncode, 0)

    def test_pin_removed_fails(self):
        self.mutate(DEFCONFIG, "# CONFIG_PHY_CAN_TRANSCEIVER is not set\n",
                    "")
        self.assertNotEqual(run(self.tmp).returncode, 0)

    def test_duplicate_symbol_fails(self):
        p = self.tmp / DEFCONFIG
        p.write_text(p.read_text() + "# CONFIG_CAN is not set\n")
        self.assertNotEqual(run(self.tmp).returncode, 0)

    def test_bt_leaf_flip_fails(self):
        frag = self.tmp / "arch/arm64/configs/rodin-73-connsys.config"
        frag.write_text(frag.read_text() + "CONFIG_BT_HCIUART=m\n")
        self.assertNotEqual(run(self.tmp).returncode, 0)


if __name__ == "__main__":
    unittest.main()
