#!/usr/bin/env python3
"""orch3-lanes2/02 MIPI: gaps fechados, fail-closed, negativos.

Compila o PLL (dado puro) no host com stubs e exercita fronteiras;
checks de fonte provam Makefile/policy/disabled sem flip.
NAO-FLASHABLE: nada aqui escreve registrador nem liga DTS/config.
"""
import pathlib, subprocess, tempfile, textwrap, unittest

LANE = pathlib.Path(__file__).resolve().parents[1]
# integrated: staging == repo root
BASE = LANE
D = LANE / "drivers/phy/mediatek"
C = (D / "phy-mtk-mipi-dphy-mt6899.c").read_text()
H = (D / "phy-mtk-mipi-dphy-mt6899.h").read_text()
PC = (D / "phy-mtk-mipi-tx-pll-mt6899.c").read_text()
PH = (D / "phy-mtk-mipi-tx-pll-mt6899.h").read_text()
MK = (D / "Makefile.mt6899-mipi-dphy").read_text()
DTSI = (BASE / "arch/arm64/boot/dts/mediatek/mt6899-mipi-dphy.dtsi").read_text()
CFG = (BASE / "arch/arm64/configs/rodin-73-display-touch.config").read_text()

MAIN = r"""
#include <stdio.h>
#include <string.h>
#include "phy-mtk-mipi-tx-pll-mt6899.h"
static int fails;
#define CK(cond) do{ if(!(cond)){ printf("FAIL %s:%d %s\n",__FILE__,__LINE__,#cond); fails++; } }while(0)
int main(void){
    u32 d,p; struct mt6899_mipi_pll_step st[32]; int n,i,ssc=-1,en=-1;
    /* piso/teto/bandas */
    CK(mt6899_mipi_pll_txdiv(124,&d,&p)!=0);
    CK(mt6899_mipi_pll_txdiv(125,&d,&p)==0 && d==16 && p==4);
    CK(mt6899_mipi_pll_txdiv(13260,&d,&p)==0 && d==1 && p==0);
    CK(mt6899_mipi_pll_txdiv(13261,&d,&p)!=0);          /* teto PCW */
    CK(mt6899_mipi_pll_txdiv(20000,&d,&p)!=0);          /* truncava p/ 0x80 */
    CK(mt6899_mipi_pll_txdiv(0xffffffffU,&d,&p)!=0);
    CK(mt6899_mipi_pll_txdiv(1000,0,&p)!=0);
    CK(mt6899_mipi_pll_txdiv(1000,&d,0)!=0);
    /* PCW: conhecido, teto exato 255, negativos */
    CK(mt6899_mipi_pll_pcw(2080,1)==(40U<<24));
    CK((mt6899_mipi_pll_pcw(13260,1)>>24)==255);
    CK(mt6899_mipi_pll_pcw(13261,1)==0);
    CK(mt6899_mipi_pll_pcw(20000,1)==0);
    CK(mt6899_mipi_pll_pcw(124,16)==0);
    CK(mt6899_mipi_pll_pcw(1000,0)==0);
    CK(mt6899_mipi_pll_pcw(1000,3)==0);                 /* txdiv fora das bandas */
    CK(mt6899_mipi_pll_pcw(1000,1)==0);                 /* banda errada p/ rate */
    CK(mt6899_mipi_pll_pcw(125,1)==0);
    CK(mt6899_mipi_pll_pcw_khz(13260000,1)!=0);
    CK(mt6899_mipi_pll_pcw_khz(13260001,1)==0);
    CK(mt6899_mipi_pll_pcw_khz(0xffffffffU,1)==0);      /* overflow nao alcancavel */
    CK(mt6899_mipi_pll_pcw_khz(1500000,1)==0);          /* banda errada */
    /* prepare: ok, SSC off explicito antes do PLL_EN */
    n=mt6899_mipi_pll_prepare_steps(1500,1500000,st,32);
    CK(n==16);
    for(i=0;i<n;i++){
        if(st[i].op==MT6899_PLL_CLEAR && st[i].reg==MT6899_MIPITX_PLL_CON1 &&
           st[i].value==(MT6899_RG_PLL_SDM_SSC_EN|MT6899_RG_PLL_SDM_PCW_CHG)) ssc=i;
        if(st[i].op==MT6899_PLL_SET && st[i].value==MT6899_RG_PLL_EN) en=i;
    }
    CK(ssc>=0 && en>ssc);
    /* prepare negativos */
    CK(mt6899_mipi_pll_prepare_steps(124,0,st,32)<0);
    CK(mt6899_mipi_pll_prepare_steps(13261,0,st,32)<0);
    CK(mt6899_mipi_pll_prepare_steps(1500,2500000,st,32)<0); /* Mbps x kHz divergente */
    CK(mt6899_mipi_pll_prepare_steps(1500,1500999,st,32)==16); /* resto sub-Mbps ok */
    CK(mt6899_mipi_pll_prepare_steps(1500,0,0,32)<0);
    CK(mt6899_mipi_pll_prepare_steps(1500,0,st,0)<0);
    CK(mt6899_mipi_pll_prepare_steps(1500,0,st,4)<0);   /* ENOSPC */
    CK(mt6899_mipi_pll_unprepare_steps(st,32)==6);
    CK(mt6899_mipi_pll_unprepare_steps(0,32)<0);
    printf(fails?"HOST FAIL %d\n":"HOST PASS\n",fails);
    return fails!=0;
}
"""

