"""Focused test, lane orch2-v2 03 pinctrl pin table/IOCFG (staging).

Run: python3 tests/test_orch2v2_03_pinctrl_table.py  (from staging dir)
Reads the staging copies (path-final) plus the untouched source tree
at ../../orch2-v2 for invariants. NAO-FLASHABLE, HW=0: probe must
stay -ENODEV, node disabled, no hardware access symbols.
"""
import collections
import pathlib
import re
import subprocess
import tempfile
import unittest

STAGE = pathlib.Path(__file__).resolve().parent.parent
SRC = STAGE


def stage(rel):
    return (STAGE / rel).read_text()


def src(rel):
    return (SRC / rel).read_text()


class PinctrlTableLane03Test(unittest.TestCase):
    def test_probe_still_enodev_no_success_no_okay(self):
        c = stage("drivers/pinctrl/mediatek/pinctrl-mt6899.c")
        probe = c[c.index("mt6899_pinctrl_probe"):]
        probe = probe[:probe.index("mt6899_pinctrl_of_match")]
        self.assertIn("return -ENODEV", probe)
        self.assertNotIn("return 0", probe)
        self.assertNotIn('status = "okay"', c)
        dtsi = stage("arch/arm64/boot/dts/mediatek/mt6899.dtsi")
        pio = dtsi[dtsi.index("pio: pinctrl@10005000"):]
        self.assertIn('status = "disabled"', pio[:pio.index("uart0:")])

    def test_16_windows_dts_matches_header(self):
        dtsi = stage("arch/arm64/boot/dts/mediatek/mt6899.dtsi")
        pio = dtsi[dtsi.index("pio: pinctrl@10005000"):
                   dtsi.index("uart0: serial@11001000")]
        regs = re.findall(r"<0 (0x[0-9a-f]+) 0 (0x[0-9a-f]+)>", pio)
        names = re.findall(r'"([a-z0-9_]+)"',
                           pio.split("reg-names")[1].split(";")[0])
        hdr = re.findall(r'\{ "(\w+)",\s+(0x[0-9a-f]+) \}',
                         src("drivers/pinctrl/mediatek/pinctrl-mt6899.h"))
        self.assertEqual(len(regs), 16)
        self.assertEqual([r[1] for r in regs], ["0x1000"] * 16)
        self.assertEqual(list(zip(names, [r[0] for r in regs])), hdr)
        self.assertIn("gpio-ranges = <&pio 0 0 235>", pio)

    def test_pinmux_symbols_defined_no_dup_pin(self):
        defs = set(re.findall(r"#define (PINMUX_\w+)",
                              src("include/dt-bindings/pinctrl/"
                                  "mt6899-pinfunc.h")))
        self.assertEqual(len(defs), 1035)
        used = re.findall(r"<(PINMUX_\w+)>",
                          src("arch/arm64/boot/dts/mediatek/"
                              "mt6899-pinmux.dtsi"))
        self.assertEqual(len(used), 42)
        self.assertEqual(sorted(set(used) - defs), [])
        pins = [int(re.match(r"PINMUX_GPIO(\d+)__", u).group(1))
                for u in used]
        self.assertEqual(sorted(pins),
                         [8, 9, 11, 12, 13, 14, 27, 28, 29, 30, 37, 38,
                          41, 50, 51, 52, 53, 60, 64, 72, 73, 78, 79,
                          80, 81, 82, 83, 84, 122, 134, 137, 138, 143,
                          144, 147, 148, 149, 150, 159, 160, 207, 208])
        self.assertEqual([p for p, n in collections.Counter(pins).items()
                          if n > 1], [])
        self.assertTrue(all(0 <= p <= 234 for p in pins))

    def test_mini_build_accepts_two_obj_lines_and_copies_eint(self):
        mb = stage("scripts/ci/mini-build.sh")
        self.assertNotIn("exatamente 1 linha obj-", mb)
        # Guard moved to inject_mt6899_overlay.py (called by mini-build).
        self.assertIn("inject_mt6899_overlay.py", mb)
        inj = stage("scripts/ci/inject_mt6899_overlay.py")
        self.assertIn("if not lines:", inj)
        self.assertIn("drivers/pinctrl/mediatek/mtk-eint-mt6899.c", mb)
        self.assertIn("drivers/pinctrl/mediatek/mtk-eint-mt6899.h", mb)
        mk = src("drivers/pinctrl/mediatek/Makefile.mt6899")
        obj = [ln for ln in mk.splitlines() if ln.startswith("obj-")]
        self.assertEqual(len(obj), 2)  # the case that broke the old guard

    def test_stale_claims_gone(self):
        self.assertNotIn("fragment sets =m",
                         stage("drivers/pinctrl/mediatek/pinctrl-mt6899.c"))
        self.assertNotIn("no mt6899 pinctrl driver in",
                         stage("arch/arm64/boot/dts/mediatek/mt6899.dtsi"))
        self.assertNotIn("still spells the vendor singular",
                         stage("drivers/pinctrl/mediatek/mtk-eint-mt6899.h"))
        self.assertNotIn("mediatek,npins = <235> in mt6899.dtsi",
                         stage("scripts/check-mt6899-pinfunc.py"))
        self.assertNotIn("Say M if unsure",
                         stage("drivers/pinctrl/mediatek/Kconfig.mt6899"))
        # fragmento deletado: fonte unica e rodin_defconfig (lane 06)
        self.assertFalse((STAGE / "arch/arm64/configs/rodin-73-pinctrl.config").exists())
        self.assertNotIn("sem module_exit",
                         stage("arch/arm64/configs/rodin_defconfig"))

    def _checker_rc(self, c_text, h_text):
        with tempfile.TemporaryDirectory() as td:
            dst = pathlib.Path(td) / "drivers/pinctrl/mediatek"
            dst.mkdir(parents=True)
            (dst / "pinctrl-mt6899.c").write_text(c_text)
            (dst / "pinctrl-mt6899.h").write_text(h_text)
            (dst / "pinctrl-mt6899-pinfunc.h").write_text(
                stage("drivers/pinctrl/mediatek/"
                      "pinctrl-mt6899-pinfunc.h"))
            r = subprocess.run(
                ["sh", str(STAGE / "scripts/check-pinctrl-mt6899.sh"), td],
                capture_output=True, text=True, timeout=30)
            return r.returncode

    def test_checker_hardened(self):
        c = stage("drivers/pinctrl/mediatek/pinctrl-mt6899.c")
        h = src("drivers/pinctrl/mediatek/pinctrl-mt6899.h")
        self.assertEqual(self._checker_rc(c, h), 0)
        # New HW-access symbols the old list missed.
        for sym in ("devm_platform_ioremap_resource(0, 0);",
                    "of_iomap(0, 0);", "memremap(0, 0, 0);"):
            self.assertNotEqual(
                self._checker_rc(c + "\nvoid x(void){ " + sym + " }\n", h),
                0, sym)
        # 2350 must not satisfy the 235 pin count (mutate the
        # define itself, not the earlier comment mentioning 235).
        self.assertNotEqual(
            self._checker_rc(
                c, h.replace("MT6899_NPINS\t\t235",
                             "MT6899_NPINS\t\t2350")), 0)
        # Duplicate base on the same line must not pass line-counting.
        dup = h.replace('{ "gpio",\t0x10005000 },',
                        '{ "gpio",\t0x10005000 }, { "x", 0x10005000 },')
        self.assertNotEqual(self._checker_rc(c, dup), 0)


if __name__ == "__main__":
    unittest.main()
