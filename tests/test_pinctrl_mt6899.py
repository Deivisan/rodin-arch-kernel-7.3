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
MASK = ROOT / "drivers/pinctrl/mediatek/pinctrl-mt6899-pinfunc.h"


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
            (dst / "pinctrl-mt6899-pinfunc.h").write_text(MASK.read_text())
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
            (dst / "pinctrl-mt6899-pinfunc.h").write_text(MASK.read_text())
            r = subprocess.run(["sh", str(CHECK), str(root)],
                               capture_output=True, text=True, timeout=30)
            self.assertNotEqual(r.returncode, 0)

    def test_probe_refuses_and_no_okay_flip(self):
        src = C.read_text()
        self.assertIn("return -ENODEV", src)
        self.assertNotIn('status = "okay"', src)

    def _checker_rc(self, c_text, h_text):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            dst = root / "drivers/pinctrl/mediatek"
            dst.mkdir(parents=True)
            (dst / "pinctrl-mt6899.c").write_text(c_text)
            (dst / "pinctrl-mt6899.h").write_text(h_text)
            (dst / "pinctrl-mt6899-pinfunc.h").write_text(MASK.read_text())
            r = subprocess.run(["sh", str(CHECK), str(root)],
                               capture_output=True, text=True, timeout=30)
            return r.returncode

    def test_checker_rejects_relaxed_and_devm_hw_access(self):
        # writel_relaxed/devm_ioremap_resource do not contain the
        # literal "writel("/"ioremap(" the old symbol list matched.
        for snippet in ("writel_relaxed(1, 0);",
                        "devm_ioremap_resource(0, 0);",
                        "gpiochip_add_data(0, 0);"):
            rc = self._checker_rc(
                C.read_text() + "\nvoid x(void){ " + snippet + " }\n",
                H.read_text())
            self.assertNotEqual(rc, 0, snippet)

    def test_checker_rejects_reg_name_drift(self):
        rc = self._checker_rc(C.read_text(),
                              H.read_text().replace('"iocfg_rt1"',
                                                    '"iocfg_xx1"'))
        self.assertNotEqual(rc, 0)

    def test_checker_rejects_exactness_guard_removal(self):
        # Extra gpio-ranges cells / foreign phandle / 17th reg window
        # were silently accepted before these guards existed.
        for guard in ("of_property_count_u32_elems", "of_parse_phandle",
                      "IORESOURCE_MEM, MT6899_NBASES"):
            rc = self._checker_rc(C.read_text().replace(guard, "removed"),
                                  H.read_text())
            self.assertNotEqual(rc, 0, guard)

    def test_checker_rejects_pinmux_guard_removal(self):
        # Pinmux groups have no compatible; dropping any of these
        # reopens bogus (pin, mux) / double-claim / bias properties
        # passing probe as "DT validated".
        for guard in ("mt6899_pinctrl_check_pinmux_groups",
                      "mt6899_pin_func_mask", "for_each_property_of_node",
                      "test_and_set_bit", "mux > 7"):
            rc = self._checker_rc(C.read_text().replace(guard, "removed"),
                                  H.read_text())
            self.assertNotEqual(rc, 0, guard)

    def test_probe_validates_pinmux_before_refusing(self):
        src = C.read_text()
        probe = src[src.index("static int mt6899_pinctrl_probe"):]
        self.assertLess(probe.index("mt6899_pinctrl_check_pinmux_groups(pdev)"),
                        probe.index("refusing probe"))

    def test_probe_never_returns_success(self):
        src = C.read_text()
        probe = src[src.index("mt6899_pinctrl_probe"):]
        probe = probe[:probe.index("mt6899_pinctrl_of_match")]
        self.assertIn("return -ENODEV", probe)
        self.assertNotIn("return 0", probe)


if __name__ == "__main__":
    unittest.main()
