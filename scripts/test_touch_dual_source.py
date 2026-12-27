#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Focused tests for check_touch_dual_source.py (NAO-FLASHABLE, HW=0).

Base files come from the real tree: $RODIN_TOUCH_ROOT, else the
repo root (parent of scripts/), else the staging snapshot in
../tree.  Every mutant is built in a temp dir from those base
files; nothing in the tree is modified.  The proof fixtures are
synthetic -- they exercise the gate logic only and assert no
hardware measurement.
"""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_touch_dual_source as gate

FILES = gate.DTS_FILES + gate.CFG_FILES
GOODIX_DTSI, FOCAL_DTSI = gate.DTS_FILES[0], gate.DTS_FILES[1]
DISPLAY_CFG, GOODIX_CFG = gate.CFG_FILES[1], gate.CFG_FILES[2]


def base_root():
    for cand in (os.environ.get("RODIN_TOUCH_ROOT"),
                 Path(__file__).resolve().parent.parent,
                 Path(__file__).resolve().parent.parent / "tree"):
        if cand and all((Path(cand) / f).is_file() for f in FILES):
            return Path(cand)
    raise unittest.SkipTest("base tree files not found")


class DualSourceGate(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="touch-dual-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        src = base_root()
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src / rel, dst)

    def edit(self, rel, old, new):
        p = self.tmp / rel
        text = p.read_text()
        self.assertIn(old, text, f"anchor missing in {rel}")
        p.write_text(text.replace(old, new, 1))

    def append(self, rel, line):
        p = self.tmp / rel
        p.write_text(p.read_text() + line + "\n")

    def proof(self, **kw):
        data = {"source": "focaltech", "chip_id_measured": "synthetic",
                "irq_delta_60s": 3, "real_touch_observed": True,
                "deivison_ok": True}
        data.update(kw)
        p = self.tmp / "proof.json"
        p.write_text(json.dumps(data))
        return str(p)

    def enable_dt(self):
        # Last status assignment in include order is the focal fragment.
        self.edit(FOCAL_DTSI, 'status = "disabled";', 'status = "okay";')

    def test_base_passes(self):
        self.assertEqual(gate.check(self.tmp), [])

    def test_mutant_both_drivers_m_fails(self):
        self.edit(GOODIX_CFG, "# CONFIG_TOUCHSCREEN_GOODIX_GT9916R is not set",
                  "CONFIG_TOUCHSCREEN_GOODIX_GT9916R=m")
        self.assertTrue(gate.check(self.tmp))

    def test_mutant_both_drivers_y_fails(self):
        self.edit(GOODIX_CFG, "# CONFIG_TOUCHSCREEN_GOODIX_GT9916R is not set",
                  "CONFIG_TOUCHSCREEN_GOODIX_GT9916R=y")
        self.edit(DISPLAY_CFG, "CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m",
                  "CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=y")
        self.assertTrue(gate.check(self.tmp))

    def test_mutant_single_builtin_y_fails(self):
        self.edit(DISPLAY_CFG, "CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m",
                  "CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=y")
        self.assertTrue(gate.check(self.tmp))

    def test_mutant_dt_okay_without_proof_fails(self):
        self.enable_dt()
        self.assertTrue(gate.check(self.tmp))

    def test_mutant_proof_both_sources_fails(self):
        self.enable_dt()
        self.assertTrue(gate.check(self.tmp, self.proof(
            source=["goodix", "focaltech"])))

    def test_mutant_proof_storm_irq_fails(self):
        self.enable_dt()
        self.assertTrue(gate.check(self.tmp, self.proof(irq_delta_60s=135)))

    def test_mutant_proof_without_ok_fails(self):
        self.enable_dt()
        self.assertTrue(gate.check(self.tmp, self.proof(deivison_ok=False)))

    def test_proven_single_source_passes(self):
        self.enable_dt()
        self.assertEqual(gate.check(self.tmp, self.proof()), [])

    def test_mutant_vendor_compatible_fails(self):
        self.edit(GOODIX_DTSI, 'compatible = "xiaomi,touch-spi";',
                  'compatible = "focaltech,ft3683g", "xiaomi,touch-spi";')
        self.assertTrue(gate.check(self.tmp))

    def test_mutant_conflicting_config_fails(self):
        self.append(GOODIX_CFG, "# CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G is not set")
        self.assertTrue(gate.check(self.tmp))

    def test_missing_fragment_fails_closed(self):
        (self.tmp / FOCAL_DTSI).unlink()
        self.assertTrue(gate.check(self.tmp))


if __name__ == "__main__":
    unittest.main(verbosity=2)
