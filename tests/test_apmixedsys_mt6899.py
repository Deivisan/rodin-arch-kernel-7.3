"""Fail-closed checks for MT6899 apmixedsys PLLs (no HW).

Ties the driver tables to the dt-bindings header and the DTS
fragment: ids, enable bits and output-name order must agree,
HW-voter PLLs must never appear in the plain set/clr table,
and every clock node stays disabled (NAO-FLASHABLE).
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DRV = (ROOT / "drivers/clk/mediatek/clk-mt6899-apmixedsys.c").read_text()
HDR = (ROOT / "include/dt-bindings/clock/mt6899-clk.h").read_text()
DTS = (ROOT / "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi").read_text()
CFG = (ROOT / "arch/arm64/configs/rodin-73-apmixedsys.config").read_text()

# CLK_APMIXED_* id order is binding ABI (stage16 0011 + 0056).
EXPECTED = [
    "APLL2", "APLL1", "EMIPLL2", "MSDCPLL", "EMIPLL", "ADSPPLL",
    "MAINPLL", "UNIVPLL", "MMPLL", "IMGPLL", "TVDPLL",
]
HWV = {"MAINPLL", "UNIVPLL", "MMPLL", "IMGPLL", "TVDPLL"}


def header_ids():
    return {
        name: int(val)
        for name, val in re.findall(
            r"#define CLK_APMIXED_(\w+)\s+(\d+)", HDR)
        if name != "NR_CLK"
    }


class TestApmixedsysMt6899(unittest.TestCase):
    def test_header_ids_exact_and_bounded(self):
        ids = header_ids()
        self.assertEqual([ids[n] for n in EXPECTED], list(range(11)))
        nr = int(re.search(r"#define CLK_APMIXED_NR_CLK\s+(\d+)", HDR)[1])
        self.assertEqual(nr, 11)

    def test_plain_table_is_setclr_only(self):
        plain = re.findall(
            r'PLL_SETCLR_MT6899\(CLK_APMIXED_(\w+), "(\w+)",'
            r" (\w+), (\d+),", DRV)
        self.assertEqual([p[0] for p in plain], EXPECTED[:6])
        self.assertFalse({p[0] for p in plain} & HWV)
        # plain enable bits in PLL_EN (0x914) must not collide
        bits = [int(p[3]) for p in plain]
        self.assertEqual(len(bits), len(set(bits)))

    def test_hwv_table_votes_never_plain(self):
        hwv = re.findall(
            r"\.id = CLK_APMIXED_(\w+),\s+\.name = \"(\w+)\","
            r"[^}]*?\.pll_en_bit = (\d+),", DRV, re.S)
        self.assertEqual([h[0] for h in hwv], EXPECTED[6:])
        # CG_9 voter bits (vendor PLL_HWV_SETCLR) must not collide
        bits = [int(h[2]) for h in hwv]
        self.assertEqual(len(bits), len(set(bits)))
        self.assertIn("mtk_clk_get_hwv_regmap", DRV)
        self.assertIn("HW-voter PLLs unregistered", DRV)

    def test_con_offsets_unique(self):
        regs = {
            name: int(val, 16)
            for name, val in re.findall(
                r"#define (\w+_CON[0-2])\s+(0x[0-9a-f]+)", DRV)
        }
        self.assertGreaterEqual(len(regs), 20)
        self.assertEqual(len(regs), len(set(regs.values())))

    def test_dts_disabled_and_output_order(self):
        self.assertEqual(DTS.count('status = "disabled"'), 4)
        self.assertNotIn('status = "okay"', DTS)
        names = re.search(
            r"clock-output-names = ([^;]+);", DTS, re.S)[1]
        got = re.findall(r'"(\w+)"', names)
        self.assertEqual(got, [n.lower() for n in EXPECTED])
        # no voter phandle described yet: HWV stays holes
        self.assertNotIn("mediatek,hardware-voter =", DTS)

    def test_config_module_only(self):
        self.assertIn("CONFIG_COMMON_CLK_MT6899=m", CFG)
        self.assertNotIn("CONFIG_COMMON_CLK_MT6899=y", CFG)


if __name__ == "__main__":
    unittest.main()
