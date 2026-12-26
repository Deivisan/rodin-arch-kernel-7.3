#!/usr/bin/env python3
"""MT6899 MIPI TX PLL sequence: vendor math + fail-closed checks."""
import pathlib, re, unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
C = (ROOT / "drivers/phy/mediatek/phy-mtk-mipi-tx-pll-mt6899.c").read_text()
H = (ROOT / "drivers/phy/mediatek/phy-mtk-mipi-tx-pll-mt6899.h").read_text()

def txdiv(rate):
    for lo, d, p in [(2000,1,0),(1000,2,1),(500,4,2),(250,8,3),(125,16,4)]:
        if rate >= lo: return d, p
    raise ValueError(rate)

def pcw(rate, div):
    num, den = (rate >> 1) * div, 26
    q, r = divmod(num, den)
    return ((q & 0xff) << 24) | (((256*r//den) & 0xff) << 16) | \
           (((256*(256*r % den)//den) & 0xff) << 8) | \
           ((256*(256*(256*r % den) % den)//den) & 0xff)

class Pll(unittest.TestCase):
    def test_txdiv_bands(self):
        self.assertEqual([txdiv(r) for r in (125,249,250,999,1000,1999,2000,4500)],
                         [(16,4),(16,4),(8,3),(4,2),(2,1),(2,1),(1,0),(1,0)])
        with self.assertRaises(ValueError): txdiv(124)
    def test_pcw_known(self):
        # 26 Mbps ref: rate 2080, txdiv 1 -> (1040)/26 = 40.0 exactly
        self.assertEqual(pcw(2080, 1), 40 << 24)
        # fractional part must be nonzero for non-multiple rates
        self.assertNotEqual(pcw(1500, 2) & 0xffffff, 0)
        self.assertEqual(pcw(1500, 2) >> 24, (750*2)//26)
    def test_no_hw_access(self):
        for bad in ("writel(", "readl(", "ioremap", "clk_prepare", "usleep_range("):
            self.assertNotIn(bad, C, bad)
    def test_vendor_constants(self):
        for lit in ("0xffff00f0", "0xffff0030", "0x00ff12e0",
                    "0x3fff0180", "0x3fff00c0", "0x3fff0100"):
            self.assertIn(lit, C.lower())
        for off in ("0x0004", "0x0008", "0x000c", "0x0028",
                    "0x002c", "0x0030", "0x003c", "0x0050"):
            self.assertIn(off, H.lower())
    def test_order_prepare(self):
        seq = ["VOLTAGE_SEL", "PRESERVED", "PLL_CON4", "LANE_CON",
               "SDM_PWR_ON", "SDM_ISO_EN", "FLD_PLL_FBSEL",
               "PLL_CON0", "FLD_PLL_POSDIV", "FLD_PLL_DIV3_EN",
               "RG_PLL_EN"]
        # Strip comments: PRESERVED/FBSEL also appear in prose
        # before their STEP, which is not the emitted order.
        body = re.sub(r"/\*.*?\*/", "",
                      C.split("prepare_steps")[1].split("unprepare")[0],
                      flags=re.S)
        pos = [body.index(s) for s in seq]
        self.assertEqual(pos, sorted(pos))
    def test_unprepare_reverse_power(self):
        body = C.split("unprepare_steps")[1]
        self.assertLess(body.index("RG_PLL_EN"), body.index("SDM_ISO_EN"))
        self.assertLess(body.index("SDM_ISO_EN"), body.index("SDM_PWR_ON"))
    def test_rate_floor(self):
        self.assertIn("MT6899_MIPI_PLL_MIN_RATE_MBPS\t125U", H)
        self.assertIn("return -EINVAL", C)
        self.assertIn("return -ENOSPC", C)

if __name__ == "__main__":
    unittest.main()
