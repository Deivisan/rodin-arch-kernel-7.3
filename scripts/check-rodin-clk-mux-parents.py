#!/usr/bin/env python3
"""Gate: estrutura parents[]/num_parents dos muxes MT6899 (fail-closed).

NAO-FLASHABLE, HW=0/190. Escopo exaustivo drivers/clk/mediatek/
clk-mt6899*.c (topckgen + mmsys + apmixedsys). Nao repete
check-rodin-clk-parents.py (listas exatas/reg/shift dos muxes),
check-rodin-clk-mux-rates.py (envelope de rates) nem
check-rodin-clk-assigned-rates.py (assigned-clock-* no DTS):
aqui so a construcao estrutural que nenhum deles nomeia.

Invariantes:
 1. mmsys/apmixedsys sem nenhum _parents[]/struct mtk_mux/MUX_*:
    os unicos muxes da familia sao os 23 do topckgen (12 arrays).
 2. Todo array de pais e referenciado (refcount exato pinado:
    peri_faxi x3, bus_aximem/mfg_ref x2, spi0_b x8), todo mux
    referencia array definido, ids/nomes de mux unicos.
 3. Sem pai duplicado no array; todo pai existe como FACTOR de
    top_divs[] e a uniao dos pais == conjunto de fatores
    (21, sem fator orfao nem pai pendurado).
 4. num_parents == ARRAY_SIZE(parents) por construcao: mux so
    via MUX_CLR_SET_UPD/MUX_GATE_HWV_FENC_CLR_SET_UPD com o
    array como identificador puro, nenhuma outra macro MUX_*
    no topckgen e nenhum .num_parents/.parents/.parent_names
    explicito nos 3 arquivos (a macro upstream clk-mtk.h deriva
    num_parents de ARRAY_SIZE; ela nao esta nesta arvore, entao
    o gate trava qualquer override manual que a contorne).
 5. width == ceil(log2(len(parents))) e shift+width <= 32:
    todo indice 0..len-1 e encodavel e nenhum bit sobra; nao ha
    indice default no C (sem default_parent/assigned-clock-*
    nos 3 arquivos), logo nao ha default fora de 0..len-1.

Uso: check-rodin-clk-mux-parents.py [raiz] | --self-test
Raiz com ou sem path-final/. Exit 0 = PASS.
"""
import math
import re
import sys
from collections import Counter
from pathlib import Path

TOP = "drivers/clk/mediatek/clk-mt6899.c"
MMSYS = "drivers/clk/mediatek/clk-mt6899-mmsys.c"
APM = "drivers/clk/mediatek/clk-mt6899-apmixedsys.c"
EXPECTED_REFCOUNT = {"axi_parents": 1, "peri_faxi_parents": 3,
                     "bus_aximem_parents": 2, "atb_parents": 1,
                     "cirq_parents": 1, "efuse_parents": 1,
                     "mcu_l3gic_parents": 1, "tl_parents": 1,
                     "mfg_ref_parents": 2, "mfg_eb_parents": 1,
                     "uart_parents": 1, "spi0_b_parents": 8}
# macro -> indices (shift, width) nos argumentos
MACROS = {"MUX_CLR_SET_UPD": (6, 7),
          "MUX_GATE_HWV_FENC_CLR_SET_UPD": (9, 10)}


def strip_comments(text):
    # Fase 2 do C: splice \<newline> junta linhas antes de
    # comentarios/tokens; sem isto .num_\<newline>parents
    # escapa dos regex mas o compilador ve .num_parents.
    text = re.sub(r"\\\r?\n", "", text)
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def split_args(body):
    args, depth, cur = [], 0, ""
    for ch in body:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            args.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        args.append(cur.strip())
    return args


def invocations(code, macro):
    out = []
    for m in re.finditer(rf"\b{macro}\s*\(", code):
        i, depth = m.end(), 1
        while i < len(code) and depth:
            depth += {"(": 1, ")": -1}.get(code[i], 0)
            i += 1
        if depth:
            return None
        out.append(split_args(code[m.end():i - 1]))
    return out


