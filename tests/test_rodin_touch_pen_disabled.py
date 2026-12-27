# SPDX-License-Identifier: GPL-2.0
"""Mutants for check-rodin-touch-pen-disabled. NAO-FLASHABLE HW=0/190."""
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "chk", ROOT / "scripts/check-rodin-touch-pen-disabled.py")
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)

FILES = chk.BINDINGS + chk.DTSI + chk.DRIVERS + list(chk.CONFIG_OFF) + [
    "arch/arm64/configs/rodin-73-touch-dual.config"]


class TouchPenDisabled(unittest.TestCase):
    def tree(self):
        td = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, td)
        root = Path(td)
        for rel in FILES:
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / rel, dst)
        return root

    def mutate(self, rel, old, new):
        root = self.tree()
        p = root / rel
        t = p.read_text()
        self.assertIn(old, t, f"anchor missing in {rel}")
        p.write_text(t.replace(old, new, 1))
        return chk.check(root)

    def test_real_tree_passes(self):
        self.assertEqual([], chk.check(ROOT))

    def test_binding_pen_property_fails(self):
        errs = self.mutate(chk.BINDINGS[0], "  status:\n    const: disabled",
                           "  xiaomi,pen-support:\n    type: boolean\n"
                           "  status:\n    const: disabled")
        self.assertTrue(any("pen/stylus property" in e for e in errs), errs)

    def test_binding_opened_fails(self):
        errs = self.mutate(chk.BINDINGS[1], "unevaluatedProperties: false",
                           "unevaluatedProperties: true")
        self.assertTrue(any("closed" in e for e in errs), errs)

    def test_dts_pen_property_fails(self):
        errs = self.mutate(chk.DTSI[0], '\t\tstatus = "disabled";',
                           '\t\tgoodix,pen-support = <1>;\n\t\tstatus = "disabled";')
        self.assertTrue(any("pen/stylus described" in e for e in errs), errs)

    def test_dts_okay_fails(self):
        errs = self.mutate(chk.DTSI[1], 'status = "disabled";', 'status = "okay";')
        self.assertTrue(any("stay disabled" in e for e in errs), errs)

    def test_driver_pen_tool_fails(self):
        root = self.tree()
        p = root / chk.DRIVERS[0]
        p.write_text(p.read_text() + "\n\tinput_set_capability(dev, EV_KEY, BTN_TOOL_PEN);\n")
        self.assertTrue(any("pen tool" in e for e in chk.check(root)))

    def test_input_tablet_enabled_fails(self):
        errs = self.mutate("arch/arm64/configs/rodin_defconfig",
                           "# CONFIG_INPUT_TABLET is not set",
                           "CONFIG_INPUT_TABLET=y")
        self.assertTrue(any("INPUT_TABLET" in e for e in errs), errs)

    def test_hid_wacom_enabled_fails(self):
        errs = self.mutate("arch/arm64/configs/rodin_defconfig",
                           "# CONFIG_HID_WACOM is not set",
                           "CONFIG_HID_WACOM=m")
        self.assertTrue(any("HID_WACOM" in e for e in errs), errs)

    def test_touch_builtin_fails(self):
        errs = self.mutate("arch/arm64/configs/rodin-73-touch-dual.config",
                           "CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m",
                           "CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=y")
        self.assertTrue(any("=m" in e for e in errs), errs)


if __name__ == "__main__":
    unittest.main()
