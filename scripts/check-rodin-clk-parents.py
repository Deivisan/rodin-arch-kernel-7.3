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
APM = PF / "drivers/clk/mediatek/clk-mt6899-apmixedsys.c"
HDR = PF / "include/dt-bindings/clock/mt6899-clk.h"
DTSI = PF / "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"
SOC = PF / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
BIND = PF / "Documentation/devicetree/bindings/clock/mediatek,mt6899-clock.yaml"

# (id-macro, nome, pai, mult, div) vendor top_divs[] via patches 0026/0057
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
BLOCKED_PARENTS = set()  # lane10: ulposc vendor-verbatim, osc_* descritos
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

fails = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


# Ordem dos pais = valor do campo HW do mux: reordenar troca o pai
# selecionado sem mudar o conjunto. Listas exatas (vendor, clk-mt6899.c).
EXPECTED_PARENTS = {
    "axi_parents": ["tck_26m_mx9_ck", "osc_d20", "osc_d8", "osc_d4",
                    "mainpll_d4_d4", "mainpll_d7_d2"],
    "peri_faxi_parents": ["tck_26m_mx9_ck", "mainpll_d7_d8", "mainpll_d5_d8",
                          "osc_d8", "mainpll_d7_d4", "mainpll_d5_d4",
                          "mainpll_d4_d4", "mainpll_d7_d2"],
    "bus_aximem_parents": ["tck_26m_mx9_ck", "osc_d20", "osc_d4",
                           "mainpll_d7_d2", "mainpll_d5_d2",
                           "mainpll_d4_d2", "mainpll_d6"],
    "atb_parents": ["tck_26m_mx9_ck", "mainpll_d5_d2",
                    "mainpll_d4_d2", "mainpll_d6"],
    "cirq_parents": ["tck_26m_mx9_ck", "osc_d20", "mainpll_d7_d4"],
    "efuse_parents": ["tck_26m_mx9_ck", "osc_d20"],
    "mcu_l3gic_parents": ["tck_26m_mx9_ck", "osc_d8",
                          "mainpll_d4_d4", "mainpll_d7_d2"],
    "tl_parents": ["tck_26m_mx9_ck", "mainpll_d7_d4",
                   "mainpll_d6_d4", "mainpll_d4_d4"],
    "mfg_ref_parents": ["tck_26m_mx9_ck", "mainpll_d7_d2"],
    "mfg_eb_parents": ["tck_26m_mx9_ck", "mainpll_d7_d2",
                       "mainpll_d6_d2", "mainpll_d5_d2"],
    "uart_parents": ["tck_26m_mx9_ck", "univpll_d6_d8", "univpll_d6_d4",
                     "univpll_d6_d2"],
    "spi0_b_parents": ["tck_26m_mx9_ck", "univpll_d6_d4", "univpll_d5_d4",
                       "mainpll_d4_d4", "univpll_d4_d4", "mainpll_d6_d2",
                       "univpll_192m_ck", "univpll_d6_d2"],
}
# (id, nome, pais, reg, set, clr, shift, width, upd-shift) exatos
EXPECTED_MUXES = [
    ("CLK_TOP_AXI_SEL", "axi_sel", "axi_parents", "CLK_CFG_0",
     "CLK_CFG_0_SET", "CLK_CFG_0_CLR", 0, 3, "TOP_MUX_AXI_SHIFT"),
    ("CLK_TOP_P_FAXI_SEL", "peri_faxi_sel", "peri_faxi_parents", "CLK_CFG_0",
     "CLK_CFG_0_SET", "CLK_CFG_0_CLR", 8, 3, "TOP_MUX_PERI_FAXI_SHIFT"),
    ("CLK_TOP_U_FAXI_SEL", "ufs_faxi_sel", "peri_faxi_parents", "CLK_CFG_0",
     "CLK_CFG_0_SET", "CLK_CFG_0_CLR", 16, 3, "TOP_MUX_UFS_FAXI_SHIFT"),
    ("CLK_TOP_PEXTP_FAXI_SEL", "pextp_faxi_sel", "peri_faxi_parents",
     "CLK_CFG_0", "CLK_CFG_0_SET", "CLK_CFG_0_CLR", 24, 3,
     "TOP_MUX_PEXTP_FAXI_SHIFT"),
    ("CLK_TOP_BUS_AXIMEM_SEL", "bus_aximem_sel", "bus_aximem_parents",
     "CLK_CFG_1", "CLK_CFG_1_SET", "CLK_CFG_1_CLR", 0, 3,
     "TOP_MUX_BUS_AXIMEM_SHIFT"),
    ("CLK_TOP_ATB_SEL", "atb_sel", "atb_parents", "CLK_CFG_3",
     "CLK_CFG_3_SET", "CLK_CFG_3_CLR", 16, 2, "TOP_MUX_ATB_SHIFT"),
    ("CLK_TOP_CIRQ_SEL", "cirq_sel", "cirq_parents", "CLK_CFG_3",
     "CLK_CFG_3_SET", "CLK_CFG_3_CLR", 24, 2, "TOP_MUX_CIRQ_SHIFT"),
    ("CLK_TOP_EFUSE_SEL", "efuse_sel", "efuse_parents", "CLK_CFG_4",
     "CLK_CFG_4_SET", "CLK_CFG_4_CLR", 0, 1, "TOP_MUX_EFUSE_SHIFT"),
    ("CLK_TOP_MCU_L3GIC_SEL", "mcu_l3gic_sel", "mcu_l3gic_parents",
     "CLK_CFG_4", "CLK_CFG_4_SET", "CLK_CFG_4_CLR", 8, 2,
     "TOP_MUX_MCU_L3GIC_SHIFT"),
    ("CLK_TOP_MCU_INFRA_SEL", "mcu_infra_sel", "bus_aximem_parents",
     "CLK_CFG_4", "CLK_CFG_4_SET", "CLK_CFG_4_CLR", 16, 3,
     "TOP_MUX_MCU_INFRA_SHIFT"),
    ("CLK_TOP_TL_SEL", "tl_sel", "tl_parents", "CLK_CFG_5",
     "CLK_CFG_5_SET", "CLK_CFG_5_CLR", 0, 2, "TOP_MUX_TL_SHIFT"),
    ("CLK_TOP_MFG_REF_SEL", "mfg_ref_sel", "mfg_ref_parents", "CLK_CFG_5",
     "CLK_CFG_5_SET", "CLK_CFG_5_CLR", 24, 1, "TOP_MUX_MFG_REF_SHIFT"),
    ("CLK_TOP_MFGSC_REF_SEL", "mfgsc_ref_sel", "mfg_ref_parents", "CLK_CFG_6",
     "CLK_CFG_6_SET", "CLK_CFG_6_CLR", 0, 1, "TOP_MUX_MFGSC_REF_SHIFT"),
    ("CLK_TOP_MFG_EB_SEL", "mfg_eb_sel", "mfg_eb_parents", "CLK_CFG_6",
     "CLK_CFG_6_SET", "CLK_CFG_6_CLR", 8, 2, "TOP_MUX_MFG_EB_SHIFT"),
    ("CLK_TOP_UART_SEL", "uart_sel", "uart_parents", "CLK_CFG_6",
     "CLK_CFG_6_SET", "CLK_CFG_6_CLR", 16, 2, "TOP_MUX_UART_SHIFT"),
]
APMIXED_OUTPUTS = ["apll2", "apll1", "emipll2", "msdcpll", "emipll",
                   "adsppll", "mainpll", "univpll", "mmpll", "imgpll",
                   "tvdpll"]
