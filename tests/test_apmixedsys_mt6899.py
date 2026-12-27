"""Fail-closed checks for MT6899 apmixedsys PLLs (no HW).

Ties the driver tables to the dt-bindings header and the DTS
fragment: ids, enable bits and output-name order must agree,
HW-voter PLLs must never appear in the plain set/clr table,
and every clock node stays disabled (NAO-FLASHABLE).
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
DRV = (ROOT / "drivers/clk/mediatek/clk-mt6899-apmixedsys.c").read_text()
HDR = (ROOT / "include/dt-bindings/clock/mt6899-clk.h").read_text()
DTS = (ROOT / "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi").read_text()
VOTER = (ROOT / "arch/arm64/boot/dts/mediatek/mt6899-hw-ccf-voter.dtsi").read_text()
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
        # 4 vendor + 3 display providers, todos disabled
        self.assertEqual(DTS.count('status = "disabled"'), 7)
        self.assertNotIn('status = "okay"', DTS)
        names = re.search(
            r"clock-output-names = ([^;]+);", DTS, re.S)[1]
        got = re.findall(r'"(\w+)"', names)
        self.assertEqual(got, [n.lower() for n in EXPECTED])
        # exactly one voter phandle, on apmixedsys only, to the
        # disabled hw_ccf syscon: described, never probed/voted
        # apmixedsys (CG_9) + topckgen spi0 (CG_3, lane16)
        self.assertEqual(DTS.count("mediatek,hardware-voter ="), 2)
        node = DTS.split("apmixedsys_clk:")[1].split("};")[0]
        self.assertIn("mediatek,hardware-voter = <&hw_ccf>;", node)
        self.assertIn('status = "disabled"', node)
        hw_ccf = VOTER.split("hw_ccf:")[1].split("};")[0]
        self.assertIn('status = "disabled"', hw_ccf)
        self.assertNotIn('status = "okay"', VOTER)

    def test_config_module_only(self):
        self.assertIn("CONFIG_COMMON_CLK_MT6899=y", CFG)
        self.assertNotIn("CONFIG_COMMON_CLK_MT6899=m", CFG)

    def test_hwv_ops_and_bit_bounds(self):
        # HW-voter entries must use voter ops, never the plain
        # set/clr ops (CG_9 bits in PLL_EN would be wrong HW).
        hwv_tbl = DRV.split("apmixed_hwv_plls[] = {")[1].split("};")[0]
        self.assertEqual(hwv_tbl.count("&mt6899_hwv_pll_ops"), 5)
        self.assertNotIn("&mt6899_pll_ops", hwv_tbl)
        bits = [int(b) for b in
                re.findall(r"\.pll_en_bit = (\d+),", hwv_tbl)]
        self.assertTrue(all(0 <= b < 32 for b in bits))
        plain = re.findall(
            r'PLL_SETCLR_MT6899\(CLK_APMIXED_\w+, "\w+",'
            r" \w+, (\d+),", DRV)
        self.assertTrue(all(0 <= int(b) < 32 for b in plain))

    def test_probe_resolves_voter_before_registering(self):
        # Deferred/broken hw_ccf must fail the whole probe with
        # zero clocks registered, not after plain PLLs are live.
        probe = DRV.split("clk_mt6899_apmixed_probe")[1]
        self.assertLess(probe.index("mtk_clk_get_hwv_regmap"),
                        probe.index("mtk_clk_register_plls"))
        self.assertLess(probe.index("mtk_clk_register_plls"),
                        probe.index("of_clk_add_hw_provider"))

    def test_prepare_fail_closed_rollback(self):
        plain = DRV.split("mt6899_pll_prepare")[1].split(
            "mt6899_pll_unprepare")[0]
        # verifies the PLL_EN bit and withdraws enable on failure
        self.assertIn("readl_poll_timeout", plain)
        self.assertIn("PLL_EN_CLR", plain)
        hwv = DRV.split("mt6899_hwv_pll_prepare")[1].split(
            "mt6899_hwv_pll_unprepare")[0]
        # timeout must withdraw the CG_9 vote (no unprepare call
        # from clk core after a failed prepare)
        self.assertIn("mt6899_hwv_vote_clr(hwv)", hwv)
        self.assertLess(hwv.index("regmap_read_poll_timeout"),
                        hwv.index("mt6899_hwv_vote_clr(hwv)"))

    def test_neg_prepare_unprepare_mutants_fail_provider_gate(self):
        # noite-0453/01: these passed rates+provider+this file
        # before the exact ops/reg-sequence pin in
        # check-rodin-clocks-provider.py (mini-build gate).
        rel = "drivers/clk/mediatek/clk-mt6899-apmixedsys.c"
        needed = [rel, "drivers/clk/mediatek/clk-mt6899.c",
                  "include/dt-bindings/clock/mt6899-clk.h",
                  "include/dt-bindings/clock/mt6899-mmsys-clk.h",
                  "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi",
                  "arch/arm64/configs/rodin_defconfig",
                  "Documentation/devicetree/bindings/clock/"
                  "mediatek,mt6899-clock.yaml"]
        muts = [
            (".unprepare = mt6899_hwv_pll_unprepare,",
             ".unprepare = mt6899_pll_unprepare,"),
            ("writel(BIT(pll->data->pll_en_bit), "
             "pll->base_addr + PLL_EN_SET);",
             "writel(BIT(pll->data->pll_en_bit), "
             "pll->base_addr + PLL_EN_CLR);"),
            ("\twritel(BIT(pll->data->pll_en_bit), "
             "pll->base_addr + PLL_EN_CLR);\n}\n\n"
             "static const struct clk_ops mt6899_pll_ops",
             "\twritel(BIT(pll->data->pll_en_bit), "
             "pll->base_addr + PLL_EN_SET);\n}\n\n"
             "static const struct clk_ops mt6899_pll_ops"),
            ("if (regmap_read(hwv->hwv_regmap, HWV_CG_9_DONE, &val))"
             "\n\t\treturn 0;",
             "if (regmap_read(hwv->hwv_regmap, HWV_CG_9_DONE, &val))"
             "\n\t\treturn 1;"),
            ("val & BIT(pll->data->pll_en_bit),\n\t\t\t\t 10, 10000);",
             "!(val & BIT(pll->data->pll_en_bit)),"
             "\n\t\t\t\t 10, 10000);"),
            (".prepare = mt6899_pll_prepare,",
             ".prepare = mt6899_hwv_pll_prepare,"),
        ]
        checker = ROOT / "scripts/check-rodin-clocks-provider.py"
        for old_s, new_s in muts:
            with tempfile.TemporaryDirectory() as td:
                tmp = pathlib.Path(td)
                for r in needed:
                    dst = tmp / r
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(ROOT / r, dst)
                drv = tmp / rel
                txt = drv.read_text()
                self.assertIn(old_s, txt)
                drv.write_text(txt.replace(old_s, new_s, 1))
                r = subprocess.run(
                    [sys.executable, str(checker), str(tmp)],
                    capture_output=True, text=True)
                self.assertNotEqual(r.returncode, 0,
                                    old_s + "\n" + r.stdout)

    def test_dts_reg_window_covers_driver_offsets(self):
        node = DTS.split("apmixedsys_clk:")[1].split("};")[0]
        size = int(re.search(
            r"reg = <0 0x[0-9a-f]+ 0 (0x[0-9a-f]+)>", node)[1], 16)
        offs = {n: int(v, 16) for n, v in re.findall(
            r"#define (\w+(?:_CON\d|_EN|_EN_SET|_EN_CLR))\s+"
            r"(0x[0-9a-f]+)", DRV)}
        self.assertIn("PLL_EN_CLR", offs)
        for name, off in offs.items():
            self.assertLessEqual(off + 4, size, name)


if __name__ == "__main__":
    unittest.main()
