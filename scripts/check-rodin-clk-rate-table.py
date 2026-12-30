#!/usr/bin/env python3
"""Gate tabela de rates clk MT6899: ordem/duplicidade/parent.

Fail-closed, NAO-FLASHABLE, HW=0/190. Complemento aos gates
existentes, que sao cegos a ordem da tabela de fatores:
check-rodin-clk-parents.py e -clk-rates.py comparam top_divs[]
como conjunto/dict (reordenar ou duplicar (pai,div) com nome
novo passa), e -clk-mux-rates.py mede o envelope selecionavel
sem ver rate exato duplicado dentro do mesmo mux.

Invariantes aqui, e so aqui:
 1. top_divs[] agrupado por pai, na ordem clk26m, mainpll,
    univpll, ulposc, com div estritamente crescente por pai
    (rate decrescente na leitura da tabela; a ordem do array
    nao e encoding de HW -- id/pai/mult/div sao explicitos e
    os muxes referenciam por nome -- logo ordenar e seguro e
    torna duplicata/fora-de-ordem visivel em review);
 2. sem duplicata de id, nome ou (pai,mult/div) em top_divs[]
    (a razao, nao so o div: 2/40 == 1/20 e rate duplicado);
 3. todo pai de fator existe: raiz fixed-clock do mt6899.dtsi
    (clk26m/clk13m/ulposc) ou PLL da tabela apmixedsys
    (apmixed_hwv_plls[] + apmixed_plls[]); pai orfao reprova.
    O nome registrado do fixed-clock e o nome do NO (ou
    clock-output-names), nunca o label: label == no e sem
    clock-output-names, senao renomear so o no mantinha o
    PASS com o pai orfao de verdade;
 4. todo pai de mux (plain boot-fabric + spi0_b) e um fator de
    top_divs[], sem duplicata dentro do mux;
 5. rate exato duplicado dentro do mesmo mux (fatores sobre
    raiz fixa em Hz, ou mesmo pai PLL com mesma razao
    mult/div, Fraction exata) so os pinados: axi, bus_aximem,
    cirq e efuse tem tck_26m_mx9_ck e osc_d20, ambos 26 MHz
    (encoding vendor 0010 -- nao reordenar mux). Duplicata
    nova, ou sumir a pinada, reprova;
 6. tabelas PLL apmixedsys combinadas: 11 entradas, sem
    duplicata de id/nome/reg/pll_en_bit entre HW-voter e
    PLL_SETCLR, e fmin < fmax das macros MT6899_PLL_F*.

Uso: check-rodin-clk-rate-table.py [raiz]  (com ou sem path-final/)
Exit 0 = PASS.
"""
import re
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
PF = ROOT / "path-final" if (ROOT / "path-final").is_dir() else ROOT
TOP = PF / "drivers/clk/mediatek/clk-mt6899.c"
APM = PF / "drivers/clk/mediatek/clk-mt6899-apmixedsys.c"
SOC = PF / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"

PARENT_ORDER = ["clk26m", "mainpll", "univpll", "ulposc"]
MUX_ARRAYS = ["axi_parents", "peri_faxi_parents", "bus_aximem_parents",
              "atb_parents", "cirq_parents", "efuse_parents",
              "mcu_l3gic_parents", "tl_parents", "mfg_ref_parents",
              "mfg_eb_parents", "uart_parents", "spi0_b_parents"]
# unico rate exato duplicado pinado: array -> (rate Hz, nomes)
_DUP_26M = (Fraction(26_000_000), {"tck_26m_mx9_ck", "osc_d20"})
# axi/bus_aximem/cirq/efuse: tck+osc_d20 ambos 26 MHz (encoding 0010)
PINNED_DUP = {arr: _DUP_26M for arr in
              ("axi_parents", "bus_aximem_parents", "cirq_parents",
               "efuse_parents")}
errors = []


def check(cond, msg):
    if not cond:
        errors.append(msg)


def read(path):
    if not path.is_file():
        errors.append(f"arquivo ausente: {path}")
        return ""
    return path.read_text(errors="replace")