def check_texts(top, mmsys, apm):
    """Lista de falhas (vazia = PASS); puro p/ mutantes."""
    fails = []
    top, mmsys, apm = (strip_comments(t) for t in (top, mmsys, apm))

    for label, text in (("mmsys", mmsys), ("apmixedsys", apm)):
        if re.search(r"_parents\s*\[|struct\s+mtk_mux\b|\bMUX_\w+\s*\(",
                     text):
            fails.append(f"{label}: mux/_parents fora do topckgen")
    for label, text in (("top", top), ("mmsys", mmsys),
                        ("apmixedsys", apm)):
        # \s* apos o ponto/seta: ". parent_names" e C valido
        # (designador tokenizado) e escapava do regex colado.
        if re.search(r"(?:\.|->)\s*(?:num_parents|parents|"
                     r"parent_names)\b|num_parents\s*=", text):
            fails.append(f"{label}: num_parents/.parents/"
                         ".parent_names explicito "
                         "(contorna ARRAY_SIZE da macro)")
        if re.search(r"default_parent|assigned-clock", text):
            fails.append(f"{label}: indice default explicito no C")

    unknown = sorted(set(re.findall(r"\b(MUX_\w+)\s*\(", top))
                     - set(MACROS))
    if unknown:
        fails.append(f"top: macro de mux nao enumerada {unknown} "
                     "(mux fora das 2 macros pinadas)")

    arrays = {}
    for name, body in re.findall(
            r"static const char \* const (\w+_parents)\[\] = \{(.*?)\};",
            top, re.S):
        if name in arrays:
            fails.append(f"array duplicado {name}")
        arrays[name] = re.findall(r'"([^"]+)"', body)
    if set(arrays) != set(EXPECTED_REFCOUNT):
        fails.append(f"arrays {sorted(arrays)} != "
                     f"{sorted(EXPECTED_REFCOUNT)}")

    factors = re.findall(r'FACTOR\(CLK_TOP_\w+,\s*"([^"]+)",', top)
    if len(factors) != 21 or len(set(factors)) != 21:
        fails.append(f"top_divs: {len(factors)} fatores "
                     f"({len(set(factors))} unicos) != 21")

    muxes = []
    for macro, (i_shift, i_width) in MACROS.items():
        inv = invocations(top, macro)
        if inv is None:
            fails.append(f"{macro}: parenteses desbalanceados")
            continue
        for args in inv:
            if len(args) <= i_width:
                fails.append(f"{macro}: args insuficientes {args}")
                continue
            muxes.append((macro, args[0], args[1].strip('"'),
                          args[2], args[i_shift], args[i_width]))
    if len(muxes) != 23:
        fails.append(f"{len(muxes)} muxes != 23")
    if len(re.findall(r"static const struct mtk_mux \w+\[\]", top)) != 2:
        fails.append("arrays struct mtk_mux != 2 (top/top_hwv)")
    ids = [m[1] for m in muxes]
    names = [m[2] for m in muxes]
    if len(set(ids)) != len(ids) or len(set(names)) != len(names):
        fails.append(f"id/nome de mux duplicado: {ids} {names}")

    refcount = Counter()
    for macro, _id, name, arr, shift, width in muxes:
        if not re.fullmatch(r"\w+_parents", arr):
            fails.append(f"{name}: pais nao sao identificador puro: "
                         f"{arr!r} (num_parents nao derivavel)")
            continue
        refcount[arr] += 1
        if arr not in arrays:
            fails.append(f"{name}: array {arr} nao definido")
            continue
        parents = arrays[arr]
        if not (shift.isdigit() and width.isdigit()):
            fails.append(f"{name}: shift/width nao literais "
                         f"{shift}/{width}")
            continue
        shift, width = int(shift), int(width)
        if width != math.ceil(math.log2(len(parents))):
            fails.append(f"{name}: width {width} != ceil(log2("
                         f"{len(parents)})) de {arr}")
        if shift + width > 32:
            fails.append(f"{name}: shift+width {shift}+{width} > 32")
    if dict(refcount) != EXPECTED_REFCOUNT:
        fails.append(f"refcount {dict(refcount)} != "
                     f"{EXPECTED_REFCOUNT} (array orfao/compartilhado)")

    union = set()
    for arr, parents in arrays.items():
        if len(parents) < 2:
            fails.append(f"{arr}: {len(parents)} pais < 2")
        if len(parents) != len(set(parents)):
            fails.append(f"{arr}: pai duplicado em {parents}")
        union |= set(parents)
    if union != set(factors):
        fails.append(f"uniao dos pais != fatores top_divs: "
                     f"pendurados={sorted(union - set(factors))} "
                     f"orfaos={sorted(set(factors) - union)}")
    return fails


