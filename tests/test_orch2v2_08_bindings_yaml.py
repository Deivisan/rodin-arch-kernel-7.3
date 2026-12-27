#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane orch2-v2 08: bindings clk/pinctrl/eint vs DTS/driver.

Text-only checks (no yaml dependency): every compatible used by
the DTS fragments must be documented, reg-names order must match
DTS and driver header, EINT matrix invariants must hold, and all
nodes stay disabled (NAO-FLASHABLE, HW=0).
"""
import os
import re
import unittest
from pathlib import Path

HERE = Path(__file__).resolve()


def find_tree() -> Path:
    env = os.environ.get("RODIN_TREE")
    if env:
        return Path(env)
    # Applied layout: <tree>/tests/<this file>
    if (HERE.parents[1] / "arch").is_dir():
        return HERE.parents[1]
    # Staging layout: orch73/orch2v2-lanes/08-bindings/tests/<file>
    return HERE.parents[3] / "orch2-v2"


def find_bindings(tree: Path) -> Path:
    # Prefer the staging copies next to this test, else the tree's.
    staging = HERE.parents[1] / "Documentation/devicetree/bindings"
    if staging.is_dir():
        return staging
    return tree / "Documentation/devicetree/bindings"


TREE = find_tree()
BINDINGS = find_bindings(TREE)
DTS = TREE / "arch/arm64/boot/dts/mediatek"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class TestClkBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yaml = read(BINDINGS / "clock/mediatek,mt6899-clock.yaml")
        cls.dtsi = read(DTS / "mt6899-clocks.dtsi")

    def test_every_dts_compatible_documented(self):
        used = set(re.findall(r'compatible = "(mediatek,mt6899-[^"]+)"',
                              self.dtsi))
        self.assertTrue(used)
        # ovlsys_config/mmsys vivem no binding mmsys proprio.
        mmsys = read(BINDINGS / "clock/mediatek,mt6899-mmsys-clock.yaml")
        for compat in used:
            self.assertTrue(compat in self.yaml or compat in mmsys,
                            compat)

    def test_driver_compatibles_documented(self):
        for src in ("drivers/clk/mediatek/clk-mt6899.c",
                    "drivers/clk/mediatek/clk-mt6899-apmixedsys.c"):
            for compat in re.findall(r'\.compatible = "([^"]+)"',
                                     read(TREE / src)):
                self.assertIn(compat, self.yaml, compat)

    def test_apmixed_output_names_order(self):
        names = ["apll2", "apll1", "emipll2", "msdcpll", "emipll",
                 "adsppll", "mainpll", "univpll", "mmpll", "imgpll",
                 "tvdpll"]
        block = re.search(r"clock-output-names = ([^;]+);",
                          self.dtsi).group(1)
        self.assertEqual(re.findall(r'"([^"]+)"', block), names)
        positions = [self.yaml.index(f"const: {n}\n") for n in names]
        self.assertEqual(positions, sorted(positions))

    def test_apmixed_only_properties_gated(self):
        self.assertIn("mediatek,mt6899-apmixedsys", self.yaml)
        self.assertIn("clock-output-names: false", self.yaml)
        self.assertIn("mediatek,hardware-voter: false", self.yaml)

    def test_all_clock_nodes_disabled(self):
        self.assertNotIn('status = "okay"', self.dtsi)
        # 7 nos de clock, todos disabled (zero okay acima).
        self.assertEqual(self.dtsi.count('status = "disabled"'), 7)


class TestPinctrlBinding(unittest.TestCase):
    NAMES = ["gpio", "iocfg_rt1", "iocfg_rt2", "iocfg_rt3",
             "iocfg_rb", "iocfg_bl", "iocfg_bm1", "iocfg_br",
             "iocfg_bm2", "iocfg_lm1", "iocfg_lm2", "iocfg_lm3",
             "iocfg_lb", "iocfg_tl", "iocfg_tm1", "iocfg_tm2"]

    @classmethod
    def setUpClass(cls):
        cls.yaml = read(
            BINDINGS / "pinctrl/mediatek,mt6899-pinctrl.yaml")
        cls.dtsi = read(DTS / "mt6899.dtsi")
        cls.hdr = read(TREE /
                       "drivers/pinctrl/mediatek/pinctrl-mt6899.h")
        cls.drv = read(TREE /
                       "drivers/pinctrl/mediatek/pinctrl-mt6899.c")

    def test_compatible_matches_dts_and_driver(self):
        self.assertIn("const: mediatek,mt6899-pinctrl", self.yaml)
        self.assertIn('compatible = "mediatek,mt6899-pinctrl"',
                      self.dtsi)
        self.assertIn('.compatible = "mediatek,mt6899-pinctrl"',
                      self.drv)

    def test_reg_names_order_everywhere(self):
        yaml_names = re.findall(r"- const: (gpio|iocfg_\w+)",
                                self.yaml)
        self.assertEqual(yaml_names, self.NAMES)
        hdr_names = re.findall(r'\{ "(gpio|iocfg_\w+)",', self.hdr)
        self.assertEqual(hdr_names, self.NAMES)
        block = re.search(r'pio: pinctrl@10005000 \{(.*?)\n\t\t\};',
                          self.dtsi, re.S).group(1)
        dts_names = re.findall(r'"(gpio|iocfg_\w+)"', block)
        self.assertEqual(dts_names, self.NAMES)
        self.assertEqual(len(re.findall(r"0 0x1000>", block)), 16)

    def test_cells_and_ranges(self):
        for token in ('"#gpio-cells"', '"#interrupt-cells"',
                      "gpio-ranges", "minItems: 16", "maxItems: 16"):
            self.assertIn(token, self.yaml)
        self.assertIn("gpio-ranges = <&pio 0 0 235>;", self.dtsi)
        self.assertRegex(self.hdr, r"#define MT6899_NPINS\s+235")

    def test_no_eint_phandle_until_driver_parses_it(self):
        # Binding must not promise a property nobody consumes.
        self.assertNotIn("mediatek,eint:\n", self.yaml)
        self.assertNotRegex(self.dtsi, r"(?m)^\s*mediatek,eint\s*=")


class TestEintBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.yaml = read(BINDINGS / "pinctrl/mediatek,mt6983-eint.yaml")
        cls.dtsi = read(DTS / "mt6899-gpio-eint.dtsi")

    def tuples(self):
        block = re.search(r"mediatek,pins = (.*?);",
                          self.dtsi, re.S).group(1)
        cells = [int(c) for c in re.findall(r"\d+", block)]
        self.assertEqual(len(cells) % 4, 0)
        return [tuple(cells[i:i + 4])
                for i in range(0, len(cells), 4)]

    def test_node_matches_binding(self):
        for token in ('compatible = "mediatek,mt6983-eint"',
                      'reg-names = "eint-e", "eint-s", "eint-w", '
                      '"eint-n", "eint-c"',
                      "interrupts = <0 910 4>",
                      "mediatek,instance-num = <5>",
                      "mediatek,total-pin-number = <256>"):
            self.assertIn(token, self.dtsi)
        self.assertNotIn("reg-name =", self.dtsi)

    def test_matrix_invariants(self):
        pins = self.tuples()
        self.assertEqual(len(pins), 152)
        ids = [p[0] for p in pins]
        self.assertEqual(len(set(ids)), 152)
        self.assertEqual(set(ids),
                         set(range(0, 131)) | set(range(235, 256)))
        pairs = [(p[1], p[2]) for p in pins]
        self.assertEqual(len(set(pairs)), 152)
        for pin_id, inst, _idx, deb in pins:
            self.assertLess(inst, 5)
            self.assertIn(deb, (0, 1))
            if deb:
                self.assertLess(pin_id, 35)
        counts = [sum(1 for p in pins if p[1] == i) for i in range(5)]
        self.assertEqual(counts, [12, 46, 40, 33, 21])

    def test_disabled(self):
        self.assertNotIn('status = "okay"', self.dtsi)


if __name__ == "__main__":
    unittest.main()
