#!/usr/bin/env python3
"""Gate clk rates/divisores MT6899 (fail-closed, NAO-FLASHABLE, HW=0).

Complemento a check-rodin-clk-parents.py (pais/mux/raizes): aqui so
a aritmetica de rates do provider real, que aquele gate nao cobre:

  1. divisor codificado no nome == div do FACTOR
     (mainpll_d5_d8 -> 5*8=40, osc_d20 -> 20); unica excecao
     univpll_192m_ck (nome e rate-alvo, div 13);
  2. prefixo do nome == pai (mainpll_* sobre mainpll etc.);
  3. rates nominais das raizes fixed-clock (clk26m/ulposc do
     mt6899.dtsi) dividem exatas: tck=26M, osc=130/65/26M;
  4. PLLs apmixedsys: fmin/fmax exatos, toda entrada usa as
     macros (sem override literal), pcw nao invade pd_shift;
  5. intervalo de rate de cada fator main/univ dentro de
     [fmin,fmax]/div, monotonico no div; univpll_192m implica
     pai de 192*13=2496 MHz dentro de [fmin,fmax] -- aritmetica
     de consistencia, NAO rate medido (HW=0).

Uso: check-rodin-clk-rates.py [raiz]  (raiz com ou sem path-final/)
Exit 0 = PASS.
"""
import math
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
PF = ROOT / "path-final" if (ROOT / "path-final").is_dir() else ROOT
TOP = PF / "drivers/clk/mediatek/clk-mt6899.c"
APM = PF / "drivers/clk/mediatek/clk-mt6899-apmixedsys.c"
SOC = PF / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"

FMIN, FMAX = 1500 * 10**6, 3800 * 10**6
# nome -> (pai, div, rate nominal Hz ou None se pai e PLL nao medido)
EXPECTED = {
    "tck_26m_mx9_ck": ("clk26m", 1, 26_000_000),
    "osc_d4": ("ulposc", 4, 130_000_000),
    "osc_d8": ("ulposc", 8, 65_000_000),
    "osc_d20": ("ulposc", 20, 26_000_000),
}
ROOT_RATES = {"clk26m": 26_000_000, "clk13m": 13_000_000,
              "ulposc": 520_000_000}

fails = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


for p in (TOP, APM, SOC):
    check(p.is_file() and p.stat().st_size > 0, f"existe nao-vazio: {p.name}")
if fails:
    sys.exit(1)

top = re.sub(r"/\*.*?\*/", "", TOP.read_text(), flags=re.S)
apm = re.sub(r"/\*.*?\*/", "", APM.read_text(), flags=re.S)
soc = SOC.read_text()

factors = {n: (par, int(a), int(b)) for _m, n, par, a, b in re.findall(
    r'FACTOR\((CLK_TOP_\w+),\s*"([^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)\)',
    top)}
check(len(factors) == 17, f"17 fatores top_divs ({len(factors)})")
check(all(mult == 1 for _par, mult, _d in factors.values()),
      "mult=1 em todos (rate = pai/div, sem escala escondida)")

# --- 1+2: nome codifica pai e divisor ---
for name, (par, _mult, div) in sorted(factors.items()):
    if name == "univpll_192m_ck":
        check(par == "univpll" and div == 13,
              "univpll_192m_ck: excecao unica, pai univpll div 13")
        continue
    m = re.fullmatch(r"(mainpll|univpll)_d(\d+)_d(\d+)", name)
    if m:
        check(par == m.group(1) and div == int(m.group(2)) * int(m.group(3)),
              f"{name}: pai {par} div {div} == {m.group(2)}*{m.group(3)}")
        continue
    m = re.fullmatch(r"osc_d(\d+)", name)
    if m:
        check(par == "ulposc" and div == int(m.group(1)),
              f"{name}: pai ulposc div {div} == sufixo")
        continue
    check(name == "tck_26m_mx9_ck" and par == "clk26m" and div == 1,
          f"{name}: tck sobre clk26m div 1 (unico sem sufixo _d)")

# --- 3: raizes fixed-clock e rates nominais exatas ---
for root, freq in ROOT_RATES.items():
    m = re.search(rf"\b{root}: {root} \{{(.*?)\}};", soc, re.S)
    check(m is not None and f"clock-frequency = <{freq}>;" in m.group(1),
          f"raiz {root} = {freq} Hz no mt6899.dtsi")
check(ROOT_RATES["clk26m"] == 2 * ROOT_RATES["clk13m"],
      "clk26m == 2*clk13m (timer 13M coerente)")
