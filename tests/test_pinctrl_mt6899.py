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
EINT = ROOT / "drivers/pinctrl/mediatek/mtk-eint-mt6899.c"
EINT_H = ROOT / "drivers/pinctrl/mediatek/mtk-eint-mt6899.h"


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

    def _checker_rc(self, c_text, h_text, extra=None):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            dst = root / "drivers/pinctrl/mediatek"
            dst.mkdir(parents=True)
            (dst / "pinctrl-mt6899.c").write_text(c_text)
            (dst / "pinctrl-mt6899.h").write_text(h_text)
            (dst / "pinctrl-mt6899-pinfunc.h").write_text(MASK.read_text())
            if EINT.exists():
                (dst / "mtk-eint-mt6899.c").write_text(EINT.read_text())
            if EINT_H.exists():
                (dst / "mtk-eint-mt6899.h").write_text(EINT_H.read_text())
            for name, text in (extra or {}).items():
                (dst / name).write_text(text)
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

    def test_checker_rejects_shape_guard_removal(self):
        # Fallback compatible / drifted cells / second compatible
        # child escaped probe validation before these guards.
        for guard in ("of_property_count_strings", '"#address-cells"',
                      '"mediatek,gpio"', "ncompat > 1"):
            rc = self._checker_rc(C.read_text().replace(guard, "removed"),
                                  H.read_text())
            self.assertNotEqual(rc, 0, guard)

    def test_checker_rejects_mediatek_gpio_guard_mutants(self):
        # Presence of '"mediatek,gpio"' was the whole guard: each
        # mutant below kept that string (so the old checker passed)
        # while the double-claim check itself was inverted, weakened
        # or gone.
        src = C.read_text()
        conjunct = ("!of_device_is_compatible(child,\n"
                    "\t\t\t\t\t\t     \"mediatek,gpio\") ||")
        for mutated in (
                src.replace("!of_device_is_compatible(child,",
                            "of_device_is_compatible(child,", 1),
                src.replace('"mediatek,gpio") ||',
                            '"mediatek,gpio") &&', 1),
                src.replace(conjunct, '/* "mediatek,gpio" */ 0 ||', 1),
                src + '\nstatic const char *dead = "mediatek,gpio";\n'):
            self.assertNotEqual(mutated, src)
            self.assertNotEqual(
                self._checker_rc(mutated, H.read_text()), 0)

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

    # noite-1109-c3 lane01: blacklist so olhava pinctrl-mt6899.c com
    # substring literal "sym(" e probe so exigia -ENODEV em algum
    # lugar; cada mutante abaixo passava no checker velho.
    def test_checker_rejects_hw_outside_pinctrl_c(self):
        self.assertNotEqual(self._checker_rc(
            C.read_text(),
            H.read_text()
            + "\nstatic inline void x(void){ writel(1, 0); }\n"), 0)
        self.assertNotEqual(self._checker_rc(
            C.read_text(), H.read_text(),
            extra={"pinctrl-mt6899-evil.h":
                   "static inline void x(void){ writel(1, 0); }\n"}), 0)
        self.assertNotEqual(self._checker_rc(
            C.read_text(), H.read_text(),
            extra={"mtk-eint-mt6899.c":
                   "void x(void){ ioremap(0, 0); }\n"}), 0)

    def test_checker_rejects_hw_alias_forms(self):
        for snippet in ("void x(void){ writel (1, 0); }",
                        "#define W writel\nvoid x(void){ W(1, 0); }",
                        "void *p = (void *)writel;",
                        "#define CAT(a,b) a##b\n"
                        "void x(void){ CAT(write,l)(1, 0); }",
                        "void x(void){ iowrite32(1, 0); writeq(1, 0); }",
                        "int y(void){ return mtk_paris_pinctrl_probe(0); }"):
            rc = self._checker_rc(C.read_text() + "\n" + snippet + "\n",
                                  H.read_text())
            self.assertNotEqual(rc, 0, snippet)
        rc = self._checker_rc(
            C.read_text().replace(
                "#include <linux/module.h>",
                "#include <linux/module.h>\n#include <linux/io.h>", 1),
            H.read_text())
        self.assertNotEqual(rc, 0, "linux/io.h")

    def test_checker_pins_probe_terminal_refusal(self):
        src = C.read_text()
        terminal = "refusing probe\\n\",\n\t\tMT6899_NBASES, MT6899_NPINS);"
        for mutated in (
                src.replace(terminal + "\n\treturn -ENODEV;",
                            terminal + "\n\treturn 0;", 1),
                src.replace(terminal + "\n\treturn -ENODEV;",
                            terminal + "\n\treturn (0);", 1),
                src.replace("\treturn -ENODEV;\n}\n\n"
                            "static const struct of_device_id",
                            "\tret = 0;\n\treturn ret;\n}\n\n"
                            "static const struct of_device_id", 1),
                src.replace("\t.probe = mt6899_pinctrl_probe,",
                            "\t.probe_new = mt6899_pinctrl_probe,", 1)):
            self.assertNotEqual(mutated, src)
            self.assertNotEqual(
                self._checker_rc(mutated, H.read_text()), 0)

    # drivers-offline-2129 lane3: exact DT shape.  Reading only
    # cell 0 let "#gpio-cells = <2 999>" pass probe validation,
    # a payload on gpio-/interrupt-controller passed
    # of_property_present(), a 17th reg-names string was never
    # looked at, and a second status string on the disabled
    # gpio record hid behind the first.  Each mutant below
    # drops/weakens one conjunct and must die in the checker.
    def test_checker_rejects_exact_shape_guard_drops(self):
        src = C.read_text()
        mutants = (
            # multi-cell #-cells escape returns
            src.replace("cell_props[c]) != 1", "cell_props[c]) < 1", 1),
            # boolean payload escape returns
            src.replace(
                '!of_find_property(np, "gpio-controller", &len) ||\n'
                "\t\t    len ||",
                '!of_property_present(np, "gpio-controller") ||', 1),
            # extra reg-names escape returns
            src.replace(
                'of_property_count_strings(np, "reg-names") !=',
                'of_property_count_strings(np, "reg-names") <', 1),
            # second status string escape returns
            src.replace('"status") != 1', '"status") < 1', 1),
        )
        for mutated in mutants:
            self.assertNotEqual(mutated, src)
            self.assertNotEqual(
                self._checker_rc(mutated, H.read_text()), 0)

    def test_exact_shape_semantics_model(self):
        # Executable model of the probe rule the C guards pin:
        # single cell <2>, empty booleans, exactly 16 reg-names,
        # exactly one status string.  Vendor shape passes; each
        # drift the old first-value reads accepted is refused.
        def accepts(cells, bool_len, n_reg_names, n_status):
            return (all(v == [2] for v in cells.values())
                    and bool_len == 0 and n_reg_names == 16
                    and n_status == 1)
        vendor = {"#address-cells": [2], "#size-cells": [2],
                  "#gpio-cells": [2], "#interrupt-cells": [2]}
        self.assertTrue(accepts(vendor, 0, 16, 1))
        for key in vendor:
            drifted = dict(vendor, **{key: [2, 999]})
            self.assertFalse(accepts(drifted, 0, 16, 1), key)
            drifted = dict(vendor, **{key: [3]})
            self.assertFalse(accepts(drifted, 0, 16, 1), key)
        self.assertFalse(accepts(vendor, 4, 16, 1))   # bool payload
        self.assertFalse(accepts(vendor, 0, 17, 1))   # extra reg-name
        self.assertFalse(accepts(vendor, 0, 15, 1))   # missing reg-name
        self.assertFalse(accepts(vendor, 0, 16, 2))   # 2nd status


if __name__ == "__main__":
    unittest.main()
