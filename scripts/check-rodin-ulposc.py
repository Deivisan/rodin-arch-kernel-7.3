#!/usr/bin/env python3
"""Checker lane 10 ulposc MT6899 (fail-closed, NAO-FLASHABLE, HW=0).

Uso: check-rodin-ulposc.py [raiz-do-staging]
Raiz contem path-final/{drivers,include,arch}. Exit 0 = PASS.
Prova vendor (kernel_device_modules-6.6, local build machine leitura):
mt6899.dts:1724-1728 ulposc fixed-clock 520000000 sem
clock-output-names; clk-mt6899.c:569-580 osc_d4/d8/d20
pai "ulposc" div 4/8/20; mt6899-clk.h:176/181/184/186 ids.
"""
import math
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
PF = ROOT if (ROOT / "drivers/clk/mediatek/clk-mt6899.c").exists() else ROOT / "path-final"
SRC = PF / "drivers/clk/mediatek/clk-mt6899.c"
HDR = PF / "include/dt-bindings/clock/mt6899-clk.h"
DTSI = PF / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
CLKS = PF / "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"

EXPECTED_FACTORS = {
    ("CLK_TOP_TCK_26M_MX9", "tck_26m_mx9_ck", "clk26m", 1, 1),
    ("CLK_TOP_MAINPLL_D4_D2", "mainpll_d4_d2", "mainpll", 1, 8),
    ("CLK_TOP_MAINPLL_D4_D4", "mainpll_d4_d4", "mainpll", 1, 16),
    ("CLK_TOP_MAINPLL_D5_D2", "mainpll_d5_d2", "mainpll", 1, 10),
    ("CLK_TOP_MAINPLL_D5_D4", "mainpll_d5_d4", "mainpll", 1, 20),
    ("CLK_TOP_MAINPLL_D5_D8", "mainpll_d5_d8", "mainpll", 1, 40),
    ("CLK_TOP_MAINPLL_D6", "mainpll_d6", "mainpll", 1, 6),
    ("CLK_TOP_MAINPLL_D6_D2", "mainpll_d6_d2", "mainpll", 1, 12),
    ("CLK_TOP_MAINPLL_D6_D4", "mainpll_d6_d4", "mainpll", 1, 24),
    ("CLK_TOP_MAINPLL_D7_D2", "mainpll_d7_d2", "mainpll", 1, 14),
    ("CLK_TOP_MAINPLL_D7_D4", "mainpll_d7_d4", "mainpll", 1, 28),
    ("CLK_TOP_MAINPLL_D7_D8", "mainpll_d7_d8", "mainpll", 1, 56),
    ("CLK_TOP_UNIVPLL_D4_D4", "univpll_d4_d4", "univpll", 1, 16),
    ("CLK_TOP_UNIVPLL_D5_D4", "univpll_d5_d4", "univpll", 1, 20),
    ("CLK_TOP_UNIVPLL_D6_D2", "univpll_d6_d2", "univpll", 1, 12),
    ("CLK_TOP_UNIVPLL_D6_D4", "univpll_d6_d4", "univpll", 1, 24),
    ("CLK_TOP_UNIVPLL_D6_D8", "univpll_d6_d8", "univpll", 1, 48),
    ("CLK_TOP_UNIVPLL_192M", "univpll_192m_ck", "univpll", 1, 13),
    ("CLK_TOP_OSC_D4", "osc_d4", "ulposc", 1, 4),
    ("CLK_TOP_OSC_D8", "osc_d8", "ulposc", 1, 8),
    ("CLK_TOP_OSC_D20", "osc_d20", "ulposc", 1, 20),
}
EXPECTED_IDS = {
    "CLK_TOP_AXI_SEL": 0, "CLK_TOP_P_FAXI_SEL": 1,
    "CLK_TOP_U_FAXI_SEL": 2, "CLK_TOP_PEXTP_FAXI_SEL": 3,
    "CLK_TOP_BUS_AXIMEM_SEL": 4, "CLK_TOP_ATB_SEL": 14,
    "CLK_TOP_CIRQ_SEL": 15, "CLK_TOP_EFUSE_SEL": 16,
    "CLK_TOP_MCU_L3GIC_SEL": 17, "CLK_TOP_MCU_INFRA_SEL": 18,
    "CLK_TOP_TL_SEL": 20, "CLK_TOP_MFG_REF_SEL": 23,
    "CLK_TOP_MFGSC_REF_SEL": 24, "CLK_TOP_MFG_EB_SEL": 25,
    "CLK_TOP_UART_SEL": 26,
    "CLK_TOP_SPI0_BCLK_SEL": 27, "CLK_TOP_SPI1_BCLK_SEL": 28,
    "CLK_TOP_SPI2_BCLK_SEL": 29, "CLK_TOP_SPI3_BCLK_SEL": 30,
    "CLK_TOP_SPI4_BCLK_SEL": 31, "CLK_TOP_SPI5_BCLK_SEL": 32,
    "CLK_TOP_SPI6_BCLK_SEL": 33, "CLK_TOP_SPI7_BCLK_SEL": 34,
    "CLK_TOP_MAINPLL_D4_D2": 116, "CLK_TOP_MAINPLL_D4_D4": 117,
    "CLK_TOP_MAINPLL_D5_D2": 120, "CLK_TOP_MAINPLL_D5_D4": 121,
    "CLK_TOP_MAINPLL_D5_D8": 122, "CLK_TOP_MAINPLL_D6": 123,
    "CLK_TOP_MAINPLL_D6_D2": 124, "CLK_TOP_MAINPLL_D6_D4": 125,
    "CLK_TOP_MAINPLL_D7_D2": 127, "CLK_TOP_MAINPLL_D7_D4": 128,
    "CLK_TOP_MAINPLL_D7_D8": 129, "CLK_TOP_UNIVPLL_D4_D4": 135,
    "CLK_TOP_UNIVPLL_D5_D4": 139, "CLK_TOP_UNIVPLL_D6_D2": 141,
    "CLK_TOP_UNIVPLL_D6_D4": 142, "CLK_TOP_UNIVPLL_D6_D8": 143,
    "CLK_TOP_UNIVPLL_192M": 146, "CLK_TOP_TCK_26M_MX9": 176,
    "CLK_TOP_OSC_D4": 181, "CLK_TOP_OSC_D8": 184, "CLK_TOP_OSC_D20": 186,
    "CLK_TOP_NR_CLK": 245,
}
ULPOSC_HZ = 520000000  # vendor mt6899.dts:1727, nominal (cali SCP nao portada)

