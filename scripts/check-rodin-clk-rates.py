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
     macros (sem override literal), pd_shift=24/pcw [0,22)
     exatos, pcwibits so via macro e .ops pinado por PLL;
  5. intervalo de rate de cada fator main/univ dentro de
     [fmin,fmax]/div, monotonico no div; univpll_192m implica
     pai de 192*13=2496 MHz dentro de [fmin,fmax] -- aritmetica
     de consistencia, NAO rate medido (HW=0);
  6. pai dos PLLs: nenhum override (parent_name/clocks=) --
     o pai e o clk26m de 26 MHz por nome (convencao clk-pll
     upstream, fora desta arvore); pcw inteiro p/ [fmin,fmax]
     sobre 26 MHz cabe nos 8 bits, passo fracionario exato, e
     o pos-divisor pd (2 bits em pd_shift, /1../4) alarga o
     piso de saida p/ fmin/(4*div) e forca pd=0 no 192m;
  7. tuplas PLL exatas (id/nome/reg/flags/pd_reg/pcw_reg/
     en_bit) + valores dos #define de reg: pd e o pos-divisor
     e pcw define o rate, mas pd_reg/pcw_reg/en_bit trocados
     (ex. mainpll lendo UNIVPLL_CON1) passavam sem pin.

Uso: check-rodin-clk-rates.py [raiz]  (raiz com ou sem path-final/)
Exit 0 = PASS.
"""
import math
import re
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
PF = ROOT / "path-final" if (ROOT / "path-final").is_dir() else ROOT
TOP = PF / "drivers/clk/mediatek/clk-mt6899.c"
APM = PF / "drivers/clk/mediatek/clk-mt6899-apmixedsys.c"
SOC = PF / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
CLOCKS = PF / "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"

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


for p in (TOP, APM, SOC, CLOCKS):
    check(p.is_file() and p.stat().st_size > 0, f"existe nao-vazio: {p.name}")
if fails:
    sys.exit(1)

top = re.sub(r"/\*.*?\*/", "", TOP.read_text(), flags=re.S)
apm = re.sub(r"/\*.*?\*/", "", APM.read_text(), flags=re.S)
soc = SOC.read_text()
clocks = CLOCKS.read_text()

factors = {n: (par, int(a), int(b)) for _m, n, par, a, b in re.findall(
    r'FACTOR\((CLK_TOP_\w+),\s*"([^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)\)',
    top)}
check(len(factors) == 21, f"21 fatores top_divs ({len(factors)})")
# Dict por nome colapsa FACTOR duplicado (mesmo id 2x).
check(top.count("FACTOR(CLK_TOP_") == 21,
      f"21 linhas FACTOR brutas, sem duplicata ({top.count('FACTOR(CLK_TOP_')})")
check(all(mult == 1 for _par, mult, _d in factors.values()),
      "mult=1 em todos (rate = pai/div, sem escala escondida)")

# --- 1+2: nome codifica pai e divisor ---
for name, (par, _mult, div) in sorted(factors.items()):
    if name == "univpll_192m_ck":
        check(par == "univpll" and div == 13,
              "univpll_192m_ck: excecao unica, pai univpll div 13")
        continue
    m = re.fullmatch(r"(mainpll|univpll)_d(\d+)", name)
    if m:
        check(par == m.group(1) and div == int(m.group(2)),
              f"{name}: pai {par} div {div} == {m.group(2)}")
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
# Search acha a 1a definicao: "#undef + #define FMAX 9999"
# depois do pin mantinha o texto 3800 e mudava o fmax real de
# todos os PLLs (ultima definicao vence, sem warning com
# #undef). Idem FMIN e INTEGER_BITS (pcwibits/fracionario).
check(all(len(re.findall(rf"^#\s*define\s+{m}\b", apm, re.M)) == 1
          and not re.search(rf"^#\s*undef\s+{m}\b", apm, re.M)
          for m in ("MT6899_PLL_FMAX", "MT6899_PLL_FMIN",
                    "MT6899_INTEGER_BITS")),
      "fmin/fmax/pcwibits: #define unico, sem #undef/redefinicao")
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
    # pd_shift exato: so "pcw nao invade pd" deixava pd 23..31
    # passar, lendo o pos-divisor /1../4 de bits errados.
    check(pd == 24 and pcw_shift == 0 and pcwbits == 22,
          f"{name}: pd_shift=24 pcw [0,22) exatos "
          f"(pd {pd}, fracionario {pcwbits - 8} bits)")
setclr = re.findall(r"PLL_SETCLR_MT6899\(CLK_APMIXED_\w+, \"(\w+)\","
                    r"[^;]*?,\s*(\d+)\)", apm, re.S)
check([s[0] for s in setclr] == ["apll2", "apll1", "emipll2", "msdcpll",
                                 "emipll", "adsppll"]
      and [int(s[1]) for s in setclr] == [32, 32, 22, 22, 22, 22],
      f"6 PLLs setclr, pcwbits apll=32 resto=22 ({setclr})")
# Dentro da macro, nao substring em qualquer lugar: os 5 literais
# HW-voter satisfaziam o check antigo mesmo com a macro (6 PLLs
# setclr) com pd_shift/pcw_shift errados. Idem pcwibits por
# entrada (so o #define era pinado; .pcwibits=7 muda o
# fracionario 14->15 e o rate recalculado 2x) e .ops por PLL
# (corpos pinados abaixo, atribuicao nao: mainpll com
# mt6899_pll_ops expoe set_rate em PLL CG_9 compartilhado).
_macro = re.search(r"#define PLL_SETCLR_MT6899\(.*?\n}\n", apm, re.S)
_macro_body = _macro.group(0) if _macro else ""
# Tuplas da secao 7 sao extraidas dos CALL SITES: sem pinar o
# mapeamento campo<-parametro DENTRO da macro, trocar
# .pd_reg=_pcw_reg/.pcw_reg=_pd_reg (apll1/2: CON1<->CON2)
# passava com as tuplas intactas e o rate lendo o reg errado.
# Idem ordem dos parametros no cabecalho (call site e posicional)
# e campo duplicado (em C o ultimo inicializador vence).
_macro_flat = re.sub(r"[\s\\]+", " ", _macro_body)
check(bool(_macro_body)
      and "PLL_SETCLR_MT6899(_id, _name, _reg, _en_bit, _flags, "
          "_pd_reg, _tuner_reg, _tuner_en_reg, _tuner_en_bit, "
          "_pcw_reg, _pcwbits)" in _macro_flat
      and all(_macro_body.count(f"{fld} =") == 1
              and f"{fld} = {val}," in _macro_body for fld, val in (
          (".id", "_id"), (".name", "_name"), (".reg", "_reg"),
          (".flags", "_flags"), (".fmax", "MT6899_PLL_FMAX"),
          (".fmin", "MT6899_PLL_FMIN"), (".pd_reg", "_pd_reg"),
          (".pd_shift", "24"), (".tuner_reg", "_tuner_reg"),
          (".tuner_en_reg", "_tuner_en_reg"),
          (".tuner_en_bit", "_tuner_en_bit"),
          (".pcw_reg", "_pcw_reg"), (".pcw_shift", "0"),
          (".pcwbits", "_pcwbits"),
          (".pcwibits", "MT6899_INTEGER_BITS"),
          (".en_reg", "PLL_EN"), (".en_set_reg", "PLL_EN_SET"),
          (".en_clr_reg", "PLL_EN_CLR"),
          (".pll_en_bit", "_en_bit"), (".ops", "&mt6899_pll_ops"))),
      "macro setclr: parametros e campo<-valor exatos na macro "
      "(pd/pcw/fmin/fmax/en/tuner sem troca)")
check(apm.count(".pcwibits = MT6899_INTEGER_BITS,") == 6
      and not re.search(r"\.pcwibits\s*=\s*\d", apm),
      "pcwibits so via MT6899_INTEGER_BITS (5 HW-voter + 1 macro)")
check(apm.count(".ops = &mt6899_hwv_pll_ops,") == 5
      and apm.count(".ops = &mt6899_pll_ops,") == 1,
      "ops por PLL: 5x hwv sem set_rate + 1x plain na macro")
for ops, fields in (("mt6899_pll_ops",
                     ("recalc_rate", "determine_rate", "set_rate")),
                    # CG_9 compartilhado: voter nao arbitra rate
                    ("mt6899_hwv_pll_ops", ("recalc_rate",))):
    body = re.search(rf"struct clk_ops {ops} = \{{(.*?)\}};", apm, re.S)
    check(body is not None
          and all(f".{f} = mtk_pll_{f}," in body.group(1)
                  for f in fields)
          and (ops != "mt6899_hwv_pll_ops"
               or ".set_rate" not in body.group(1)),
          f"{ops}: campos de rate exatos {fields} (hwv sem set_rate)")

# --- 5: intervalos de rate dos fatores sobre PLL nao medido ---
for par in ("mainpll", "univpll"):
    rows = sorted((div, name) for name, (p, _m, div) in factors.items()
                   if p == par)
    check(len(rows) == (11 if par == "mainpll" else 6),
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

# --- 6: pai clk26m dos PLLs, pcw sobre 26 MHz, pos-divisor pd ---
# Sem parent_name no driver e sem clocks= no no apmixedsys, o pai
# de todo PLL e resolvido por nome ("clk26m", convencao do
# clk-pll upstream que nao vive nesta arvore). Qualquer override
# muda a base de TODOS os rates sem tocar fmin/fmax: fail-closed.
check("parent_name" not in apm,
      "apmixedsys sem parent_name (pai clk26m por nome, sem override)")
_apm_node = clocks[clocks.find('compatible = "mediatek,mt6899-apmixedsys"'):]
_apm_node = _apm_node[:_apm_node.find('status = "disabled";')]
check(_apm_node and not re.search(r"(?<!#)clocks\s*=", _apm_node),
      "no apmixedsys sem clocks= (pai nao redirecionado no DTS)")
PARENT = ROOT_RATES["clk26m"]
pcw_lo, pcw_hi = math.ceil(FMIN / PARENT), FMAX // PARENT
check((pcw_lo, pcw_hi) == (58, 146) and 1 <= pcw_lo <= pcw_hi < 2**8,
      f"pcw inteiro p/ [fmin,fmax]/26MHz = [{pcw_lo},{pcw_hi}] "
      "cabe nos 8 bits inteiros")
for pcwbits, frac in ((22, 14), (32, 24)):
    step = Fraction(PARENT, 2**frac)
    check(pcwbits - 8 == frac and step > 0,
          f"pcwbits {pcwbits}: passo fracionario exato {step} Hz "
          f"(~{float(step):.2f} Hz, quantizacao nao-zero)")
check(implied % PARENT == 0 and implied // PARENT == 96
      and pcw_lo <= 96 <= pcw_hi,
      "univpll 2496 MHz = 96*26 MHz exato (pcw fracionario zero)")
# pd: campo de 2 bits em pd_shift=24 (convencao clk-pll), logo
# saida = VCO/{1,2,4}; o intervalo da secao 5 e VCO/div e o piso
# real de saida e fmin/(4*div). pd>=1 no 192m exigiria VCO
# 4992 MHz > fmax, entao esse fator so fecha com pd=0.
check(implied * 2 > FMAX,
      "univpll_192m_ck forca pd=0 (pd>=1 -> VCO 4992 MHz > fmax)")
for par in ("mainpll", "univpll"):
    for div, name in sorted((d, n) for n, (p, _m, d) in factors.items()
                            if p == par):
        lo_out = math.ceil(FMIN / (4 * div))
        check(0 < lo_out <= FMAX // div,
              f"{name}: saida com pd em [{lo_out}, {FMAX // div}] Hz")

# --- 7: tuplas PLL exatas, regs e en_bit (pd=pos-divisor) ---
# Oraculo vendor verbatim da tabela atual; sem ele, trocar
# pd_reg/pcw_reg/en_bit ou o valor de um *_CON0 mantinha
# fmin/fmax/pcwbits e passava (mutantes noite-0012/05).
EXPECTED_APM_DEFS = {
    "AP_PLL_CON3": 0x00c, "APLL1_TUNER_CON0": 0x040,
    "APLL2_TUNER_CON0": 0x044, "APLL1_CON0": 0x328,
    "APLL1_CON1": 0x32c, "APLL1_CON2": 0x330, "APLL2_CON0": 0x33c,
    "APLL2_CON1": 0x340, "APLL2_CON2": 0x344, "MSDCPLL_CON0": 0x360,
    "MSDCPLL_CON1": 0x364, "EMIPLL_CON0": 0x3b0, "EMIPLL_CON1": 0x3b4,
    "EMIPLL2_CON0": 0x3c0, "EMIPLL2_CON1": 0x3c4,
    "ADSPPLL_CON0": 0x380, "ADSPPLL_CON1": 0x384,
    "TVDPLL_CON0": 0x248, "TVDPLL_CON1": 0x24c,
    "UNIVPLL_CON0": 0x308, "UNIVPLL_CON1": 0x30c,
    "MAINPLL_CON0": 0x350, "MAINPLL_CON1": 0x354,
    "IMGPLL_CON0": 0x370, "IMGPLL_CON1": 0x374,
    "MMPLL_CON0": 0x3a0, "MMPLL_CON1": 0x3a4,
    "HWV_CG_9_SET": 0x0048, "HWV_CG_9_CLR": 0x004c,
    "HWV_CG_9_DONE": 0x1c24, "PLL_EN": 0x914,
    "PLL_EN_SET": 0x918, "PLL_EN_CLR": 0x91c,
}
_apm_defs = re.findall(
    r"#define ((?:AP_PLL|APLL\d|MSDCPLL|EMIPLL2?|ADSPPLL|TVDPLL|"
    r"UNIVPLL|MAINPLL|IMGPLL|MMPLL|HWV_CG_9|PLL_EN)\w*)\s+"
    r"(0x[0-9a-fA-F]+)\b", apm)
check(len(_apm_defs) == len(EXPECTED_APM_DEFS)
      and {k: int(v, 16) for k, v in _apm_defs} == EXPECTED_APM_DEFS,
      "defines de reg apmixedsys exatos sem duplicata "
      f"({len(_apm_defs)}/{len(EXPECTED_APM_DEFS)})")
# (id, nome, reg, flags, pd_reg, pcw_reg, en_bit) HW-voter CG_9
EXPECTED_HWv = [
    ("CLK_APMIXED_MAINPLL", "mainpll", "MAINPLL_CON0", "PLL_AO",
     "MAINPLL_CON1", "MAINPLL_CON1", 8),
    ("CLK_APMIXED_UNIVPLL", "univpll", "UNIVPLL_CON0", "0",
     "UNIVPLL_CON1", "UNIVPLL_CON1", 3),
    ("CLK_APMIXED_MMPLL", "mmpll", "MMPLL_CON0", "0",
     "MMPLL_CON1", "MMPLL_CON1", 7),
    ("CLK_APMIXED_IMGPLL", "imgpll", "IMGPLL_CON0", "0",
     "IMGPLL_CON1", "IMGPLL_CON1", 10),
    ("CLK_APMIXED_TVDPLL", "tvdpll", "TVDPLL_CON0", "0",
     "TVDPLL_CON1", "TVDPLL_CON1", 4),
]
_hwv_tuples = [(i, n, r, f, pd, pcw, int(en)) for i, n, r, f, pd, pcw, en
               in re.findall(
                   r"\.id = (CLK_APMIXED_\w+),\s*\.name = \"(\w+)\",\s*"
                   r"\.reg = (\w+),\s*\.flags = (\w+),.*?\.pd_reg = (\w+),"
                   r".*?\.pcw_reg = (\w+),.*?\.pll_en_bit = (\d+),",
                   apm, re.S)]
check(_hwv_tuples == EXPECTED_HWv,
      f"tuplas HW-voter exatas reg/pd/pcw/en_bit ({_hwv_tuples})")
# (id, nome, reg, en_bit, flags, pd_reg, tuner, tuner_en_reg,
#  tuner_en_bit, pcw_reg, pcwbits) PLL_SETCLR (en em PLL_EN)
EXPECTED_SETCLR = [
    ("CLK_APMIXED_APLL2", "apll2", "APLL2_CON0", 0, "0",
     "APLL2_CON1", "APLL2_TUNER_CON0", "AP_PLL_CON3", 5,
     "APLL2_CON2", 32),
    ("CLK_APMIXED_APLL1", "apll1", "APLL1_CON0", 1, "0",
     "APLL1_CON1", "APLL1_TUNER_CON0", "AP_PLL_CON3", 0,
     "APLL1_CON2", 32),
    ("CLK_APMIXED_EMIPLL2", "emipll2", "EMIPLL2_CON0", 2, "PLL_AO",
     "EMIPLL2_CON1", "0", "0", 0, "EMIPLL2_CON1", 22),
    ("CLK_APMIXED_MSDCPLL", "msdcpll", "MSDCPLL_CON0", 5, "0",
     "MSDCPLL_CON1", "0", "0", 0, "MSDCPLL_CON1", 22),
    ("CLK_APMIXED_EMIPLL", "emipll", "EMIPLL_CON0", 9, "PLL_AO",
     "EMIPLL_CON1", "0", "0", 0, "EMIPLL_CON1", 22),
    ("CLK_APMIXED_ADSPPLL", "adsppll", "ADSPPLL_CON0", 14, "0",
     "ADSPPLL_CON1", "0", "0", 0, "ADSPPLL_CON1", 22),
]
_setclr_tuples = [(i, n, r, int(en), f, pd, t, ter, int(teb), pcw,
                   int(bits))
                  for i, n, r, en, f, pd, t, ter, teb, pcw, bits
                  in re.findall(
                      r"PLL_SETCLR_MT6899\((CLK_APMIXED_\w+), \"(\w+)\","
                      r"\s*(\w+), (\d+),\s*(\w+),\s*(\w+), (\w+), (\w+),"
                      r" (\d+), (\w+), (\d+)\)", apm)]
check(_setclr_tuples == EXPECTED_SETCLR,
      f"tuplas PLL_SETCLR exatas reg/pd/pcw/en_bit ({_setclr_tuples})")
# en_bit so colide dentro do grupo (CG_9 vs PLL_EN sao regs
# distintos); reg/pd/pcw de PLLs distintos nao se sobrepoem.
for _label, _rows, _en_idx in (("HW-voter CG_9", _hwv_tuples, 6),
                               ("setclr PLL_EN", _setclr_tuples, 3)):
    _ens = [r[_en_idx] for r in _rows]
    check(len(set(_ens)) == len(_ens)
          and all(0 <= e < 32 for e in _ens),
          f"{_label}: en_bit unicos em [0,32) ({_ens})")
_factor_list = re.findall(
    r'FACTOR\((CLK_TOP_\w+),\s*"([^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)\)',
    top)
check(len(_factor_list) == 21
      and len({f[1] for f in _factor_list}) == 21,
      f"21 FACTOR sem duplicata de nome ({len(_factor_list)})")
# ID<->nome: as secoes 1-5 conferem nome/pai/div, mas o ID era
# descartado -- trocar CLK_TOP_MAINPLL_D6<->CLK_TOP_OSC_D4
# passava e quem pede por ID recebia o divisor/rate do outro
# (mainpll/6 vs ulposc/4=130 MHz). ID e o nome em maiusculas
# sem o sufixo _ck (tck_26m_mx9_ck/univpll_192m_ck).
check(all(f[0] == "CLK_TOP_" + f[1].removesuffix("_ck").upper()
          for f in _factor_list),
      "21 FACTOR: ID == CLK_TOP_<nome> sem _ck (sem troca de ID)")

# --- 8: fonte unica das raizes/pais em TODO o DTS, nao so no
# mt6899.dtsi/clocks.dtsi lidos acima: override &ulposc/&clk26m
# com clock-frequency em outro .dts/.dtsi (ex. mt6899-rodin.dts,
# incluido depois da definicao) muda o rate real -- fixed-clock
# le o no mesclado, ultimo vence -- sem tocar a definicao que as
# secoes 3/6 conferem: osc_* e a base pcw dos PLLs mudavam
# calados. Idem clock-output-names (renomeia raiz/pai resolvido
# por nome) e &apmixedsys_clk com clocks=/clock-output-names
# (pai/nomes mainpll/univpll, estende a secao 6 a todo o DTS).
# Override so de status (rodin.dts hoje) continua permitido.
_dts_dir = PF / "arch/arm64/boot/dts/mediatek"
_dts_files = sorted(p for pat in ("*.dts", "*.dtsi", "*.dtso")
                    for p in _dts_dir.glob(pat)
                    if not p.name.endswith("-shape.dts"))
check(len(_dts_files) >= 25,
      f"varredura DTS completa ({len(_dts_files)} arquivos)")


def _override_bodies(text, label):
    bodies = []
    for m in re.finditer(rf"&{label}\s*\{{", text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        bodies.append(text[m.end():i - 1])
    return bodies


_root_defs = {r: 0 for r in ROOT_RATES}
_bad_overrides = []
for _p in _dts_files:
    _txt = re.sub(r"//[^\n]*", "",
                  re.sub(r"/\*.*?\*/", "", _p.read_text(), flags=re.S))
    for _root in ROOT_RATES:
        _root_defs[_root] += len(re.findall(
            rf"\b{_root}:\s*{_root}\s*\{{", _txt))
        for _body in _override_bodies(_txt, _root):
            if re.search(r"clock-frequency|clock-output-names|"
                         r"compatible\s*=", _body):
                _bad_overrides.append(f"{_p.name}:&{_root}")
    for _body in _override_bodies(_txt, "apmixedsys_clk"):
        if re.search(r"(?<!#)clocks\s*=|clock-output-names|"
                     r"clock-frequency", _body):
            _bad_overrides.append(f"{_p.name}:&apmixedsys_clk")
check(_root_defs == {r: 1 for r in ROOT_RATES},
      f"raizes definidas 1x no DTS inteiro ({_root_defs})")
check(not _bad_overrides,
      f"sem override rate/nome/pai raizes/apmixed ({_bad_overrides})")

print(f"\n{'FAIL' if fails else 'PASS'}: {len(fails)} falhas")
sys.exit(1 if fails else 0)
