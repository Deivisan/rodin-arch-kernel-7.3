#!/usr/bin/env python3
"""Checker lane 03 clk parents MT6899 (fail-closed, NAO-FLASHABLE).

Uso: check-rodin-clk-parents.py [raiz-do-staging]
Raiz contem path-final/{drivers,include,arch}. Exit 0 = PASS.
"""
import math
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
PF = ROOT / "path-final" if (ROOT / "path-final").is_dir() else ROOT
SRC = PF / "drivers/clk/mediatek/clk-mt6899.c"
HDR = PF / "include/dt-bindings/clock/mt6899-clk.h"
DTSI = PF / "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"

# (id-macro, nome, pai, mult, div) vendor top_divs[] via patches 0026/0057
EXPECTED_FACTORS = {
    ("CLK_TOP_TCK_26M_MX9", "tck_26m_mx9_ck", "clk26m", 1, 1),
    ("CLK_TOP_MAINPLL_D4_D4", "mainpll_d4_d4", "mainpll", 1, 16),
    ("CLK_TOP_MAINPLL_D5_D4", "mainpll_d5_d4", "mainpll", 1, 20),
    ("CLK_TOP_MAINPLL_D5_D8", "mainpll_d5_d8", "mainpll", 1, 40),
    ("CLK_TOP_MAINPLL_D6_D2", "mainpll_d6_d2", "mainpll", 1, 12),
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
BLOCKED_PARENTS = set()  # lane10: ulposc vendor-verbatim, osc_* descritos
EXPECTED_IDS = {
    "CLK_TOP_AXI_SEL": 0, "CLK_TOP_P_FAXI_SEL": 1, "CLK_TOP_UART_SEL": 26,
    "CLK_TOP_MAINPLL_D4_D4": 117, "CLK_TOP_MAINPLL_D5_D4": 121,
    "CLK_TOP_MAINPLL_D5_D8": 122, "CLK_TOP_MAINPLL_D6_D2": 124,
    "CLK_TOP_MAINPLL_D7_D2": 127, "CLK_TOP_MAINPLL_D7_D4": 128,
    "CLK_TOP_MAINPLL_D7_D8": 129, "CLK_TOP_UNIVPLL_D4_D4": 135,
    "CLK_TOP_UNIVPLL_D5_D4": 139, "CLK_TOP_UNIVPLL_D6_D2": 141,
    "CLK_TOP_UNIVPLL_D6_D4": 142, "CLK_TOP_UNIVPLL_D6_D8": 143,
    "CLK_TOP_UNIVPLL_192M": 146, "CLK_TOP_TCK_26M_MX9": 176,
    "CLK_TOP_OSC_D4": 181, "CLK_TOP_OSC_D8": 184, "CLK_TOP_OSC_D20": 186,
    "CLK_TOP_NR_CLK": 245,
}

fails = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


for p in (SRC, HDR, DTSI):
    check(p.is_file() and p.stat().st_size > 0, f"existe nao-vazio: {p.name}")
if fails:
    sys.exit(1)

text = SRC.read_text()
hdr = HDR.read_text()
dtsi = DTSI.read_text()
code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)

# --- fatores: conjunto exato, sem osc/ulposc, sem rate inventado ---
factors = {(m, n, par, int(a), int(b)) for m, n, par, a, b in re.findall(
    r'FACTOR\((CLK_TOP_\w+),\s*"([^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)\)', code)}
check(factors == EXPECTED_FACTORS,
      f"17 fatores exatos vendor top_divs (extra={sorted(factors-EXPECTED_FACTORS)} "
      f"faltando={sorted(EXPECTED_FACTORS-factors)})")
check({n for _, n, par, _, _ in factors if par == "ulposc"}
      == {"osc_d4", "osc_d8", "osc_d20"},
      "osc_d4/d8/d20 exatos sobre ulposc (lane10 vendor)")
check(not re.search(r"520000000|26000000|192000000|clk_hw_register_fixed|"
                    r"\.rate\s*=|CLK_FIXED", code),
      "nenhum rate literal/fixed-clock inventado no codigo")
check(all(b > 0 and a == 1 for *_, a, b in factors), "mult=1 div>0 em todos")

# --- ids do header: exatos, unicos, dentro de NR_CLK, spi27 hole ---
ids = {k: int(v) for k, v in re.findall(r"#define (CLK_TOP_\w+)\s+(\d+)", hdr)}
check(ids == EXPECTED_IDS, f"ids CLK_TOP exatos ({ids})")
check(len(set(ids.values())) == len(ids), "ids unicos")
check(all(v < ids["CLK_TOP_NR_CLK"] for k, v in ids.items()
          if k != "CLK_TOP_NR_CLK"), "ids < CLK_TOP_NR_CLK=245")
