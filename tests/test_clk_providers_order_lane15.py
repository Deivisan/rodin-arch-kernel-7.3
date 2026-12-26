"""Lane15: clk provider phandles + safe order (NAO-FLASHABLE, HW=0).

Order: hw_ccf/mm_hw_ccf syscons (mt6899.dtsi soc) -> apmixedsys
(CG_9) + topckgen (spi0_b_sel CG_3), the only two nodes allowed
a mediatek,hardware-voter phandle (<&hw_ccf>, binding-enforced)
-> infra/pericfg consumers (voter forbidden, no driver).
Nothing flips to okay here; a lone apmixed/topckgen flip may vote blind
because syscon regmap lookup ignores status.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
D = ROOT / "arch/arm64/boot/dts/mediatek"


def strip(txt):
    txt = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
    return re.sub(r"//[^\n]*", "", txt)


def rd(name):
    return strip((D / name).read_text())


CLOCKS, VOTER = rd("mt6899-clocks.dtsi"), rd("mt6899-hw-ccf-voter.dtsi")
SOC, RODIN = rd("mt6899.dtsi"), rd("mt6899-rodin.dts")
BIND = (ROOT / "Documentation/devicetree/bindings/clock"
        / "mediatek,mt6899-clock.yaml").read_text()
TOP = (ROOT / "drivers/clk/mediatek/clk-mt6899.c").read_text()
APM = (ROOT / "drivers/clk/mediatek/clk-mt6899-apmixedsys.c").read_text()
PROVIDERS = ["topckgen_clk", "infra_infracfg_ao_reg_clk",
             "apmixedsys_clk", "pericfg_ao_clk"]
SYSCONS = ["hw_ccf", "mm_hw_ccf"]


def node(txt, label):
    m = re.search(label + r": [^{]+\{(.*?)\n\t*\};", txt, re.S)
    return m.group(1) if m else ""


def violations(clocks=CLOCKS, voter=VOTER, rodin=RODIN):
    bad = []
    for lbl in PROVIDERS:
        n = node(clocks, lbl)
        if "#clock-cells = <1>;" not in n:
            bad.append(lbl + ":cells")
        if 'status = "disabled";' not in n or '"okay"' in n:
            bad.append(lbl + ":status")
    for lbl in SYSCONS:
        n = node(voter, lbl)
        if "#clock-cells" in n:  # syscon, not a provider
            bad.append(lbl + ":cells")
        if 'status = "disabled";' not in n or '"okay"' in n:
            bad.append(lbl + ":status")
    if clocks.count("mediatek,hardware-voter =") != 2:
        bad.append("voter:count")
    for lbl in ("apmixedsys_clk", "topckgen_clk"):
        if "mediatek,hardware-voter = <&hw_ccf>;" not in node(
                clocks, lbl):
            bad.append("voter:target:" + lbl)
    for lbl in PROVIDERS + SYSCONS:
        if not re.search(r"&" + lbl + r" \{\s*status = \"disabled\";",
                         rodin):
            bad.append(lbl + ":rodin-redisable")
    return bad


class TestClkProvidersOrder(unittest.TestCase):
    def test_include_order_hwccf_before_clocks_before_consumers(self):
        self.assertLess(RODIN.index('#include "mt6899.dtsi"'),
                        RODIN.index('#include "mt6899-clocks.dtsi"'))
        self.assertLess(RODIN.index('#include "mt6899-clocks.dtsi"'),
                        RODIN.index('#include "mt6899-i2c-spi.dtsi"'))
        self.assertIn('#include "mt6899-hw-ccf-voter.dtsi"', SOC)

    def test_providers_syscons_disabled_and_redisabled(self):
        self.assertEqual(violations(), [])

    def test_binding_forbids_voter_off_topckgen_apmixed(self):
        self.assertIn("mediatek,hardware-voter: false", BIND)
        self.assertIn("mediatek,mt6899-topckgen", BIND)
        for lbl in ("infra_infracfg_ao_reg_clk", "pericfg_ao_clk"):
            self.assertNotIn("hardware-voter", node(CLOCKS, lbl))
        for lbl in ("topckgen_clk", "apmixedsys_clk"):
            self.assertIn("mediatek,hardware-voter = <&hw_ccf>;",
                          node(CLOCKS, lbl))

    def test_no_consumer_clocks_phandle_to_syscon(self):
        for f in D.glob("mt6899*.dts*"):
            txt = strip(f.read_text())
            self.assertNotRegex(
                txt, r"clocks = <&(hw_ccf|mm_hw_ccf)\b", f.name)

    def test_probe_order_fail_closed(self):
        # apmixed resolves voter before registering any PLL
        self.assertLess(APM.index("mtk_clk_get_hwv_regmap"),
                        APM.index("mtk_clk_register_plls(&pdev"))
        # topckgen defers before alloc/register/provider
        self.assertIn("mt6899_top_parents_registered(void)\n{\n\treturn false;",
                      TOP)
        self.assertLess(TOP.index("-EPROBE_DEFER"),
                        TOP.index("mtk_alloc_clk_data"))
        self.assertLess(TOP.index("mtk_alloc_clk_data"),
                        TOP.index("of_clk_add_hw_provider"))

    def test_mutations_fail_closed(self):
        flip = CLOCKS.replace('status = "disabled";',
                              'status = "okay";', 1)
        self.assertTrue(violations(clocks=flip))
        voter2 = CLOCKS.replace(
            "#clock-cells = <1>;",
            "#clock-cells = <1>;\n\t\t\tmediatek,hardware-voter = <&mm_hw_ccf>;",
            1)
        self.assertIn("voter:count", violations(clocks=voter2))
        no_mm = re.sub(r"&mm_hw_ccf \{[^}]*\};", "", RODIN)
        self.assertIn("mm_hw_ccf:rodin-redisable",
                      violations(rodin=no_mm))


if __name__ == "__main__":
    unittest.main()