def self_test():
    base_top = Path(__file__).resolve()
    root = base_top.parent.parent
    pf = root / "path-final" if (root / "path-final").is_dir() else root
    texts = [(pf / p).read_text() for p in (TOP, MMSYS, APM)]
    mutants = {
        "pai-duplicado": (0, '"osc_d20",\n\t"osc_d8",',
                          '"osc_d20",\n\t"osc_d20",'),
        "pai-pendurado": (0, '"univpll_192m_ck",\n\t"univpll_d6_d2",',
                          '"univpll_192m_ck",\n\t"pll_inexistente",'),
        "width-errado": (0, "16, 2, CLK_CFG_UPDATE",
                         "16, 3, CLK_CFG_UPDATE"),
        "num-parents-manual": (0, "static const struct mtk_mux "
                               "top_muxes[] = {",
                               "static const struct mtk_mux "
                               "top_muxes[] = {\n\t{ .num_parents = 6 },"),
        "num-parents-splice": (0, "static const struct mtk_mux "
                               "top_muxes[] = {",
                               "static const struct mtk_mux "
                               "top_muxes[] = {\n\t{ .num_\\\n"
                               "parents = 6 },"),
        "mux-no-mmsys": (1, "struct mt6899_mmsys_data {",
                         "static const char * const x_parents[] = "
                         '{"a", "b"};\nstruct mt6899_mmsys_data {'),
        "array-orfao": (0, '"spi1_b_sel", spi0_b_parents,',
                        '"spi1_b_sel", uart_parents,'),
        "mux-outra-macro": (0, "static const struct mtk_mux "
                            "top_muxes[] = {",
                            "static const struct mtk_mux "
                            "top_muxes[] = {\n\tMUX_GATE_CLR_SET_UPD("
                            "CLK_TOP_AXI_SEL, \"axi_sel_dup\", "
                            "spi0_b_parents, CLK_CFG_0, CLK_CFG_0_SET, "
                            "CLK_CFG_0_CLR, 0, 1, 31, CLK_CFG_UPDATE, "
                            "TOP_MUX_AXI_SHIFT),"),
        "mux-parent-names-espaco": (0, "static const struct "
                                    "mtk_mux top_muxes[] = {",
                                    "static const struct mtk_mux "
                                    "top_muxes[] = {\n\t{ .id = "
                                    "CLK_TOP_AXI_SEL, .name = "
                                    "\"axi_sel_dup\", . parent_names = "
                                    "spi0_b_parents, .reg = CLK_CFG_0, "
                                    ".shift = 0, .width = 1 },"),
        "mux-parent-names-direto": (0, "static const struct "
                                    "mtk_mux top_muxes[] = {",
                                    "static const struct mtk_mux "
                                    "top_muxes[] = {\n\t{ .id = "
                                    "CLK_TOP_AXI_SEL, .name = "
                                    "\"axi_sel_dup\", .parent_names = "
                                    "spi0_b_parents, .reg = CLK_CFG_0, "
                                    ".shift = 0, .width = 1 },"),
    }
    ok = True
    for label, (idx, old, new) in mutants.items():
        mut = list(texts)
        if old not in mut[idx]:
            print(f"FAIL self-test {label}: ancora ausente")
            ok = False
            continue
        mut[idx] = mut[idx].replace(old, new, 1)
        fails = check_texts(*mut)
        print(f"{'PASS' if fails else 'FAIL'} self-test mutante "
              f"{label}: {fails[:1]}")
        ok = ok and bool(fails)
    return 0 if ok else 1


def main():
    if "--self-test" in sys.argv[1:]:
        return self_test()
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(__file__).resolve().parent.parent
    pf = root / "path-final" if (root / "path-final").is_dir() else root
    texts = []
    for rel in (TOP, MMSYS, APM):
        p = pf / rel
        if not p.is_file() or p.stat().st_size == 0:
            print(f"FAIL existe nao-vazio: {rel}")
            return 1
        texts.append(p.read_text())
    fails = check_texts(*texts)
    for f in fails:
        print(f"FAIL {f}")
    if fails:
        return 1
    print("PASS clk-mux-parents: 23 muxes/12 arrays refcount "
          "pinado, pais==21 fatores sem dup/orfao, num_parents "
          "so via macro ARRAY_SIZE, width=ceil(log2(len))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
