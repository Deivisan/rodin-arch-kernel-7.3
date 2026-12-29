#!/usr/bin/env python3
"""Auditoria estatica clk topckgen mt6899 (timeout 60).

Pos lane 03 (clk-parents) + boot-fabric 0010 (15 muxes
plain + 21 fatores top_divs),
lane 10 (ulposc vendor + osc_d4/d8/d20) e lane 16 (spi0_b_sel
MUX_MULT_HWV CG_3, tabela propria, so registra com phandle). A versao lane 01 esperava 4 muxes/4 tabelas/
26 slots/17 pais, bania fixed_factor e exigia ioremap/unwind
pre-fatores -- tudo desatualizado; os pins abaixo sao os
medidos na main, nao relaxamento generico.

Uso: test_topckgen_audit.py [clk-mt6899.c] [worktree]
Sem args: drivers/clk/mediatek/clk-mt6899.c da raiz do repo.
Exit 0 = PASS. Casos negativos sao exercitados pelo runner
mutando copias e esperando exit != 0.
"""
import math
import re
import sys
from pathlib import Path

LANE = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].endswith(".c") else \
    LANE / "drivers/clk/mediatek/clk-mt6899.c"
WT = Path(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[1].endswith(".c") else \
    LANE

fails = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        fails.append(msg)


text = SRC.read_text()

# --- pais: 11 tabelas plain + spi0 HW-voter, exatos ---
arrays = re.findall(r"static const char \* const (\w+_parents)\[\] = \{(.*?)\};",
                    text, re.S)
parents = {name: re.findall(r'"([^"]+)"', body) for name, body in arrays}
check(sorted(parents) == ["atb_parents", "axi_parents",
                          "bus_aximem_parents", "cirq_parents",
                          "efuse_parents", "mcu_l3gic_parents",
                          "mfg_eb_parents", "mfg_ref_parents",
                          "peri_faxi_parents", "spi0_b_parents",
                          "tl_parents", "uart_parents"],
      f"11 tabelas plain + spi0 HW-voter ({sorted(parents)})")
check(parents["spi0_b_parents"] ==
      ["tck_26m_mx9_ck", "univpll_d6_d4", "univpll_d5_d4",
       "mainpll_d4_d4", "univpll_d4_d4", "mainpll_d6_d2",
       "univpll_192m_ck", "univpll_d6_d2"],
      "spi0_b_parents ordem vendor exata (8)")
plain = {k: v for k, v in parents.items() if k != "spi0_b_parents"}
slots = sum(len(v) for v in plain.values())
unique = sorted({p for v in parents.values() for p in v})
check(slots == 48, f"48 slots plain ({slots}) + 8 spi0")
check(unique == ["mainpll_d4_d2", "mainpll_d4_d4", "mainpll_d5_d2",
                 "mainpll_d5_d4", "mainpll_d5_d8", "mainpll_d6",
                 "mainpll_d6_d2", "mainpll_d6_d4", "mainpll_d7_d2",
                 "mainpll_d7_d4", "mainpll_d7_d8", "osc_d20", "osc_d4",
                 "osc_d8", "tck_26m_mx9_ck", "univpll_192m_ck",
                 "univpll_d4_d4", "univpll_d5_d4", "univpll_d6_d2",
                 "univpll_d6_d4", "univpll_d6_d8"],
      f"21 pais unicos exatos ({len(unique)}): {unique}")
check("spi0" not in text.split("top_muxes[]")[1].split("};")[0],
      "spi0_b_sel fora dos muxes plain (so HW-voter id 27)")

tree_src = ""
for rel in ("drivers/clk/mediatek/clk-mt6899-apmixedsys.c",
            "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"):
    tree_src += (WT / rel).read_text()
registered = [p for p in unique if f'"{p}"' in tree_src]
check(not registered,
      f"nenhum pai registrado fora do topckgen (achados: {registered})")
check("mainpll" in tree_src and "univpll" in tree_src,
      "raizes mainpll/univpll existem so como HW-voter holes")

# --- fail-closed no probe, antes de alloc/register ---
guard = text.find("mt6899_top_parents_registered()")
check(guard != -1 and "return false;" in text,
      "guarda de pais presente e fechada (return false)")
check("-EPROBE_DEFER" in text and "dev_err_probe" in text,
      "probe defere com dev_err_probe(-EPROBE_DEFER)")
for token in ("mtk_alloc_clk_data", "mtk_clk_register_factors",
              "mtk_clk_register_muxes", "of_clk_add_hw_provider"):
    check(0 < guard < text.find(token),
          f"guarda antes de {token}")

# --- fatores vendor top_divs: pin exato, sem rate inventado ---
code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
check(not re.search(r"CLK_FIXED|26000000|192000000|520000000|"
                    r"\.rate\s*=|clk_hw_register_fixed", code),
      "nenhum rate literal/fixed-rate inventado no driver")
factors = re.findall(
    r'FACTOR\((CLK_TOP_\w+), "([^"]+)", "([^"]+)", (\d+), (\d+)\)',
    code)
check(len(factors) == 21, f"21 fatores top_divs ({len(factors)})")
check(all(m == "1" and int(d) > 0 for _, _, _, m, d in factors),
      "mult=1 e div>0 em todos os fatores")
check(sorted({root for _, _, root, _, _ in factors}) ==
      ["clk26m", "mainpll", "ulposc", "univpll"],
      "raizes dos fatores exatas (clk26m/mainpll/univpll/ulposc)")
osc = {name: (cid, root, int(div))
       for cid, name, root, _, div in factors if name.startswith("osc_")}
check(osc == {"osc_d4": ("CLK_TOP_OSC_D4", "ulposc", 4),
              "osc_d8": ("CLK_TOP_OSC_D8", "ulposc", 8),
              "osc_d20": ("CLK_TOP_OSC_D20", "ulposc", 20)},
      f"osc_* lane 10 sobre ulposc div 4/8/20 ({osc})")
factor_names = {name for _, name, _, _, _ in factors}
check(set(unique) <= factor_names,
      "21 pais (plain+spi0) cobertos por fatores")
check(sorted(factor_names - set(unique)) == [],
      "nenhum fator reservado/orfao pos lane 16")

# --- muxes: largura cobre pais, campos sem overlap, ids do header ---
hdr = (WT / "include/dt-bindings/clock/mt6899-clk.h").read_text()
ids = dict(re.findall(r"#define (CLK_TOP_\w+)\s+(\d+)", hdr))
check(ids.get("CLK_TOP_NR_CLK") == "245" and len(ids) == 45 and
      ids.get("CLK_TOP_SPI0_BCLK_SEL") == "27",
      f"CLK_TOP_NR_CLK=245, 44 ids + NR (201 holes, {len(ids)} defines)")
check(ids.get("CLK_TOP_TCK_26M_MX9") == "176" and
      ids.get("CLK_TOP_OSC_D4") == "181" and
      ids.get("CLK_TOP_OSC_D8") == "184" and
      ids.get("CLK_TOP_OSC_D20") == "186",
      "ids vendor tck_26m_mx9=176 osc_d4/d8/d20=181/184/186 (lane 10)")
muxes = re.findall(
    r"MUX_CLR_SET_UPD\((CLK_TOP_\w+), \"(\w+)\",\s*(\w+_parents),\s*"
    r"(\w+),\s*\w+,\s*\w+,\s*(\d+),\s*(\d+),\s*CLK_CFG_UPDATE,\s*(\w+)\)", text)
check([name for _, name, *_ in muxes] ==
      ["axi_sel", "peri_faxi_sel", "ufs_faxi_sel", "pextp_faxi_sel",
       "bus_aximem_sel", "atb_sel", "cirq_sel", "efuse_sel",
       "mcu_l3gic_sel", "mcu_infra_sel", "tl_sel", "mfg_ref_sel",
       "mfgsc_ref_sel", "mfg_eb_sel", "uart_sel"],
      f"15 muxes plain exatos ({[name for _, name, *_ in muxes]})")
fields = {}
for cid, name, parr, reg, shift, width, upd in muxes:
    shift, width = int(shift), int(width)
    n = len(parents[parr])
    check(cid in ids, f"{name}: id {cid}={ids.get(cid)} no header")
    check(width >= math.ceil(math.log2(n)),
          f"{name}: largura {width} cobre {n} pais")
    check(shift + width <= 32, f"{name}: campo dentro de 32 bits")
    for s2, w2 in fields.get(reg, []):
        check(shift + width <= s2 or s2 + w2 <= shift,
              f"{name}: sem overlap em {reg}")
    fields.setdefault(reg, []).append((shift, width))

# --- unwind pos lane 03: muxes -> fatores -> free, sem duplo ---
probe = text[text.find("clk_mt6899_top_probe"):]
check(re.search(r"mtk_clk_register_factors\(.*?\);\s*if \(r\)\s*"
                r"goto free_clk_data;", probe, re.S) is not None,
      "falha em register_factors -> free_clk_data")
check(re.search(r"mtk_clk_register_muxes\(.*?\);\s*if \(r\)\s*"
                r"goto unregister_factors;", probe, re.S) is not None,
      "falha em register_muxes -> unregister_factors (sem double)")
check("goto unregister_muxes;" in probe,
      "falha em of_clk_add_hw_provider -> unregister_muxes")
labels = [probe.find(lbl) for lbl in
          ("unregister_muxes:", "unregister_factors:", "free_clk_data:")]
check(all(i != -1 for i in labels) and labels == sorted(labels),
      "ordem dos labels de unwind muxes -> fatores -> free")

# --- DTS segue disabled (fail-closed na DT tambem) ---
dtsi = (WT / "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi").read_text()
node = dtsi[dtsi.find("mediatek,mt6899-topckgen"):]
check('status = "disabled";' in node[:900],
      "no topckgen status=disabled no DTSI")
check('status = "okay"' not in dtsi, "nenhum status okay no clocks.dtsi")

print(f"\n{'FAIL' if fails else 'PASS'}: {len(fails)} falhas")
sys.exit(1 if fails else 0)
