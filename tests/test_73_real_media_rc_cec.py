#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane1813 media rc/cec: positivo na arvore real + negativos."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECK = ROOT / "scripts/check-rodin-media-rc-cec-disabled.py"
KEEP = ["arch/arm64/configs/rodin_defconfig",
        "arch/arm64/configs/rodin-73-media-rc-cec.config",
        "arch/arm64/configs/rodin-73-camera.config",
        "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
        "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"]


def run(root):
    return subprocess.run([sys.executable, "-B", str(CHECK), "--root", str(root)],
                          capture_output=True, text=True, timeout=30).returncode


class MediaRcCec(unittest.TestCase):
    def clone(self):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="l1813-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        for rel in KEEP:
            dst = tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)
        return tmp

    def mutate(self, tmp, rel, old, new):
        p = tmp / rel
        text = p.read_text()
        self.assertIn(old, text)
        p.write_text(text.replace(old, new, 1))

    def test_real_tree_pass(self):
        self.assertEqual(run(ROOT), 0)

    def test_rc_core_on_fails(self):
        tmp = self.clone()
        self.mutate(tmp, KEEP[0], "# CONFIG_RC_CORE is not set", "CONFIG_RC_CORE=y")
        self.assertEqual(run(tmp), 2)

    def test_cec_select_in_other_fragment_fails(self):
        tmp = self.clone()
        with open(tmp / KEEP[2], "a") as f:
            f.write("CONFIG_CEC_NOTIFIER=y\n")
        self.assertEqual(run(tmp), 2)

    def test_off_removed_fails(self):
        tmp = self.clone()
        self.mutate(tmp, KEEP[1], "# CONFIG_LIRC is not set\n", "")
        self.assertEqual(run(tmp), 2)

    def test_off_duplicated_fails(self):
        tmp = self.clone()
        self.mutate(tmp, KEEP[0], "# CONFIG_IR_GPIO_CIR is not set\n",
                    "# CONFIG_IR_GPIO_CIR is not set\n# CONFIG_IR_GPIO_CIR is not set\n")
        self.assertEqual(run(tmp), 2)

    def test_cec_node_in_dts_fails(self):
        tmp = self.clone()
        with open(tmp / KEEP[3], "a") as f:
            f.write('\ncec: cec@0 { compatible = "hdmi-cec"; };\n')
        self.assertEqual(run(tmp), 2)

    def test_missing_fragment_fails(self):
        tmp = self.clone()
        (tmp / KEEP[1]).unlink()
        self.assertEqual(run(tmp), 2)


if __name__ == "__main__":
    unittest.main()
