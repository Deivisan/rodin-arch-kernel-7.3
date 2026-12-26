#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane1863: infra vcodec/mem2mem estrangeira fail-closed.

VIDEOBUF2_* nao casa VIDEO_ e V4L2_* nao casa V4L_: sem pin
explicito e sem HARD_OFF/FAMILY, =y passava no checker de camera
(que o mini-build nem chamava). NAO-FLASHABLE, HW=0.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
ESCAPE = """VIDEOBUF2_CORE VIDEOBUF2_V4L2 VIDEOBUF2_MEMOPS
VIDEOBUF2_DMA_SG VIDEOBUF2_DMA_CONTIG VIDEOBUF2_VMALLOC
V4L2_MEM2MEM_DEV V4L2_FWNODE V4L2_ASYNC USB_G_WEBCAM""".split()


def load_checker():
    path = ROOT / "scripts/check-rodin-camera-disabled.py"
    spec = importlib.util.spec_from_file_location("camchk", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class VcodecExtTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chk = load_checker()

    def test_escape_symbols_hard_off_and_family(self):
        for sym in ESCAPE:
            self.assertIn(sym, self.chk.HARD_OFF, sym)
            self.assertIn(sym, self.chk.EXPLICIT_OFF, sym)
            self.assertTrue(self.chk.FAMILY_RE.match(sym), sym)

    def test_mutation_enabled_fails(self):
        for sym in ESCAPE:
            for val in ("y", "m"):
                errors = []
                self.chk.check_cfg(f"CONFIG_{sym}={val}\n",
                                   "mut", errors)
                self.assertTrue(errors, f"{sym}={val} passou")

    def test_explicit_pins_exactly_once(self):
        for rel in ("arch/arm64/configs/rodin_defconfig",
                    "arch/arm64/configs/seed-off.config",
                    "arch/arm64/configs/rodin-73-camera.config"):
            lines = (ROOT / rel).read_text().splitlines()
            for sym in ESCAPE:
                pin = f"# CONFIG_{sym} is not set"
                self.assertEqual(lines.count(pin), 1, f"{rel} {pin}")
                self.assertFalse(
                    any(line.startswith(f"CONFIG_{sym}=")
                        for line in lines), f"{rel} {sym} ligado")

    def test_mini_build_calls_checker_once(self):
        text = (ROOT / "scripts/ci/mini-build.sh").read_text()
        call = ('python3 "$ROOT/scripts/'
                'check-rodin-camera-disabled.py" "$ROOT"')
        self.assertEqual(text.count(call), 1)


if __name__ == "__main__":
    unittest.main()