fails = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


for p in (SRC, HDR, DTSI, CLKS):
    check(p.is_file() and p.stat().st_size > 0, f"existe nao-vazio: {p.name}")
if fails:
    sys.exit(1)

text, hdr, dtsi, clks = (p.read_text() for p in (SRC, HDR, DTSI, CLKS))
code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
dcode = re.sub(r"/\*.*?\*/", "", dtsi, flags=re.S)

# --- ulposc verbatim: um unico no, freq exata, sem output-names ---
nodes = re.findall(r"ulposc:\s*ulposc\s*\{(.*?)\};", dcode, re.S)
check(len(nodes) == 1, f"exatamente 1 no ulposc ({len(nodes)})")
body = nodes[0] if nodes else ""
check('compatible = "fixed-clock";' in body, "ulposc compatible fixed-clock")
check("#clock-cells = <0>;" in body, "ulposc #clock-cells <0>")
freqs = [int(x) for x in re.findall(r"clock-frequency = <(\d+)>;", body)]
check(freqs == [ULPOSC_HZ], f"ulposc clock-frequency verbatim {freqs}")
check("clock-output-names" not in body,
      "ulposc sem clock-output-names (vendor; nome = no)")
check(dcode.count("520000000") == 1, "520000000 so no no ulposc do dtsi")
# vizinhos vendor intactos (clk26m/clk13m nao renumerados/alterados)
for name, hz in (("clk26m", 26000000), ("clk13m", 13000000)):
    m = re.search(rf"{name}: {name} \{{(.*?)\}};", dcode, re.S)
    check(bool(m) and f"clock-frequency = <{hz}>;" in m.group(1),
          f"{name} intacto {hz}")

# --- fatores: conjunto exato 21, osc sobre ulposc, rates aritmeticas ---
factors = {(m, n, par, int(a), int(b)) for m, n, par, a, b in re.findall(
    r'FACTOR\((CLK_TOP_\w+),\s*"([^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)\)', code)}
check(factors == EXPECTED_FACTORS,
      f"21 fatores exatos (extra={sorted(factors-EXPECTED_FACTORS)} "
      f"faltando={sorted(EXPECTED_FACTORS-factors)})")
osc = {n: b for _, n, par, a, b in factors if par == "ulposc"}
check(osc == {"osc_d4": 4, "osc_d8": 8, "osc_d20": 20},
      f"osc_d4/d8/d20 pai ulposc div 4/8/20 ({osc})")
