"""Fail-closed tests for the MT6899 pinctrl skeleton lane.

Run: python3 -m unittest tests.test_pinctrl_mt6899 (from repo root)
or:  python3 tests/test_pinctrl_mt6899.py
"""
import pathlib
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
C = ROOT / "drivers/pinctrl/mediatek/pinctrl-mt6899.c"
H = ROOT / "drivers/pinctrl/mediatek/pinctrl-mt6899.h"
CHECK = ROOT / "scripts/check-pinctrl-mt6899.sh"


class PinctrlMt6899Test(unittest.TestCase):
    def test_checker_passes_on_real_files(self):
        r = subprocess.run(["sh", str(CHECK), str(ROOT)],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_checker_rejects_hardware_access(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            dst = root / "drivers/pinctrl/mediatek"
            dst.mkdir(parents=True)
            (dst / "pinctrl-mt6899.c").write_text(
                C.read_text() + "\nvoid x(void){ writel(1, 0); }\n")
            (dst / "pinctrl-mt6899.h").write_text(H.read_text())
            r = subprocess.run(["sh", str(CHECK), str(root)],
                               capture_output=True, text=True, timeout=30)
            self.assertNotEqual(r.returncode, 0)

    def test_checker_rejects_npins_drift(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            dst = root / "drivers/pinctrl/mediatek"
            dst.mkdir(parents=True)
            (dst / "pinctrl-mt6899.c").write_text(C.read_text())
            (dst / "pinctrl-mt6899.h").write_text(
                H.read_text().replace("235", "196"))
            r = subprocess.run(["sh", str(CHECK), str(root)],
                               capture_output=True, text=True, timeout=30)
            self.assertNotEqual(r.returncode, 0)

    def test_probe_refuses_and_no_okay_flip(self):
        src = C.read_text()
        self.assertIn("return -ENODEV", src)
        self.assertNotIn('status = "okay"', src)


if __name__ == "__main__":
    unittest.main()
