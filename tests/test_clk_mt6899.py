"""Fail-closed checks for the MT6899 topckgen skeleton (no HW)."""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DRV = (ROOT / "drivers/clk/mediatek/clk-mt6899.c").read_text()
HDR = (ROOT / "include/dt-bindings/clock/mt6899-clk.h").read_text()
DTS = (ROOT / "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi").read_text()


class TestClkMt6899(unittest.TestCase):
    def test_ids_unique_and_bounded(self):
        ids = [int(v) for v in re.findall(r"#define CLK_TOP_\w+\s+(\d+)", HDR)]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(0 <= i < 245 for i in ids if i != 245))

    def test_mux_fields_do_not_overlap(self):
        muxes = re.findall(
            r"MUX_CLR_SET_UPD\(CLK_TOP_\w+, \"\w+\", \w+,\s+"
            r"(CLK_CFG_\d+), \w+, \w+,\s+(\d+), (\d+),", DRV)
        self.assertEqual(len(muxes), 4)
        seen = {}
        for reg, shift, width in muxes:
            bits = set(range(int(shift), int(shift) + int(width)))
            self.assertFalse(bits & seen.get(reg, set()), reg)
            seen.setdefault(reg, set()).update(bits)

    def test_dts_all_disabled(self):
        self.assertEqual(DTS.count('status = "disabled"'), 4)
        self.assertNotIn('status = "okay"', DTS)

    def test_no_hw_side_effects(self):
        for bad in ("writel", "regmap_write", "clk_prepare_enable"):
            self.assertNotIn(bad, DRV)


if __name__ == "__main__":
    unittest.main()