check({n: ULPOSC_HZ // d for n, d in osc.items()} ==
      {"osc_d4": 130000000, "osc_d8": 65000000, "osc_d20": 26000000},
      "rates nominais osc 130/65/26 MHz (aritmetica, nao medido)")
check(not re.search(r"520000000|clk_hw_register_fixed|\.rate\s*=|CLK_FIXED",
                    code),
      "nenhum rate literal/fixed-clock no .c (freq so no DTS)")

# --- ids verbatim, unicos, spi27 hole, sem ids +1 da serie 0056 ---
ids = {k: int(v) for k, v in re.findall(r"#define (CLK_TOP_\w+)\s+(\d+)", hdr)}
check(ids == EXPECTED_IDS, f"ids CLK_TOP verbatim ({ids})")
check(len(set(ids.values())) == len(ids), "ids unicos")
check(all(v < ids["CLK_TOP_NR_CLK"] for k, v in ids.items()
          if k != "CLK_TOP_NR_CLK"), "ids < CLK_TOP_NR_CLK=245")
check(ids.get("CLK_TOP_SPI0_BCLK_SEL") == 27,
      "id27 spi0 HW-voter lane16 (nunca plain)")
check(ids.get("CLK_TOP_OSC_D4") != 182 and ids.get("CLK_TOP_TCK_26M_MX9") != 177,
      "sem ids derivados +1 (0056/lane03)")

# --- pais dos muxes todos cobertos por fatores (zero bloqueado) ---
arrays = re.findall(r"static const char \* const (\w+_parents)\[\] = \{(.*?)\};",
                    code, re.S)
parents = {name: re.findall(r'"([^"]+)"', body) for name, body in arrays}
check(set(parents) == {"axi_parents", "peri_faxi_parents",
                       "bus_aximem_parents", "atb_parents",
                       "cirq_parents", "efuse_parents",
                       "mcu_l3gic_parents", "tl_parents",
                       "mfg_ref_parents", "mfg_eb_parents",
                       "spi0_b_parents", "uart_parents"},
      f"11 tabelas plain + spi0 HW-voter ({sorted(parents)})")
unique = {p for v in parents.values() for p in v}
factor_names = {n for _, n, *_ in factors}
check(unique <= factor_names,
      f"todos os pais com fator (orfao={sorted(unique-factor_names)})")
check(len(unique) == 21, f"21 pais unicos plain+spi0 ({len(unique)})")
check(factor_names - unique == set(),
      f"nenhum fator reservado pos lane16 ({sorted(factor_names-unique)})")

# --- muxes plain + largura/overlap ---
muxes = re.findall(
    r"MUX_CLR_SET_UPD\((CLK_TOP_\w+), \"(\w+)\",\s*(\w+_parents),\s*"
    r"(\w+),\s*\w+,\s*\w+,\s*(\d+),\s*(\d+),\s*CLK_CFG_UPDATE,\s*(\w+)\)", code)
check([m[1] for m in muxes] == ["axi_sel", "peri_faxi_sel", "ufs_faxi_sel", "pextp_faxi_sel",
       "bus_aximem_sel", "atb_sel", "cirq_sel", "efuse_sel",
       "mcu_l3gic_sel", "mcu_infra_sel", "tl_sel", "mfg_ref_sel",
       "mfgsc_ref_sel", "mfg_eb_sel", "uart_sel"],
      f"muxes plain exatos, spi0 fora ({[m[1] for m in muxes]})")
fields = {}
for cid, name, parr, reg, shift, width, _upd in muxes:
    shift, width = int(shift), int(width)
    n = len(parents.get(parr, []))
    check(cid in ids and width >= math.ceil(math.log2(max(n, 2))),
          f"{name}: id no header e largura {width} cobre {n} pais")
    check(shift + width <= 32, f"{name}: campo dentro de 32 bits")
    for s2, w2 in fields.get(reg, []):
        check(shift + width <= s2 or s2 + w2 <= shift,
              f"{name}: sem overlap em {reg}")
    fields.setdefault(reg, []).append((shift, width))

# --- fail-closed: guarda fechada (main/univ) antes de registro ---
guard = code.find("if (!mt6899_top_parents_registered())")
check("return false;" in code, "guarda segue fechada (return false)")
check(guard != -1 and "-EPROBE_DEFER" in code[guard:guard + 400],
      "probe defere -EPROBE_DEFER na guarda")
for token in ("mtk_alloc_clk_data", "mtk_clk_register_factors",
              "mtk_clk_register_muxes", "of_clk_add_hw_provider"):
    check(0 < guard < code.find(token), f"guarda antes de {token}")
check(not re.search(r"\*/[A-Za-z]", text + hdr),
      "sem */<palavra> fechando comentario (.c/.h)")
check("HW-voter roots disabled" in code,
      "motivo do defer = raizes main/univ, nao ulposc")

# --- DTS clocks: tudo disabled, nenhum okay ---
check(clks.count('status = "disabled";') == 7, "7 nos disabled no clocks.dtsi")
check('status = "okay"' not in clks, "nenhum status okay no clocks.dtsi")
top = clks[clks.find("mediatek,mt6899-topckgen"):]
check('status = "disabled";' in top[:900], "topckgen disabled")
check("mediatek,hardware-voter = <&hw_ccf>;" in clks,
      "apmixedsys mantem hardware-voter")

print(f"\n{'FAIL' if fails else 'PASS'}: {len(fails)} falhas")
sys.exit(1 if fails else 0)
