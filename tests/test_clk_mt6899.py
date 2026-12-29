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
        nr = int(re.search(r"#define CLK_TOP_NR_CLK\s+(\d+)", HDR).group(1))
        self.assertEqual(nr, 245)
        ids = [int(v) for k, v in
               re.findall(r"#define (CLK_TOP_\w+)\s+(\d+)", HDR)
               if k != "CLK_TOP_NR_CLK"]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(0 <= i < nr for i in ids))

    def test_current_mtk_api_and_unwind(self):
        # Same Makefile builds clk-mt6899-apmixedsys.c, which uses the
        # clk_hw_onecell_data API; the pre-rename names do not exist
        # alongside it, so the topckgen must not use them.
        self.assertIn("struct clk_hw_onecell_data", DRV)
        self.assertIn("mtk_alloc_clk_data(CLK_TOP_NR_CLK)", DRV)
        self.assertNotIn("struct clk_onecell_data", DRV)
        self.assertNotIn("mtk_clk_alloc_clk_data", DRV)
        # Fail-closed lifetime: every error path and remove must
        # unregister the muxes and free clk_data, never leave a
        # provider/mux pointing at the devm mapping after unbind.
        self.assertIn("mtk_clk_unregister_muxes(top_muxes", DRV)
        self.assertIn("mtk_free_clk_data(clk_data)", DRV)
        self.assertIn("of_clk_del_provider", DRV)
        self.assertIn("platform_set_drvdata", DRV)
        self.assertRegex(DRV, r"\.remove\s*=\s*clk_mt6899_top_remove")

    def test_parent_count_fits_mux_width(self):
        parents = {}
        for name, body in re.findall(
                r"static const char \* const (\w+)\[\] = \{(.*?)\};",
                DRV, re.S):
            parents[name] = len(re.findall(r'"[^"]+"', body))
        muxes = re.findall(
            r"MUX_CLR_SET_UPD\(CLK_TOP_\w+, \"\w+\",\s+(\w+),\s+"
            r"CLK_CFG_\d+,\s+\w+,\s+\w+,\s+\d+,\s+(\d+),", DRV)
        # 15 plain boot-fabric; spi0..7 HW-voter, nunca plain
        self.assertEqual(len(muxes), 15)
        for var, width in muxes:
            self.assertIn(var, parents)
            self.assertGreater(parents[var], 1)
            self.assertLessEqual(parents[var], 1 << int(width), var)

    def test_set_clr_offsets_and_compatible(self):
        defs = {k: int(v, 16) for k, v in
                re.findall(r"#define (CLK_CFG_\w+)\s+(0x[0-9a-fA-F]+)", DRV)}
        for reg in ("CLK_CFG_0", "CLK_CFG_1", "CLK_CFG_3",
                    "CLK_CFG_4", "CLK_CFG_5", "CLK_CFG_6"):
            self.assertEqual(defs[reg + "_SET"], defs[reg] + 4)
            self.assertEqual(defs[reg + "_CLR"], defs[reg] + 8)
        compat = re.search(r'\.compatible = "([^"]+)"', DRV).group(1)
        node = re.search(
            r"topckgen_clk: clock-controller@10000000 \{(.*?)\};",
            DTS, re.S).group(1)
        self.assertIn('compatible = "%s"' % compat, node)
        self.assertIn('status = "disabled"', node)
        self.assertIn("#clock-cells = <1>", node)

    def test_mux_fields_do_not_overlap(self):
        muxes = re.findall(
            r"MUX_CLR_SET_UPD\(CLK_TOP_\w+, \"\w+\",\s+\w+,\s+"
            r"(CLK_CFG_\d+),\s+\w+,\s+\w+,\s+(\d+),\s+(\d+),", DRV)
        self.assertEqual(len(muxes), 15)  # spi HW-voter fora
        seen = {}
        for reg, shift, width in muxes:
            bits = set(range(int(shift), int(shift) + int(width)))
            self.assertFalse(bits & seen.get(reg, set()), reg)
            seen.setdefault(reg, set()).update(bits)

    def test_dts_all_disabled(self):
        # 4 vendor controllers + 3 display (mmsys0/mmsys1/
        # ovlsys_config) nodes; the old count of 4 went stale
        # when the display providers were described.
        self.assertEqual(DTS.count('status = "disabled"'), 7)
        self.assertNotIn('status = "okay"', DTS)
        # topckgen spi0 CG_3 + apmixedsys CG_9 (lane16)
        self.assertEqual(DTS.count("mediatek,hardware-voter ="), 2)

    def test_probe_registers_each_table_once(self):
        # Regression: probe once carried a duplicated
        # hwv/alloc/factors/muxes block -- second alloc leaked
        # the first clk_data with clocks already registered in
        # it, and spi0_b_sel/factors/muxes registered twice.
        probe = DRV[DRV.index("clk_mt6899_top_probe"):]
        for token in ("mtk_alloc_clk_data(CLK_TOP_NR_CLK)",
                      "mtk_clk_register_factors(top_divs",
                      "mtk_clk_register_muxes(dev, top_muxes",
                      "mtk_clk_register_muxes(dev, top_hwv_muxes",
                      "of_clk_add_hw_provider("):
            self.assertEqual(probe.count(token), 1, token)
        self.assertLess(probe.index("-EPROBE_DEFER"),
                        probe.index("mtk_alloc_clk_data"))

    def test_apmixed_ids_unique_and_bounded(self):
        nr = int(re.search(r"#define CLK_APMIXED_NR_CLK\s+(\d+)",
                           HDR).group(1))
        self.assertEqual(nr, 11)
        ids = [int(v) for k, v in
               re.findall(r"#define (CLK_APMIXED_\w+)\s+(\d+)", HDR)
               if k != "CLK_APMIXED_NR_CLK"]
        self.assertEqual(sorted(ids), list(range(nr)))

    def test_ids_exact_dt_abi(self):
        # noite-1109-c3/03: unico+limitado nao pega swap/renumerar
        # (MAINPLL_D4_D4 117<->121, MAINPLL 6<->UNIVPLL 7 passavam).
        # Ids sao ABI DT vendor-verbatim: mapa fechado, sem renumerar.
        got = {k: int(v) for k, v in
               re.findall(r"#define (CLK_(?:TOP|APMIXED)_\w+)\s+(\d+)",
                          HDR)}
        self.assertEqual(got["CLK_TOP_MAINPLL_D4_D4"], 117)
        self.assertEqual(got["CLK_TOP_MAINPLL_D5_D4"], 121)
        self.assertEqual(got["CLK_TOP_TCK_26M_MX9"], 176)
        self.assertEqual(got["CLK_TOP_OSC_D20"], 186)
        self.assertEqual(got["CLK_APMIXED_MAINPLL"], 6)
        self.assertEqual(got["CLK_APMIXED_UNIVPLL"], 7)
        self.assertEqual(len(got), 57)  # 44+NR top, 11+NR apmixed
        mmsys = (ROOT / "include/dt-bindings/clock/"
                 "mt6899-mmsys-clk.h").read_text()
        got_m = {k: int(v) for k, v in re.findall(
            r"#define (CLK_(?:MMSYS0|MMSYS1|OVLSYS)_\w+)\s+(\d+)", mmsys)}
        self.assertEqual(got_m, {
            "CLK_MMSYS0_DISP_MUTEX": 3, "CLK_MMSYS1_DISP_MUTEX": 3,
            "CLK_MMSYS1_DISP_DSC": 21, "CLK_MMSYS1_DSI_ENGINE": 29,
            "CLK_MMSYS1_DSI_DIGITAL": 53, "CLK_OVLSYS_DISP_MUTEX": 7,
            "CLK_OVLSYS_DISP_OVL": 9})

    def test_no_hw_side_effects(self):
        for bad in ("writel", "regmap_write", "clk_prepare_enable"):
            self.assertNotIn(bad, DRV)


if __name__ == "__main__":
    unittest.main()
