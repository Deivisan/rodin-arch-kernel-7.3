#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane 1871: foreign camera sensor must not escape fail-closed.

The camera checker only knew imx/ov/s5k/gc compatibles, so an
invented foreign sensor node (onnn,ar0521, aptina,mt9m114,
skhynix,hi846, himax,hm1055, st,vd55g0, samsung,sr030pc30) in a
board DTSI passed its board scan -- with status = "okay" or with
no status at all (enabled by default).  The checker also was
never called by scripts/ci/mini-build.sh or the workflow, so even
the config side it does catch (CONFIG_VIDEO_AR0521=y) had no CI
gate.  NAO-FLASHABLE, HW=0: no sensor may be described.
"""
import importlib.util
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-camera-disabled.py"

FOREIGN = [
    "onnn,ar0521", "aptina,mt9m114", "skhynix,hi846",
    "himax,hm1055", "st,vd55g0", "samsung,sr030pc30",
    "sony,imx708", "ovti,ov7251",
]
ALLOWED = [
    "mediatek,mt6899-sensorhub", "mediatek,mt6899-i2c",
    "mediatek,mt6899-spi", "xiaomi,rodin",
]


def load_checker():
    spec = importlib.util.spec_from_file_location("camchk", CHECKER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class ForeignSensorTest(unittest.TestCase):
    def test_foreign_compatibles_match(self):
        mod = load_checker()
        for compat in FOREIGN:
            line = f'compatible = "{compat}";'
            self.assertRegex(line, mod.SENSOR_COMPAT_RE, compat)
        for compat in ALLOWED:
            line = f'compatible = "{compat}";'
            self.assertNotRegex(line, mod.SENSOR_COMPAT_RE, compat)

    def test_checker_wired_in_mini_build(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn(
            'python3 "$ROOT/scripts/check-rodin-camera-'
            'disabled.py" "$ROOT"', mini)

    def test_mutation_foreign_node_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            for rel in ("arch/arm64/boot/dts/mediatek",
                        "arch/arm64/configs",
                        # backlog-2309 lane09: census de drivers exige
                        # o skeleton na fixture (ausente = fail-closed)
                        "drivers/media/platform/mediatek/"
                        "mt6899-rodin-camera"):
                shutil.copytree(ROOT / rel, root / rel)
            # integrador-1723: 2o skeleton camsys na fixture
            camsys = "drivers/media/platform/mediatek/rodin"
            (root / camsys).mkdir(parents=True)
            shutil.copy(ROOT / camsys / "rodin_camera.c",
                        root / camsys / "rodin_camera.c")
            # checker exige wiring mini-build/inject na raiz auditada
            (root / "scripts/ci").mkdir(parents=True)
            for rel in ("scripts/ci/mini-build.sh",
                        "scripts/ci/inject_mt6899_overlay.py"):
                shutil.copy(ROOT / rel, root / rel)
            clean = subprocess.run(
                [sys.executable, str(CHECKER), str(root)],
                capture_output=True, text=True)
            self.assertEqual(clean.returncode, 0, clean.stderr)
            board = (root / "arch/arm64/boot/dts/mediatek"
                     / "mt6899-i2c-spi.dtsi")
            orig = board.read_text()
            for node in (
                'ar0521@10 { compatible = "onnn,ar0521";'
                ' reg = <0x10>; status = "okay"; };\n',
                # No status: enabled by default, still a sensor.
                'mt9m114@48 { compatible = "aptina,mt9m114";'
                ' reg = <0x48>; };\n',
            ):
                board.write_text(orig + node)
                bad = subprocess.run(
                    [sys.executable, str(CHECKER), str(root)],
                    capture_output=True, text=True)
                self.assertEqual(bad.returncode, 2, node)
                self.assertIn("FAIL", bad.stderr)


if __name__ == "__main__":
    unittest.main()