check("CLK_TOP_SPI0_BCLK_SEL" not in ids, "id27 spi0 segue hole (HW-voter)")

# --- pais dos muxes = fatores + bloqueados, nada alem ---
arrays = re.findall(r"static const char \* const (\w+_parents)\[\] = \{(.*?)\};",
                    code, re.S)
parents = {name: re.findall(r'"([^"]+)"', body) for name, body in arrays}
check(set(parents) == {"axi_parents", "peri_faxi_parents", "uart_parents"},
      f"3 tabelas de pais, sem spi0 plain ({sorted(parents)})")
unique = {p for v in parents.values() for p in v}
factor_names = {n for _, n, *_ in factors}
check(unique <= factor_names | BLOCKED_PARENTS and BLOCKED_PARENTS <= unique,
      f"pais dos muxes cobertos por fatores+bloqueados (extra={sorted(unique-factor_names-BLOCKED_PARENTS)})")
check(len(unique) == 13, f"13 pais unicos nos 3 muxes plain ({len(unique)})")
# fatores fora dos muxes plain sao os pais so-do-spi0 (HW-voter, id27 hole)
check(factor_names - unique == {"mainpll_d6_d2", "univpll_d4_d4",
                                "univpll_d5_d4", "univpll_192m_ck"},
      f"4 fatores reservados ao spi0 HW-voter ({sorted(factor_names-unique)})")

# --- muxes: 3 plain, largura cobre pais, sem overlap ---
muxes = re.findall(
    r"MUX_CLR_SET_UPD\((CLK_TOP_\w+), \"(\w+)\", (\w+_parents),\s*"
    r"(\w+), \w+, \w+,\s*(\d+), (\d+), CLK_CFG_UPDATE, (\w+)\)", code)
check([m[1] for m in muxes] == ["axi_sel", "peri_faxi_sel", "uart_sel"],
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

# --- fail-closed: guarda fechada antes de qualquer registro ---
guard = code.find("if (!mt6899_top_parents_registered())")
check("return false;" in code, "guarda de pais fechada (return false)")
check(guard != -1 and "-EPROBE_DEFER" in code[guard:guard + 400],
      "probe defere -EPROBE_DEFER na guarda")
for token in ("mtk_alloc_clk_data", "mtk_clk_register_factors",
              "mtk_clk_register_muxes", "of_clk_add_hw_provider"):
    check(0 < guard < code.find(token), f"guarda antes de {token}")

# --- API real 7.3 (clk-mux.h), nao a do skeleton consolidado ---
check('#include "clk-mux.h"' in code and "DEFINE_SPINLOCK(mt6899_top_lock)" in code,
      "include clk-mux.h + spinlock proprios")
check(re.search(r"mtk_clk_register_muxes\(dev, top_muxes, ARRAY_SIZE\(top_muxes\),\s*"
                r"dev->of_node, &mt6899_top_lock,\s*clk_data\)", code) is not None,
      "register_muxes(dev,muxes,n,of_node,lock,data) API real")
check("mtk_clk_mux_ops" not in code and "ioremap" not in code,
      "sem API inventada do skeleton (mtk_clk_mux_ops/ioremap)")
check(re.search(r"mtk_clk_register_factors\(top_divs, ARRAY_SIZE\(top_divs\),\s*"
                r"clk_data\)", code) is not None, "register_factors(top_divs)")

# --- unwind em ordem reversa, sem double-unregister ---
probe = code[code.find("clk_mt6899_top_probe"):]
check("goto free_clk_data;" in probe and "goto unregister_factors;" in probe
      and "goto unregister_muxes;" in probe, "labels de unwind presentes")
check(probe.find("unregister_muxes:") < probe.find("unregister_factors:")
      < probe.find("free_clk_data:"), "unwind muxes -> fatores -> free")

# --- DTS: tudo disabled, apmixed com voter, topckgen sem flip ---
check(dtsi.count('status = "disabled";') == 4, "4 nos disabled no clocks.dtsi")
check('status = "okay"' not in dtsi, "nenhum status okay")
top = dtsi[dtsi.find("mediatek,mt6899-topckgen"):]
check('status = "disabled";' in top[:300], "topckgen disabled")
check("mediatek,hardware-voter = <&hw_ccf>;" in dtsi,
      "apmixedsys mantem hardware-voter (raizes main/univ)")

print(f"\n{'FAIL' if fails else 'PASS'}: {len(fails)} falhas")
sys.exit(1 if fails else 0)
