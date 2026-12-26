#!/usr/bin/env python3
"""Auditoria estatica lane 01 clk topckgen mt6899 (timeout 60).

Uso: test_topckgen_audit.py [clk-mt6899.c] [worktree]
Sem args: arquivo do staging + worktree orch2-v2 (leitura).
Exit 0 = PASS. Casos negativos sao exercitados pelo runner
mutando copias em /tmp e esperando exit != 0.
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

# --- pais: inventario exato, nenhum registrado na arvore ---
arrays = re.findall(r"static const char \* const (\w+_parents)\[\] = \{(.*?)\};",
                    text, re.S)
parents = {name: re.findall(r'"([^"]+)"', body) for name, body in arrays}
check(len(parents) == 4, f"4 tabelas de pais ({len(parents)})")
slots = sum(len(v) for v in parents.values())
unique = sorted({p for v in parents.values() for p in v})
check(slots == 26, f"26 slots de pai ({slots})")
check(len(unique) == 17, f"17 pais unicos ({len(unique)}): {unique}")

tree_src = ""
for rel in ("drivers/clk/mediatek/clk-mt6899-apmixedsys.c",
            "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"):
    tree_src += (WT / rel).read_text()
registered = [p for p in unique if f'"{p}"' in tree_src]
check(not registered,
      f"nenhum pai registrado na arvore (achados: {registered})")
check("mainpll" in tree_src and "univpll" in tree_src,
      "raizes mainpll/univpll existem so como HW-voter holes")

# --- fail-closed no probe, antes de ioremap/alloc/register ---
guard = text.find("mt6899_top_parents_registered()")
check(guard != -1 and "return false;" in text,
      "guarda de pais presente e fechada (return false)")
check("-EPROBE_DEFER" in text and "dev_err_probe" in text,
      "probe defere com dev_err_probe(-EPROBE_DEFER)")
for token in ("devm_platform_ioremap_resource", "mtk_alloc_clk_data",
              "mtk_clk_register_muxes", "of_clk_add_hw_provider"):
    check(0 < guard < text.find(token),
          f"guarda antes de {token}")

# --- sem rate/fator inventado ---
code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
check(not re.search(r"CLK_FIXED|fixed_factor|26000000|192000000|"
                    r"\.rate\s*=|clk_hw_register_fixed", code),
      "nenhum rate/fator inventado no driver")

# --- muxes: largura cobre pais, campos sem overlap, ids do header ---
hdr = (WT / "include/dt-bindings/clock/mt6899-clk.h").read_text()
ids = dict(re.findall(r"#define (CLK_TOP_\w+)\s+(\d+)", hdr))
check(ids.get("CLK_TOP_NR_CLK") == "245", "CLK_TOP_NR_CLK=245 (241 holes)")
muxes = re.findall(
    r"MUX_CLR_SET_UPD\((CLK_TOP_\w+), \"(\w+)\", (\w+_parents),\s*"
    r"(\w+), \w+, \w+,\s*(\d+), (\d+), CLK_CFG_UPDATE, (\w+)\)", text)
check(len(muxes) == 4, f"4 muxes descritos ({len(muxes)})")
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

# --- unwind: falha no register nao chama unregister de novo ---
probe = text[text.find("clk_mt6899_top_probe"):]
check(re.search(r"mtk_clk_register_muxes\(.*?\);\s*if \(r\)\s*"
                r"goto free_clk_data;", probe, re.S) is not None,
      "falha em register_muxes -> free_clk_data (sem double-unregister)")
check("goto unregister_muxes;" in probe,
      "falha em of_clk_add_hw_provider -> unregister_muxes")

# --- DTS segue disabled (fail-closed na DT tambem) ---
dtsi = (WT / "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi").read_text()
node = dtsi[dtsi.find("mediatek,mt6899-topckgen"):]
check('status = "disabled";' in node[:300],
      "no topckgen status=disabled no DTSI")

print(f"\n{'FAIL' if fails else 'PASS'}: {len(fails)} falhas")
sys.exit(1 if fails else 0)