# Raizes dos fatores: fixed-clocks vendor em mt6899.dtsi (nome = no,
# sem clock-output-names) + PLLs HW-voter do apmixedsys.
EXPECTED_ROOTS = {"clk26m": 26000000, "ulposc": 520000000}

for p in (SRC, APM, HDR, DTSI, SOC, BIND):
    check(p.is_file() and p.stat().st_size > 0, f"existe nao-vazio: {p.name}")
if fails:
    sys.exit(1)


def _strip_comments(src):
    # Passe unico, na ordem do compilador: remover /* */ antes
    # de // escondia codigo ATIVO entre "// /*" e "// */"
    # (ex.: FACTOR duplicado passava nas contagens, fail-open),
    # e // dentro de string/char nao e comentario (ex.:
    # "http://" -- por isso o YAML nao passa por aqui).
    out, i, quote = [], 0, None
    while i < len(src):
        c = src[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < len(src):
                out.append(src[i + 1]); i += 2; continue
            if c == quote or c == "\n":
                quote = None
            i += 1; continue
        if src.startswith("//", i):
            j = src.find("\n", i)
            i = len(src) if j < 0 else j
            continue
        if src.startswith("/*", i):
            j = src.find("*/", i + 2)
            end = len(src) if j < 0 else j + 2
            # Preserva as quebras de linha: as regexes ancoradas
            # em ^...$ nao podem ver linhas coladas pelo strip.
            out.append("\n" * src.count("\n", i, end))
            i = end
            continue
        if c in "\"'":
            quote = c
        out.append(c); i += 1
    return "".join(out)


text = SRC.read_text()
apm = _strip_comments(APM.read_text())
hdr = _strip_comments(HDR.read_text())
dtsi = _strip_comments(DTSI.read_text())
soc = _strip_comments(SOC.read_text())
bind = BIND.read_text()
code = _strip_comments(text)

# --- fatores: conjunto exato, sem osc/ulposc, sem rate inventado ---
factors = {(m, n, par, int(a), int(b)) for m, n, par, a, b in re.findall(
    r'FACTOR\((CLK_TOP_\w+),\s*"([^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)\)', code)}
check(factors == EXPECTED_FACTORS,
      f"21 fatores exatos vendor top_divs (extra={sorted(factors-EXPECTED_FACTORS)} "
      f"faltando={sorted(EXPECTED_FACTORS-factors)})")
check({n for _, n, par, _, _ in factors if par == "ulposc"}
      == {"osc_d4", "osc_d8", "osc_d20"},
      "osc_d4/d8/d20 exatos sobre ulposc (lane10 vendor)")
check(not re.search(r"520000000|26000000|192000000|clk_hw_register_fixed|"
                    r"\.rate\s*=|CLK_FIXED", code),
      "nenhum rate literal/fixed-clock inventado no codigo")
check(all(b > 0 and a == 1 for *_, a, b in factors), "mult=1 div>0 em todos")
# Conjunto nao ve duplicata: FACTOR repetido registra o mesmo
# id/nome duas vezes (2o registro sobrescreve/falha no provider).
_factor_list = re.findall(
    r'FACTOR\((CLK_TOP_\w+),\s*"([^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)\)',
    code)
check(len(_factor_list) == 21
      and len({f[0] for f in _factor_list}) == 21
      and len({f[1] for f in _factor_list}) == 21,
      f"21 FACTOR sem duplicata de id/nome ({len(_factor_list)})")
# Valores absolutos dos regs de mux/update: as tuplas so pinam os
# NOMES das macros; CLK_CFG_0 0x10->0x20 (trio coerente +4/+8)
# passava em parents/rates/unittest e mudava o pai selecionado
# em HW. Pin exato vendor + sem #define duplicado (ultimo vence).
EXPECTED_CFG_DEFS = {
    "CLK_CFG_UPDATE": 0x0004, "CLK_CFG_UPDATE1": 0x0008,
    "CLK_CFG_0": 0x0010,
    "CLK_CFG_0_SET": 0x0014, "CLK_CFG_0_CLR": 0x0018,
    "CLK_CFG_1": 0x0020, "CLK_CFG_1_SET": 0x0024,
    "CLK_CFG_1_CLR": 0x0028, "CLK_CFG_3": 0x0040,
    "CLK_CFG_3_SET": 0x0044, "CLK_CFG_3_CLR": 0x0048,
    "CLK_CFG_4": 0x0050, "CLK_CFG_4_SET": 0x0054,
    "CLK_CFG_4_CLR": 0x0058, "CLK_CFG_5": 0x0060,
    "CLK_CFG_5_SET": 0x0064, "CLK_CFG_5_CLR": 0x0068,
    "CLK_CFG_6": 0x0070, "CLK_CFG_6_SET": 0x0074,
    "CLK_CFG_6_CLR": 0x0078, "CLK_CFG_7": 0x0080,
    "CLK_CFG_7_SET": 0x0084, "CLK_CFG_7_CLR": 0x0088,
    "CLK_CFG_8": 0x0090, "CLK_CFG_8_SET": 0x0094,
    "CLK_CFG_8_CLR": 0x0098, "HWV_CG_3_SET": 0x0018,
    "HWV_CG_3_CLR": 0x001c, "HWV_CG_3_DONE": 0x1c0c,
    "HWV_CG_4_SET": 0x0020, "HWV_CG_4_CLR": 0x0024,
    "HWV_CG_4_DONE": 0x1c10, "HWV_CG_5_SET": 0x0028,
    "HWV_CG_5_CLR": 0x002c, "HWV_CG_5_DONE": 0x1c14,
    "CKSTA_REG": 0x0230, "CKSTA_REG1": 0x0234,
}
# Sem ancora de fim de linha, "0x0010+0x0010" captura so o
# prefixo 0x0010 e compila 0x0020 (CLK_CFG_1): toda captura
# numerica de #define abaixo ancora no fim da linha
# (comentario final ok; expressao/sufixo/continuacao nao).
_cfg_defs = re.findall(r"#define (CLK_CFG\w+|HWV_CG_\d\w+|CKSTA_REG\d?)\s+"
                       r"(0x[0-9a-fA-F]+)[ \t]*(?:/\*.*\*/|//.*)?$", code, re.M)
check(len(_cfg_defs) == len(EXPECTED_CFG_DEFS)
      and {k: int(v, 16) for k, v in _cfg_defs} == EXPECTED_CFG_DEFS,
      f"defines CLK_CFG/HWV_CG_3-5/CKSTA exatos sem duplicata ({_cfg_defs})")
# Conjunto colapsa duplicata: FACTOR repetido registraria o
# mesmo id 2x sem mudar o set. Contagem bruta + macros extras.
check(code.count("FACTOR(CLK_TOP_") == 21,
      f"21 linhas FACTOR brutas, sem duplicata ({code.count('FACTOR(CLK_TOP_')})")
check(code.count("MUX_CLR_SET_UPD(") == 15
      and not re.search(r"(?<!\w)(?:GATE|MUX|MUX_GATE|DIV)\(", code),
      "sem gate/mux/div extra fora das tuplas pinadas")
# Offsets sao valores, nao so nomes nas tuplas: trocar
# CLK_CFG_6/HWV/CKSTA/PLL_CON* muda o HW sem tocar pai/div.
def _offsets(src):
    return {k: int(v, 16) for k, v in
            re.findall(r"#define (\w+)\s+(0x[0-9a-fA-F]+)"
                       r"[ \t]*(?:/\*.*\*/|//.*)?$", src, re.M)}
check(_offsets(code) == EXPECTED_CFG_DEFS,
    f"offsets topckgen exatos ({_offsets(code)})")
check(_offsets(apm) == {
    "AP_PLL_CON3": 0xc, "APLL1_TUNER_CON0": 0x40,
    "APLL2_TUNER_CON0": 0x44, "APLL1_CON0": 0x328, "APLL1_CON1": 0x32c,
    "APLL1_CON2": 0x330, "APLL2_CON0": 0x33c, "APLL2_CON1": 0x340,
    "APLL2_CON2": 0x344, "MSDCPLL_CON0": 0x360, "MSDCPLL_CON1": 0x364,
    "EMIPLL_CON0": 0x3b0, "EMIPLL_CON1": 0x3b4, "EMIPLL2_CON0": 0x3c0,
    "EMIPLL2_CON1": 0x3c4, "ADSPPLL_CON0": 0x380, "ADSPPLL_CON1": 0x384,
    "TVDPLL_CON0": 0x248, "TVDPLL_CON1": 0x24c, "UNIVPLL_CON0": 0x308,
    "UNIVPLL_CON1": 0x30c, "MAINPLL_CON0": 0x350, "MAINPLL_CON1": 0x354,
    "IMGPLL_CON0": 0x370, "IMGPLL_CON1": 0x374, "MMPLL_CON0": 0x3a0,
    "MMPLL_CON1": 0x3a4, "HWV_CG_9_SET": 0x48, "HWV_CG_9_CLR": 0x4c,
    "HWV_CG_9_DONE": 0x1c24, "PLL_EN": 0x914, "PLL_EN_SET": 0x918,
    "PLL_EN_CLR": 0x91c},
    "offsets apmixedsys exatos (33, incl. CG_9/PLL_EN)")
# Tuplas PLL completas: id<->nome<->reg/pcw/en_bit pareados.
# Presenca solta de ".id = CLK_APMIXED_MAINPLL" nao pega
# pcw_reg trocado main<->univ nem en_bit errado.
_hwv = re.findall(
    r"\.id = (CLK_APMIXED_\w+),\s*\.name = \"(\w+)\",\s*"
    r"\.reg = (\w+),\s*\.flags = (\w+),.*?\.pd_reg = (\w+),.*?"
    r"\.pcw_reg = (\w+),.*?\.pll_en_bit = (\d+),", apm, re.S)
check(_hwv == [
    ("CLK_APMIXED_MAINPLL", "mainpll", "MAINPLL_CON0", "PLL_AO",
     "MAINPLL_CON1", "MAINPLL_CON1", "8"),
    ("CLK_APMIXED_UNIVPLL", "univpll", "UNIVPLL_CON0", "0",
     "UNIVPLL_CON1", "UNIVPLL_CON1", "3"),
    ("CLK_APMIXED_MMPLL", "mmpll", "MMPLL_CON0", "0",
     "MMPLL_CON1", "MMPLL_CON1", "7"),
    ("CLK_APMIXED_IMGPLL", "imgpll", "IMGPLL_CON0", "0",
     "IMGPLL_CON1", "IMGPLL_CON1", "10"),
    ("CLK_APMIXED_TVDPLL", "tvdpll", "TVDPLL_CON0", "0",
     "TVDPLL_CON1", "TVDPLL_CON1", "4")],
    f"5 PLLs HW-voter id/nome/reg/pd/pcw/en_bit exatos ({_hwv})")
_setclr = [tuple(a.strip() for a in m.split(","))
           for m in re.findall(
               r"PLL_SETCLR_MT6899\((CLK_APMIXED_.*?)\)\s*,", apm, re.S)]
check(_setclr == [
    ("CLK_APMIXED_APLL2", '"apll2"', "APLL2_CON0", "0", "0",
     "APLL2_CON1", "APLL2_TUNER_CON0", "AP_PLL_CON3", "5",
     "APLL2_CON2", "32"),
    ("CLK_APMIXED_APLL1", '"apll1"', "APLL1_CON0", "1", "0",
     "APLL1_CON1", "APLL1_TUNER_CON0", "AP_PLL_CON3", "0",
     "APLL1_CON2", "32"),
    ("CLK_APMIXED_EMIPLL2", '"emipll2"', "EMIPLL2_CON0", "2",
     "PLL_AO", "EMIPLL2_CON1", "0", "0", "0", "EMIPLL2_CON1", "22"),
    ("CLK_APMIXED_MSDCPLL", '"msdcpll"', "MSDCPLL_CON0", "5",
     "0", "MSDCPLL_CON1", "0", "0", "0", "MSDCPLL_CON1", "22"),
    ("CLK_APMIXED_EMIPLL", '"emipll"', "EMIPLL_CON0", "9",
     "PLL_AO", "EMIPLL_CON1", "0", "0", "0", "EMIPLL_CON1", "22"),
    ("CLK_APMIXED_ADSPPLL", '"adsppll"', "ADSPPLL_CON0", "14",
     "0", "ADSPPLL_CON1", "0", "0", "0", "ADSPPLL_CON1", "22")],
    f"6 PLLs setclr tuplas completas exatas ({_setclr})")

# --- ids do header: exatos, unicos, dentro de NR_CLK, spi27 hole ---
ids = {k: int(v) for k, v in re.findall(
    r"#define (CLK_TOP_\w+)\s+(\d+)[ \t]*(?:/\*.*\*/|//.*)?$", hdr, re.M)}
check(ids == EXPECTED_IDS, f"ids CLK_TOP exatos ({ids})")
check(len(set(ids.values())) == len(ids), "ids unicos")
check(all(v < ids["CLK_TOP_NR_CLK"] for k, v in ids.items()
          if k != "CLK_TOP_NR_CLK"), "ids < CLK_TOP_NR_CLK=245")
check(ids.get("CLK_TOP_SPI0_BCLK_SEL") == 27,
      "id27 spi0 HW-voter lane16 (nunca plain)")
# Dict colapsa #define duplicado (ultimo vence): redefinir id
# antes do valor certo escapava. Contagem bruta == unicos.
_defines = re.findall(r"#define (CLK_(?:TOP|APMIXED)_\w+)\s+\d+"
                      r"[ \t]*(?:/\*.*\*/|//.*)?$", hdr, re.M)
check(len(_defines) == len(set(_defines)),
      f"sem #define de id duplicado no header ({len(_defines)})")
_apm_ids = {k: int(v) for k, v in
            re.findall(r"#define (CLK_APMIXED_\w+)\s+(\d+)"
                       r"[ \t]*(?:/\*.*\*/|//.*)?$", hdr, re.M)}
check(_apm_ids == {"CLK_APMIXED_APLL2": 0, "CLK_APMIXED_APLL1": 1,
                   "CLK_APMIXED_EMIPLL2": 2, "CLK_APMIXED_MSDCPLL": 3,
                   "CLK_APMIXED_EMIPLL": 4, "CLK_APMIXED_ADSPPLL": 5,
                   "CLK_APMIXED_MAINPLL": 6, "CLK_APMIXED_UNIVPLL": 7,
                   "CLK_APMIXED_MMPLL": 8, "CLK_APMIXED_IMGPLL": 9,
                   "CLK_APMIXED_TVDPLL": 10, "CLK_APMIXED_NR_CLK": 11},
      f"ids CLK_APMIXED exatos, ordem=ABI output-names ({_apm_ids})")

# --- pais dos muxes = fatores + bloqueados, nada alem ---
arrays = re.findall(r"static const char \* const (\w+_parents)\[\] = \{(.*?)\};",
                    code, re.S)
parents = {name: re.findall(r'"([^"]+)"', body) for name, body in arrays}
check(parents == EXPECTED_PARENTS,
      f"pais exatos e na ordem HW do mux ({parents})")
unique = {p for v in parents.values() for p in v}
factor_names = {n for _, n, *_ in factors}
check(unique <= factor_names | BLOCKED_PARENTS and BLOCKED_PARENTS <= unique,
      f"pais dos muxes cobertos por fatores+bloqueados (extra={sorted(unique-factor_names-BLOCKED_PARENTS)})")
check(len(unique) == 21, f"21 pais unicos plain+spi0 ({len(unique)})")
# fatores fora dos muxes plain sao os pais so-do-spi0 (HW-voter, id27 hole)
check(factor_names - unique == set(),
      f"nenhum fator reservado pos lane16 ({sorted(factor_names-unique)})")

# --- muxes: 15 plain (boot-fabric 0010), largura cobre pais, sem overlap ---
muxes = [(a, b, c, d, e, f, int(g), int(h), i) for a, b, c, d, e, f, g, h, i
         in re.findall(
             r"MUX_CLR_SET_UPD\((CLK_TOP_\w+), \"(\w+)\",\s*(\w+_parents),\s*"
             r"(\w+),\s*(\w+),\s*(\w+),\s*(\d+),\s*(\d+),\s*CLK_CFG_UPDATE,\s*(\w+)\)",
             code)]
check(muxes == EXPECTED_MUXES,
      f"muxes plain exatos reg/set/clr/shift/width/upd, spi0 fora ({muxes})")
# spi0..7_b_sel: 8 tuplas HW-voter (CG_3/4/5, fenc), nunca plain;
# tuplas campo/gate/update/cksta exatas em check-mt6899-clk-spi-hwv.py
check(code.count("MUX_GATE_HWV_FENC_CLR_SET_UPD(") == 8
      and all(f'"spi{i}_b_sel"' in code for i in range(8)),
      "spi0..7_b_sel HW-voter x8 (ids 27..34, nunca plain)")
# Tuplas HWV completas exatas (campo/gate/update/fenc): delegar
# so ao checker spi deixava mutante gate/fenc passar aqui.
_hwv_tuples = re.findall(
    r"MUX_GATE_HWV_FENC_CLR_SET_UPD\((CLK_TOP_SPI\d_BCLK_SEL),\s*"
    r'"(spi\d_b_sel)", spi0_b_parents,\s*'
    r"(CLK_CFG_\d), (CLK_CFG_\d_SET), (CLK_CFG_\d_CLR),\s*"
    r"(HWV_CG_\d_DONE), (HWV_CG_\d_SET), (HWV_CG_\d_CLR),\s*"
    r"(\d+), (\d+), (\d+), (CLK_CFG_UPDATE1?),\s*"
    r"(TOP_MUX_SPI\d_BCLK_SHIFT), (CKSTA_REG1?), (\d+)\)", code)
check(_hwv_tuples == [
    ("CLK_TOP_SPI0_BCLK_SEL", "spi0_b_sel", "CLK_CFG_6", "CLK_CFG_6_SET",
     "CLK_CFG_6_CLR", "HWV_CG_3_DONE", "HWV_CG_3_SET", "HWV_CG_3_CLR",
     "24", "3", "31", "CLK_CFG_UPDATE", "TOP_MUX_SPI0_BCLK_SHIFT",
     "CKSTA_REG", "4"),
    ("CLK_TOP_SPI1_BCLK_SEL", "spi1_b_sel", "CLK_CFG_7", "CLK_CFG_7_SET",
     "CLK_CFG_7_CLR", "HWV_CG_4_DONE", "HWV_CG_4_SET", "HWV_CG_4_CLR",
     "0", "3", "7", "CLK_CFG_UPDATE", "TOP_MUX_SPI1_BCLK_SHIFT",
     "CKSTA_REG", "3"),
    ("CLK_TOP_SPI2_BCLK_SEL", "spi2_b_sel", "CLK_CFG_7", "CLK_CFG_7_SET",
     "CLK_CFG_7_CLR", "HWV_CG_4_DONE", "HWV_CG_4_SET", "HWV_CG_4_CLR",
     "8", "3", "15", "CLK_CFG_UPDATE", "TOP_MUX_SPI2_BCLK_SHIFT",
     "CKSTA_REG", "2"),
    ("CLK_TOP_SPI3_BCLK_SEL", "spi3_b_sel", "CLK_CFG_7", "CLK_CFG_7_SET",
     "CLK_CFG_7_CLR", "HWV_CG_4_DONE", "HWV_CG_4_SET", "HWV_CG_4_CLR",
     "16", "3", "23", "CLK_CFG_UPDATE", "TOP_MUX_SPI3_BCLK_SHIFT",
     "CKSTA_REG", "1"),
    ("CLK_TOP_SPI4_BCLK_SEL", "spi4_b_sel", "CLK_CFG_7", "CLK_CFG_7_SET",
     "CLK_CFG_7_CLR", "HWV_CG_4_DONE", "HWV_CG_4_SET", "HWV_CG_4_CLR",
     "24", "3", "31", "CLK_CFG_UPDATE1", "TOP_MUX_SPI4_BCLK_SHIFT",
     "CKSTA_REG1", "31"),
    ("CLK_TOP_SPI5_BCLK_SEL", "spi5_b_sel", "CLK_CFG_8", "CLK_CFG_8_SET",
     "CLK_CFG_8_CLR", "HWV_CG_5_DONE", "HWV_CG_5_SET", "HWV_CG_5_CLR",
     "0", "3", "7", "CLK_CFG_UPDATE1", "TOP_MUX_SPI5_BCLK_SHIFT",
     "CKSTA_REG1", "30"),
    ("CLK_TOP_SPI6_BCLK_SEL", "spi6_b_sel", "CLK_CFG_8", "CLK_CFG_8_SET",
     "CLK_CFG_8_CLR", "HWV_CG_5_DONE", "HWV_CG_5_SET", "HWV_CG_5_CLR",
     "8", "3", "15", "CLK_CFG_UPDATE1", "TOP_MUX_SPI6_BCLK_SHIFT",
     "CKSTA_REG1", "29"),
    ("CLK_TOP_SPI7_BCLK_SEL", "spi7_b_sel", "CLK_CFG_8", "CLK_CFG_8_SET",
     "CLK_CFG_8_CLR", "HWV_CG_5_DONE", "HWV_CG_5_SET", "HWV_CG_5_CLR",
     "16", "3", "23", "CLK_CFG_UPDATE1", "TOP_MUX_SPI7_BCLK_SHIFT",
     "CKSTA_REG1", "28")],
    f"8 tuplas spi HWV campo/gate/update/fenc exatas ({_hwv_tuples})")
# Bits de update (CLK_CFG_UPDATE) sao valores, nao so nomes de
# macro nas tuplas: colisao faz um mux disparar o update do
# outro. Exatos, distintos e dentro de 32 bits.
upd_bits = {k: int(v) for k, v in re.findall(
    r"#define (TOP_MUX_\w+_SHIFT)\s+(\d+)[ \t]*(?:/\*.*\*/|//.*)?$", code, re.M)}
check(upd_bits == {"TOP_MUX_AXI_SHIFT": 0, "TOP_MUX_PERI_FAXI_SHIFT": 1,
                   "TOP_MUX_UFS_FAXI_SHIFT": 2,
                   "TOP_MUX_PEXTP_FAXI_SHIFT": 3,
                   "TOP_MUX_BUS_AXIMEM_SHIFT": 4,
                   "TOP_MUX_ATB_SHIFT": 14, "TOP_MUX_CIRQ_SHIFT": 15,
                   "TOP_MUX_EFUSE_SHIFT": 16,
                   "TOP_MUX_MCU_L3GIC_SHIFT": 17,
                   "TOP_MUX_MCU_INFRA_SHIFT": 18,
                   "TOP_MUX_TL_SHIFT": 20, "TOP_MUX_MFG_REF_SHIFT": 23,
                   "TOP_MUX_MFGSC_REF_SHIFT": 24,
                   "TOP_MUX_MFG_EB_SHIFT": 25,
                   "TOP_MUX_UART_SHIFT": 26,
                   "TOP_MUX_SPI0_BCLK_SHIFT": 27,
                   "TOP_MUX_SPI1_BCLK_SHIFT": 28,
                   "TOP_MUX_SPI2_BCLK_SHIFT": 29,
                   "TOP_MUX_SPI3_BCLK_SHIFT": 30,
                   "TOP_MUX_SPI4_BCLK_SHIFT": 0,
                   "TOP_MUX_SPI5_BCLK_SHIFT": 1,
                   "TOP_MUX_SPI6_BCLK_SHIFT": 2,
                   "TOP_MUX_SPI7_BCLK_SHIFT": 3},
      f"bits de update TOP_MUX_* exatos ({upd_bits})")
# spi4..7 disparam em CLK_CFG_UPDATE1, o resto em CLK_CFG_UPDATE:
# distinto dentro de cada registrador, nao globalmente.
_upd0 = [upd_bits[k] for k in ("TOP_MUX_AXI_SHIFT",
         "TOP_MUX_PERI_FAXI_SHIFT", "TOP_MUX_UFS_FAXI_SHIFT",
         "TOP_MUX_PEXTP_FAXI_SHIFT", "TOP_MUX_BUS_AXIMEM_SHIFT",
         "TOP_MUX_ATB_SHIFT", "TOP_MUX_CIRQ_SHIFT",
         "TOP_MUX_EFUSE_SHIFT", "TOP_MUX_MCU_L3GIC_SHIFT",
         "TOP_MUX_MCU_INFRA_SHIFT", "TOP_MUX_TL_SHIFT",
         "TOP_MUX_MFG_REF_SHIFT", "TOP_MUX_MFGSC_REF_SHIFT",
         "TOP_MUX_MFG_EB_SHIFT", "TOP_MUX_UART_SHIFT",
         "TOP_MUX_SPI0_BCLK_SHIFT", "TOP_MUX_SPI1_BCLK_SHIFT",
         "TOP_MUX_SPI2_BCLK_SHIFT", "TOP_MUX_SPI3_BCLK_SHIFT")]
_upd1 = [upd_bits[f"TOP_MUX_SPI{i}_BCLK_SHIFT"] for i in range(4, 8)]
check(len(set(_upd0)) == 19 and len(set(_upd1)) == 4
      and all(0 <= v < 32 for v in upd_bits.values()),
      "bits de update distintos por registrador UPDATE/UPDATE1")
# CLK_CFG_6 carrega uart (16/2) + spi0 (24/3) + gate spi0 (31):
# o loop de overlap abaixo so ve os muxes plain, entao o campo
# HW-voter entra aqui explicitamente.
_cfg6 = [(0, 1, "mfgsc_ref_sel"), (8, 2, "mfg_eb_sel"),
         (16, 2, "uart_sel"), (24, 3, "spi0_b_sel"), (31, 1, "spi0 gate")]
check(all(a + wa <= b or b + wb <= a
          for i, (a, wa, _n) in enumerate(_cfg6)
          for b, wb, _m in _cfg6[i + 1:]),
      "CLK_CFG_6: mfgsc 0/1, mfg_eb 8/2, uart 16/2, spi0 24/3, gate 31")
fields = {}
for cid, name, parr, reg, _set, _clr, shift, width, _upd in muxes:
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

# --- raizes dos fatores existem com o nome que o pai referencia ---
for root, freq in EXPECTED_ROOTS.items():
    m = re.search(rf"\b{root}: {root} \{{(.*?)\}};", soc, re.S)
    check(m is not None and 'compatible = "fixed-clock";' in m.group(1)
          and f"clock-frequency = <{freq}>;" in m.group(1)
          and "clock-output-names" not in m.group(1),
          f"raiz {root} fixed-clock vendor {freq} sem rename")
check({par for _, _, par, _, _ in factors}
      == set(EXPECTED_ROOTS) | {"mainpll", "univpll"},
      "pais dos fatores so clk26m/ulposc/mainpll/univpll")
for pll, macro in (("mainpll", "CLK_APMIXED_MAINPLL"),
                   ("univpll", "CLK_APMIXED_UNIVPLL")):
    check(apm.count(f'.name = "{pll}"') == 1
          and f".id = {macro}," in apm,
          f"raiz {pll} registrada pelo apmixedsys ({macro})")

# --- DTS: tudo disabled por no, apmixed com voter, sem flip ---
check(dtsi.count('status = "disabled";') == 7, "7 nos disabled no clocks.dtsi")
check('status = "okay"' not in dtsi, "nenhum status okay")
for compat in ("mediatek,mt6899-topckgen",
               "mediatek,mt6899-infra_infracfg_ao_reg",
               "mediatek,mt6899-apmixedsys",
               "mediatek,mt6899-pericfg_ao",
               "mediatek,mt6899-mmsys0", "mediatek,mt6899-mmsys1",
               "mediatek,mt6899-ovlsys_config"):
    node = dtsi[dtsi.find(f'compatible = "{compat}"'):]
    first = re.search(r'status = "(\w+)";', node)
    check(node and first is not None and first.group(1) == "disabled"
          and first.start() < 1200,
          f"{compat} disabled no proprio no")
check(dtsi.count("mediatek,hardware-voter = <&hw_ccf>;") == 2,
      "hardware-voter so topckgen+apmixedsys (raizes main/univ)")
out = re.search(r"clock-output-names = ([^;]+);", dtsi)
check(out is not None
      and re.findall(r'"([^"]+)"', out.group(1)) == APMIXED_OUTPUTS,
      "clock-output-names apmixed exatos na ordem CLK_APMIXED_*")

# --- binding: status obrigatorio disabled, saidas 11, apmixed exige ---
check(re.search(r"^  status:\n    const: disabled$", bind, re.M) is not None
      and re.search(r"^required:\n(?:  (?:- .+|#.*)\n)*  - status$", bind, re.M)
      is not None,
      "binding exige status (sem status = okay implicito, proibido)")
# items list of 11 consts pins length; min/maxItems redundant and
# rejected by dt-doc-validate meta-schema (items.yaml).
_items = re.search(r"  clock-output-names:\n    items:\n"
                   r"((?:      - const: \w+\n)+)", bind)
check(_items is not None
      and re.findall(r"const: (\w+)", _items.group(1))
      == APMIXED_OUTPUTS
      and "minItems:" not in bind.split("clock-output-names:")[1]
      .split("description:")[0],
      "binding clock-output-names exatamente 11 consts")
check(re.search(r"const: mediatek,mt6899-apmixedsys\n    then:\n"
                r"      required:\n        - clock-output-names", bind)
      is not None,
      "binding apmixedsys exige clock-output-names")

print(f"\n{'FAIL' if fails else 'PASS'}: {len(fails)} falhas")
sys.exit(1 if fails else 0)