for name, (par, div, rate) in EXPECTED.items():
    got = factors.get(name)
    check(got == (par, 1, div) and ROOT_RATES[par] % div == 0
          and ROOT_RATES[par] // div == rate,
          f"{name}: {ROOT_RATES[par]}/{div} = {rate} Hz exato")
check(EXPECTED["osc_d20"][2] == EXPECTED["tck_26m_mx9_ck"][2],
      "osc_d20 == tck_26m_mx9_ck == 26 MHz (fallback axi identico)")

# --- 4: bounds e layout pcw/pd dos PLLs apmixedsys ---
check(re.search(r"#define MT6899_PLL_FMAX\s+\(3800UL \* MHZ\)", apm)
      is not None and re.search(r"#define MT6899_PLL_FMIN\s+\(1500UL \* MHZ\)",
                                apm) is not None,
      "fmin/fmax = 1500/3800 MHz exatos")
check(re.search(r"#define MT6899_INTEGER_BITS\s+8\b", apm) is not None,
      "pcwibits = 8 (parte inteira do pcw)")
# 5 HW-voter literais + macro PLL_SETCLR (6 entradas) = 11 PLLs;
# nenhum .fmin/.fmax com literal fora das macros.
check(apm.count(".fmax = MT6899_PLL_FMAX,") == 6
      and apm.count(".fmin = MT6899_PLL_FMIN,") == 6,
      "fmin/fmax so via macro (5 HW-voter + 1 macro setclr)")
check(not re.search(r"\.(?:fmin|fmax)\s*=\s*\d", apm),
      "nenhum override literal de fmin/fmax")
hwv = re.findall(r"\.name = \"(\w+)\",.*?\.pd_shift = (\d+),.*?"
                 r"\.pcw_shift = (\d+),\s*\.pcwbits = (\d+),", apm, re.S)
check([h[0] for h in hwv] == ["mainpll", "univpll", "mmpll", "imgpll",
                              "tvdpll"],
      f"5 PLLs HW-voter na ordem ({[h[0] for h in hwv]})")
for name, pd, pcw_shift, pcwbits in hwv:
    pd, pcw_shift, pcwbits = int(pd), int(pcw_shift), int(pcwbits)
    check(pcw_shift == 0 and pcwbits == 22 and pcw_shift + pcwbits <= pd,
          f"{name}: pcw [0,22) nao invade pd_shift {pd} "
          f"(fracionario {pcwbits - 8} bits)")
setclr = re.findall(r"PLL_SETCLR_MT6899\(CLK_APMIXED_\w+, \"(\w+)\","
                    r"[^;]*?,\s*(\d+)\)", apm, re.S)
check([s[0] for s in setclr] == ["apll2", "apll1", "emipll2", "msdcpll",
                                 "emipll", "adsppll"]
      and [int(s[1]) for s in setclr] == [32, 32, 22, 22, 22, 22],
      f"6 PLLs setclr, pcwbits apll=32 resto=22 ({setclr})")
check(".pd_shift = 24," in apm and ".pcw_shift = 0," in apm,
      "macro setclr: pd_shift 24 / pcw_shift 0")
for ops in ("mt6899_pll_ops", "mt6899_hwv_pll_ops"):
    body = re.search(rf"struct clk_ops {ops} = \{{(.*?)\}};", apm, re.S)
    check(body is not None
          and all(f".{f} = mtk_pll_{f}," in body.group(1)
                  for f in ("recalc_rate", "determine_rate", "set_rate")),
          f"{ops}: recalc/determine/set_rate reais (sem stub de rate)")

# --- 5: intervalos de rate dos fatores sobre PLL nao medido ---
for par in ("mainpll", "univpll"):
    rows = sorted((div, name) for name, (p, _m, div) in factors.items()
                   if p == par)
    check(len(rows) == (7 if par == "mainpll" else 6),
          f"{par}: {len(rows)} fatores")
    prev = None
    for div, name in rows:
        lo, hi = math.ceil(FMIN / div), FMAX // div
        check(0 < lo <= hi, f"{name}: rate em [{lo}, {hi}] Hz (div {div})")
        if prev is not None:
            check(hi <= prev, f"{name}: teto monotonico vs div menor")
        prev = hi
implied = 192_000_000 * factors["univpll_192m_ck"][2]
check(implied == 2_496_000_000 and FMIN <= implied <= FMAX,
      "univpll_192m_ck: pai implicado 2496 MHz dentro de [fmin,fmax] "
      "(consistencia, nao medido)")

print(f"\n{'FAIL' if fails else 'PASS'}: {len(fails)} falhas")
sys.exit(1 if fails else 0)
