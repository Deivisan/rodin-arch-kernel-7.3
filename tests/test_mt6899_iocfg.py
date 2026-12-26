"""Fail-closed tests for the MT6899 pin -> IOCFG window map.

Runs the checker on a scratch copy of the four real files and
mutates one fact at a time; every mutation must be rejected.
Set MT6899_VENDOR_PINCTRL to a vendor pinctrl-mt6899.c copy to
also prove the table is vendor verbatim (staging does this).
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
FILES = [
    "drivers/pinctrl/mediatek/pinctrl-mt6899-iocfg.h",
    "drivers/pinctrl/mediatek/pinctrl-mt6899.h",
    "drivers/pinctrl/mediatek/pinctrl-mt6899.c",
    "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
    "scripts/check-mt6899-iocfg.py",
]


class TestMt6899Iocfg(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / rel, dst)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_checker(self, vendor=None):
        cmd = [sys.executable,
               str(self.tmp / "scripts/check-mt6899-iocfg.py"),
               "--root", str(self.tmp)]
        if vendor:
            cmd += ["--vendor", vendor]
        return subprocess.run(cmd, capture_output=True, text=True)

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        s = p.read_text()
        self.assertIn(old, s)
        p.write_text(s.replace(old, new, 1))

    def test_real_tree_passes(self):
        r = self.run_checker()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("235 pins", r.stdout)

    def test_vendor_verbatim_when_available(self):
        vendor = os.environ.get("MT6899_VENDOR_PINCTRL")
        if not vendor:
            self.skipTest("MT6899_VENDOR_PINCTRL not set")
        r = self.run_checker(vendor)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("vendor-verbatim", r.stdout)

    def test_pin_window_flip_rejected(self):
        # Pin 0: window 14 -> 13 keeps range valid, breaks counts.
        self.mutate(FILES[0], "\t14, 14, 14, 14,", "\t13, 14, 14, 14,")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_gpio_window_zero_rejected(self):
        self.mutate(FILES[0], "\t14, 14, 14, 14,", "\t 0, 14, 14, 14,")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_window_past_last_rejected(self):
        self.mutate(FILES[0], "\t14, 14, 14, 14,", "\t16, 14, 14, 14,")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_truncated_table_rejected(self):
        self.mutate(FILES[0], "\t15, 15, 10,  9,  9,", "\t15, 15, 10,  9,")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_count_drift_rejected(self):
        self.mutate(FILES[0], "26, 18, 17,", "25, 18, 17,")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_base_addr_drift_rejected(self):
        self.mutate(FILES[1], '"iocfg_tm2",\t0x11f60000',
                    '"iocfg_tm2",\t0x11f70000')
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_dts_reg_names_swap_rejected(self):
        self.mutate(FILES[3], '"iocfg_rt1", "iocfg_rt2"',
                    '"iocfg_rt2", "iocfg_rt1"')
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_dts_enabled_rejected(self):
        # Only the pio node's status: it follows gpio-ranges.
        self.mutate(FILES[3],
                    "gpio-ranges = <&pio 0 0 235>;\n"
                    "\t\t\tinterrupt-controller;\n"
                    "\t\t\t#interrupt-cells = <2>;\n"
                    "\t\t\tstatus = \"disabled\";",
                    "gpio-ranges = <&pio 0 0 235>;\n"
                    "\t\t\tinterrupt-controller;\n"
                    "\t\t\t#interrupt-cells = <2>;\n"
                    "\t\t\tstatus = \"okay\";")
        self.assertNotEqual(self.run_checker().returncode, 0)

    def test_probe_fail_open_rejected(self):
        self.mutate(FILES[2],
                    "refusing probe\\n\",\n"
                    "\t\tMT6899_NBASES, MT6899_NPINS);\n"
                    "\treturn -ENODEV;",
                    "refusing probe\\n\",\n"
                    "\t\tMT6899_NBASES, MT6899_NPINS);\n"
                    "\treturn 0;")
        self.assertNotEqual(self.run_checker().returncode, 0)


if __name__ == "__main__":
    unittest.main()