class TestLane(unittest.TestCase):
    def test_pll_no_orfao(self):
        self.assertIn("phy-mtk-mipi-dphy-mt6899.o", MK)
        self.assertIn("phy-mtk-mipi-tx-pll-mt6899.o", MK)
        self.assertEqual(MK.count("CONFIG_PHY_MTK_MIPI_DPHY_MT6899"), 2)
        self.assertIn('#include "phy-mtk-mipi-tx-pll-mt6899.h"', C)
        self.assertIn("mt6899_mipi_pll_txdiv(rate_mbps", C)

    def test_ssc_impedancia_nao_bool(self):
        self.assertNotIn("bool ssc_n4", H)
        self.assertNotIn("bool impedance_mt6897", H)
        self.assertIn("MT6899_MIPI_SSC_NOT_PORTED_OFF", H + C)
        self.assertIn("MT6899_MIPI_IMPEDANCE_NOT_PORTED", H + C)
        self.assertIn("impedance_refill_required = true", C)
        self.assertIn("mt6899_mipi_tx_validate_policy", C)
        self.assertIn("RG_PLL_SDM_SSC_EN | MT6899_RG_PLL_SDM_PCW_CHG", PC)

    def test_teto_pcw(self):
        self.assertIn("MT6899_MIPI_PLL_MAX_RATE_MBPS\t13260U", PH)
        self.assertIn("NOT a vendor hardware maximum", PH)
        self.assertIn("pcw > 0xffU", PC)

    def test_fail_closed_sem_flip(self):
        self.assertEqual(DTSI.count('status = "disabled"'), 2)
        self.assertNotIn('status = "okay"', DTSI + C + PC)
        self.assertIn("# CONFIG_PHY_MTK_MIPI_DPHY_MT6899 is not set", CFG)
        self.assertGreaterEqual(C.count("return -ENODEV"), 4)
        for banned in ("writel(", "readl(", "devm_ioremap", "clk_prepare_enable"):
            self.assertNotIn(banned, C + PC)

    def test_host_pll(self):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            (td / "linux").mkdir()
            (td / "linux/types.h").write_text(
                "#pragma once\n#include <stdint.h>\n#include <stdbool.h>\n"
                "typedef uint32_t u32;\n")
            (td / "linux/errno.h").write_text("#pragma once\n#define EINVAL 22\n#define ENOSPC 28\n")
            (td / "linux/bits.h").write_text(
                "#pragma once\n#define BIT(nr) (1UL << (nr))\n")
            (td / "linux/export.h").write_text(
                "#pragma once\n#define EXPORT_SYMBOL_GPL(x)\n")
            for f in ("phy-mtk-mipi-tx-pll-mt6899.c",
                      "phy-mtk-mipi-tx-pll-mt6899.h"):
                (td / f).write_text((D / f).read_text())
            (td / "main.c").write_text(MAIN)
            r = subprocess.run(
                ["cc", "-Wall", "-Wextra", "-Werror", "-I", str(td),
                 str(td / "main.c"),
                 str(td / "phy-mtk-mipi-tx-pll-mt6899.c"),
                 "-o", str(td / "t")],
                capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = subprocess.run([str(td / "t")], capture_output=True,
                               text=True, timeout=30)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("HOST PASS", r.stdout)

if __name__ == "__main__":
    unittest.main(verbosity=2)
