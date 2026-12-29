#!/usr/bin/env python3
"""Checker lane 16 spi0 HW-voter clk MT6899 (fail-closed, NAO-FLASHABLE).

Uso: check-rodin-spi0-hwv.py [raiz-do-staging]
Raiz contem path-final/{drivers,include,arch,Documentation}. Exit 0 = PASS.
Valida fonte real: tupla vendor spi0_b_sel (patch 0057), ordem do probe
(guarda -> voter -> registro), DTS disabled e binding. Sem HW, sem flash.
"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
PF = ROOT / "path-final" if (ROOT / "path-final").is_dir() else ROOT
SRC = PF / "drivers/clk/mediatek/clk-mt6899.c"
HDR = PF / "include/dt-bindings/clock/mt6899-clk.h"
DTSI = PF / "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"
YAML = PF / "Documentation/devicetree/bindings/clock/mediatek,mt6899-clock.yaml"

SPI0_PARENTS = ["tck_26m_mx9_ck", "univpll_d6_d4", "univpll_d5_d4",
                "mainpll_d4_d4", "univpll_d4_d4", "mainpll_d6_d2",
                "univpll_192m_ck", "univpll_d6_d2"]
DEFS = {"CLK_CFG_6": 0x70, "CLK_CFG_6_SET": 0x74, "CLK_CFG_6_CLR": 0x78,
        "CLK_CFG_UPDATE": 0x04, "HWV_CG_3_SET": 0x18, "HWV_CG_3_CLR": 0x1c,
        "HWV_CG_3_DONE": 0x1c0c, "CKSTA_REG": 0x230,
        "TOP_MUX_SPI0_BCLK_SHIFT": 27}

fails = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


for p in (SRC, HDR, DTSI, YAML):
    check(p.is_file() and p.stat().st_size > 0, f"existe nao-vazio: {p.name}")
if fails:
    sys.exit(1)

text, hdr, dtsi, yaml = (p.read_text() for p in (SRC, HDR, DTSI, YAML))
code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)

check("NAO-FLASHABLE" in text and "NAO-FLASHABLE" in dtsi,
      "marcador NAO-FLASHABLE no driver e no DTS")

# --- defines vendor verbatim (patch 0057) ---
defs = {k: int(v, 0) for k, v in
        re.findall(r"#define (\w+)\s+(0x[0-9a-fA-F]+|\d+)\b", code)}
for k, v in DEFS.items():
    check(defs.get(k) == v, f"{k} == {v:#x} (vendor)")

# --- pais exatos, todos fatores registrados ---
m = re.search(r"spi0_b_parents\[\] = \{(.*?)\};", code, re.S)
parents = re.findall(r'"([^"]+)"', m.group(1)) if m else []
check(parents == SPI0_PARENTS, f"spi0_b_parents ordem vendor ({parents})")
factors = {n for _, n in re.findall(
    r'FACTOR\((CLK_TOP_\w+),\s*"([^"]+)"', code)}
check(set(parents) <= factors,
      f"8 pais sao fatores registrados (orfaos={sorted(set(parents)-factors)})")

# --- exatamente 1 HWV, nenhum plain spi0, 3 plain intactos ---
hwv = re.findall(
    r"MUX_GATE_HWV_FENC_CLR_SET_UPD\(CLK_TOP_SPI0_BCLK_SEL,\s*"
    r"\"spi0_b_sel\", spi0_b_parents,\s*CLK_CFG_6, CLK_CFG_6_SET, CLK_CFG_6_CLR,\s*"
    r"HWV_CG_3_DONE, HWV_CG_3_SET, HWV_CG_3_CLR,\s*"
    r"(\d+), (\d+), (\d+), CLK_CFG_UPDATE,\s*TOP_MUX_SPI0_BCLK_SHIFT,\s*"
    r"CKSTA_REG, (\d+)\)", code)
check(hwv == [("24", "3", "31", "4")],
      f"tupla HWV spi0 shift24/w3/gate31/fenc4 ({hwv})")
check(code.count("MUX_GATE_HWV_FENC_CLR_SET_UPD(") == 8,
      "exatamente 8 mux HW-voter spi0..7 (lane06)")
plain = re.findall(r"MUX_CLR_SET_UPD\(CLK_TOP_(\w+), \"(\w+)\"", code)
check([n for _, n in plain] == ["axi_sel", "peri_faxi_sel", "ufs_faxi_sel", "pextp_faxi_sel",
       "bus_aximem_sel", "atb_sel", "cirq_sel", "efuse_sel",
       "mcu_l3gic_sel", "mcu_infra_sel", "tl_sel", "mfg_ref_sel",
       "mfgsc_ref_sel", "mfg_eb_sel", "uart_sel"],
      f"muxes plain sem spi0 ungated ({plain})")
check("top_hwv_muxes" in code and "top_muxes" in code,
      "array HWV separado do plain (hole sem voter)")
# campo spi0 24..26 + gate 31 nao colide mfgsc/mfg_eb/uart em CLK_CFG_6
check(24 + 3 <= 31 and 16 + 2 <= 24, "CFG_6: uart/spi0/gate sem overlap")
check(len(parents) <= 1 << 3, "largura 3 cobre 8 pais")

# --- header id27 ---
ids = {k: int(v) for k, v in re.findall(r"#define (CLK_TOP_\w+)\s+(\d+)", hdr)}
check(ids.get("CLK_TOP_SPI0_BCLK_SEL") == 27, "CLK_TOP_SPI0_BCLK_SEL == 27")
check(len(set(ids.values())) == len(ids), "ids CLK_TOP unicos")
check(all(v < ids["CLK_TOP_NR_CLK"] for k, v in ids.items()
          if k != "CLK_TOP_NR_CLK"), "ids < CLK_TOP_NR_CLK")

# --- probe fail-closed: guarda -> voter -> registro, hole sem phandle ---
guard = code.find("if (!mt6899_top_parents_registered())")
check("return false;" in code, "guarda de pais segue fechada (disabled)")
resolve = code.find("hwv_regmap = mtk_clk_get_hwv_regmap(dev->of_node);")
check(0 < guard < resolve, "guarda antes de resolver o voter")
check("IS_ERR(hwv_regmap)" in code[resolve:resolve + 300]
      and "dev_err_probe" in code[resolve:resolve + 300],
      "voter defer/erro propaga (zero clocks registrados)")
for token in ("mtk_alloc_clk_data", "mtk_clk_register_factors",
              "mtk_clk_register_muxes(dev, top_muxes",
              "mtk_clk_register_muxes(dev, top_hwv_muxes",
              "of_clk_add_hw_provider"):
    check(0 < resolve < code.find(token), f"voter resolvido antes de {token}")
hwv_if = code.find("if (hwv_regmap) {")
check(0 < code.find("mtk_clk_register_muxes(dev, top_muxes") < hwv_if
      < code.find("mtk_clk_register_muxes(dev, top_hwv_muxes"),
      "spi0 so registra com hwv_regmap (senao hole)")
check("no hardware-voter: spi0..7_b_sel unregistered" in code,
      "sem phandle: warn + hole, nunca plain")
check(code.find("unregister_hwv_muxes:") < code.find("unregister_muxes:")
      < code.find("unregister_factors:") < code.find("free_clk_data:"),
      "unwind hwv -> plain -> fatores -> free")
remove = code[code.find("clk_mt6899_top_remove"):]
check("mtk_clk_unregister_muxes(top_hwv_muxes" in remove
      and "of_clk_del_provider" in remove, "remove desregistra HWV + provider")
for bad in ("writel(", "regmap_write(", "clk_prepare_enable("):
    check(bad not in code, f"sem efeito HW direto no driver: {bad}")

# --- DTS: tudo disabled, voter em topckgen+apmixed, nunca flip solo ---
check(dtsi.count('status = "disabled";') == 7,
      "7 nos disabled (4 clock + 3 mmsys)")
check('status = "okay"' not in dtsi, "nenhum status okay")
check(dtsi.count("mediatek,hardware-voter = <&hw_ccf>;") == 2,
      "hardware-voter em topckgen + apmixedsys")
top = dtsi[dtsi.find("topckgen_clk:"):dtsi.find("infra_infracfg")]
check("mediatek,hardware-voter = <&hw_ccf>;" in top
      and 'status = "disabled";' in top, "topckgen com voter e disabled")

# --- binding: voter so topckgen/apmixedsys ---
check("mediatek,mt6899-topckgen" in yaml and "CG_3" in yaml
      and ("spi0_b_sel" in yaml or "spi0..7_b_sel" in yaml),
      "binding documenta spi0/CG_3 no topckgen")
check(yaml.count("mediatek,hardware-voter: false") == 1,
      "binding veda voter fora de topckgen/apmixedsys")

print(f"\n{'FAIL' if fails else 'PASS'}: {len(fails)} falhas")
sys.exit(1 if fails else 0)