def strip_comments(text):
    """Remove comentarios C/DTS (respeitando strings/chars).

    Sem isto, codigo comentado conta como real nas regexes abaixo:
    comentar um FACTOR/pai de mux/PLL mantinha o PASS com a tabela
    real menor (fail-open). Splice \\+newline e removido antes, como
    na fase 2 do pre-processador: `// ... \\` continua o comentario
    na linha seguinte e `/\\<newline>*` abre bloco de verdade.
    """
    text = text.replace("\\\r\n", "").replace("\\\n", "")
    out, i, n = [], 0, len(text)
    while i < n:
        c, nxt = text[i], text[i + 1:i + 2]
        if c in "\"'":  # string/char: copia verbatim ate fechar
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif c == "/" and nxt == "/":
            j = text.find("\n", i)
            i = n if j < 0 else j
            out.append(" ")
        elif c == "/" and nxt == "*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join("\n" if ch == "\n" else " "
                               for ch in text[i:j]))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def audit(top, apm, soc):
    """Audita os 3 textos; devolve lista de erros (vazia = PASS)."""
    errors.clear()
    top, apm, soc = (strip_comments(t) for t in (top, apm, soc))

    # --- raizes fixed-clock do DTS ---
    roots = {}
    for label, name, pre, freq, post in re.findall(
            r'(\w+):\s*(\w+)\s*\{\s*compatible = "fixed-clock";'
            r'([^}]*?)clock-frequency = <(\d+)>;([^}]*)', soc):
        check(label == name,
              f"fixed-clock label {label} != no {name} "
              f"(nome registrado e o do no, pai {label} orfao)")
        check("clock-output-names" not in pre + post,
              f"fixed-clock {name}: clock-output-names sobrescreve "
              f"o nome registrado")
        check(name not in roots, f"fixed-clock duplicado: {name}")
        roots[name] = int(freq)
    check(set(roots) == {"clk26m", "clk13m", "ulposc"},
          f"raizes fixed-clock {sorted(roots)} != clk26m/clk13m/ulposc")
    check(roots.get("clk26m") == 26_000_000
          and roots.get("ulposc") == 520_000_000,
          f"rates das raizes {roots} != clk26m 26M/ulposc 520M")

    # --- tabela PLL apmixedsys (HW-voter + PLL_SETCLR) ---
    plls = []  # (id, nome, reg, en_bit)
    for blk in re.findall(r'apmixed_hwv_plls\[\] = \{(.*?)\n\};', apm, re.S):
        for cid, name, reg, bit in re.findall(
                r'\.id = (\w+),\s*\.name = "([^"]+)",\s*\.reg = (\w+),'
                r'.*?\.pll_en_bit = (\d+)', blk, re.S):
            plls.append((cid, name, reg, int(bit)))
    for cid, name, reg, bit in re.findall(
            r'PLL_SETCLR_MT6899\((\w+), "([^"]+)", (\w+), (\d+)', apm):
        plls.append((cid, name, reg, int(bit)))
    check(len(plls) == 11, f"PLLs apmixedsys {len(plls)} != 11")
    for idx, label in ((0, "id"), (1, "nome"), (2, "reg"), (3, "pll_en_bit")):
        vals = [p[idx] for p in plls]
        check(len(set(vals)) == len(vals),
              f"PLL {label} duplicado entre tabelas: {vals}")
    fmin = re.search(r'#define MT6899_PLL_FMIN\s+\((\d+)UL \* MHZ\)', apm)
    fmax = re.search(r'#define MT6899_PLL_FMAX\s+\((\d+)UL \* MHZ\)', apm)
    check(bool(fmin and fmax) and int(fmin.group(1)) < int(fmax.group(1)),
          "MT6899_PLL_FMIN/FMAX ausente ou fmin >= fmax")
    pll_names = {p[1] for p in plls}
    check({"mainpll", "univpll"} <= pll_names,
          f"mainpll/univpll fora da tabela PLL: {sorted(pll_names)}")

    # --- top_divs[] em ordem de tabela ---
    factors = [(cid, name, parent, int(mult), int(div))
               for cid, name, parent, mult, div in re.findall(
                   r'FACTOR\((\w+),\s*"([^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+)\)',
                   top)]
    check(len(factors) == 21, f"top_divs {len(factors)} fatores != 21")
    for idx, label in ((0, "id"), (1, "nome")):
        vals = [f[idx] for f in factors]
        check(len(set(vals)) == len(vals),
              f"top_divs {label} duplicado: {vals}")
    pairs = [(f[2], Fraction(f[3], f[4])) for f in factors]
    check(len(set(pairs)) == len(pairs),
          f"top_divs (pai,mult/div) duplicado (rate duplicado): {pairs}")
    for cid, name, parent, mult, div in factors:
        check(mult >= 1 and div >= 1, f"{name}: mult/div invalido {mult}/{div}")
        check(parent in roots or parent in pll_names,
              f"{name}: pai orfao {parent!r} (nem raiz fixa nem PLL)")
    # agrupamento + ordem de pais + div crescente por pai
    seen_parents = []
    for f in factors:
        if not seen_parents or seen_parents[-1] != f[2]:
            check(f[2] not in seen_parents,
                  f"top_divs: pai {f[2]} nao contiguo (volta em {f[1]})")
            seen_parents.append(f[2])
    check(seen_parents == PARENT_ORDER,
          f"top_divs ordem de pais {seen_parents} != {PARENT_ORDER}")
    for parent in PARENT_ORDER:
        divs = [f[4] for f in factors if f[2] == parent]
        check(divs == sorted(divs) and len(set(divs)) == len(divs),
              f"top_divs {parent}: divs fora de ordem {divs} "
              f"(esperado crescente {sorted(divs)})")
        ratios = [Fraction(f[3], f[4]) for f in factors if f[2] == parent]
        check(all(a > b for a, b in zip(ratios, ratios[1:])),
              f"top_divs {parent}: rate nao decrescente {ratios} "
              f"(mult ignorado quebra a ordem por div)")
    by_name = {f[1]: f for f in factors}

    # --- muxes: pai existe, sem dup, rate exato dup so o pinado ---
    for arr in MUX_ARRAYS:
        m = re.search(arr + r'\[\] = \{(.*?)\};', top, re.S)
        check(m is not None, f"array de pais ausente: {arr}")
        if not m:
            continue
        parents = re.findall(r'"([^"]+)"', m.group(1))
        check(len(set(parents)) == len(parents),
              f"{arr}: pai duplicado {parents}")
        for p in parents:
            check(p in by_name, f"{arr}: pai {p!r} fora de top_divs")
        exact = {}
        ratio = {}
        for p in parents:
            f = by_name.get(p)
            if f and f[2] in roots:
                rate = Fraction(roots[f[2]] * f[3], f[4])
                exact.setdefault(rate, set()).add(p)
            elif f:
                # mesmo pai PLL + mesma razao = mesmo rate exato,
                # qualquer que seja a frequencia do PLL
                ratio.setdefault((f[2], Fraction(f[3], f[4])), set()).add(p)
        rdups = {r: n for r, n in ratio.items() if len(n) > 1}
        check(not rdups,
              f"{arr}: rate exato duplicado (pai PLL,mult/div) {rdups}")
        dups = {r: n for r, n in exact.items() if len(n) > 1}
        pinned = PINNED_DUP.get(arr)
        if pinned:
            check(dups == {pinned[0]: pinned[1]},
                  f"{arr}: rate exato duplicado {dups} != pinado "
                  f"{pinned[0]} Hz {sorted(pinned[1])}")
        else:
            check(not dups,
                  f"{arr}: rate exato duplicado nao pinado {dups}")
    return list(errors)


def main():
    top, apm, soc = read(TOP), read(APM), read(SOC)
    if not errors:
        audit(top, apm, soc)
    return report()


def report():
    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        return 1
    print("PASS: tabela de rates clk (ordem/duplicidade/parent) "
          "21 fatores, 12 muxes, 11 PLLs, dup pinado axi 26MHz")
    return 0


if __name__ == "__main__":
    sys.exit(main())
