#!/usr/bin/env python3
"""Gate NOVO isolado: envelope de rates selecionaveis dos 23 muxes
topckgen MT6899 (15 plain boot-fabric + spi0..7_b_sel), NAO-FLASHABLE HW=0.

Nao toca check-rodin-clk-parents.py (ordem/reg/shift) nem
check-rodin-clk-rates.py (aritmetica dos fatores/PLLs): aqui so o
que nenhum dos dois nomeia -- o rate que cada indice de mux pode
selecionar, derivado de pais (top_divs) + raizes fixed-clock
(clk26m/ulposc) + intervalo [fmin,fmax] dos PLLs apmixedsys.
Rate de pai PLL e intervalo, nunca rate medido. O piso do
intervalo inclui o pos-divisor pd dos PLLs (2 bits, /1../4, o
mesmo modelo de check-rodin-clk-rates.py secao 6): pai PLL pode
selecionar ate fmin/(4*div), abaixo dos 26 MHz do indice 0 --
sem o pd o envelope minimo de todo mux era 26 MHz e um divisor
maior no fator de menor piso passava sem mudar o envelope.

Invariantes fail-closed:
 1. exatamente os 23 muxes nomeados, cada um com array de pais;
 2. indice 0 de todo mux = tck_26m_mx9_ck (26 MHz exatos) --
    fato de encoding da tabela, nao afirmacao de reset HW;
 3. todo pai e um fator top_divs (nunca PLL/raiz direto) e o pai
    do fator esta em {clk26m, ulposc, mainpll, univpll};
 4. todo mux tem >=1 pai de rate exato (derivado de raiz fixa),
    com contagem exata por mux (fallback conhecido offline);
 5. sem pai duplicado dentro do mux; toda entrada do array de
    pais e string literal (NULL/macro nao conta como pai mas
    ocupa slot e desloca os indices seguintes -- invisivel a um
    regex so de aspas); comentarios removidos antes de medir
    (codigo comentado nao conta); slots: len(pais) <= 2^width,
    parciais pinados axi 6/8, bus_aximem/mcu_infra 7/8, cirq
    3/4 (indices acima invalidos) e os demais cheios;
 6. envelope [min,max] selecionavel exato por tipo de mux
    (Fraction, sem float), piso com pd /4: axi [1500/64,
    3800/14] M, peri [1500/224, 3800/14] M, uart [1500/192,
    3800/12] M, spi [1500/96, 3800/12] M.

Uso: check-rodin-clk-mux-rates.py [raiz]  (com ou sem path-final/)
Exit 0 = PASS.
"""
import re
import sys
from fractions import Fraction
from pathlib import Path

# mux -> (array de pais, width, nº de pais de rate exato, envelope MHz)
# Piso = fmin/(4*div) do pai PLL de maior div (pd /4, ver docstring);
# teto = fmax/div do pai PLL de menor div.
_FAXI = ("peri_faxi_parents", 3, 2, (Fraction(375, 56), Fraction(1900, 7)))
_AXIMEM = ("bus_aximem_parents", 3, 3, (Fraction(26), Fraction(1900, 3)))
_MFG_REF = ("mfg_ref_parents", 1, 1, (Fraction(26), Fraction(1900, 7)))
EXPECTED = {
    "axi_sel": ("axi_parents", 3, 4,
                (Fraction(375, 16), Fraction(1900, 7))),
    "peri_faxi_sel": _FAXI,
    "ufs_faxi_sel": _FAXI,
    "pextp_faxi_sel": _FAXI,
    "bus_aximem_sel": _AXIMEM,
    "atb_sel": ("atb_parents", 2, 1, (Fraction(26), Fraction(1900, 3))),
    "cirq_sel": ("cirq_parents", 2, 2,
                 (Fraction(375, 28), Fraction(950, 7))),
    "efuse_sel": ("efuse_parents", 1, 2, (Fraction(26), Fraction(26))),
    "mcu_l3gic_sel": ("mcu_l3gic_parents", 2, 2,
                      (Fraction(375, 16), Fraction(1900, 7))),
    "mcu_infra_sel": _AXIMEM,
    "tl_sel": ("tl_parents", 2, 1, (Fraction(375, 28), Fraction(475, 2))),
    "mfg_ref_sel": _MFG_REF,
    "mfgsc_ref_sel": _MFG_REF,
    "mfg_eb_sel": ("mfg_eb_parents", 2, 1,
                   (Fraction(26), Fraction(380))),
    "uart_sel": ("uart_parents", 2, 1,
                 (Fraction(125, 16), Fraction(950, 3))),
}
# slots parciais pinados (indices acima invalidos, encoding 0010)
PARTIAL = {"axi_sel": 6, "bus_aximem_sel": 7, "mcu_infra_sel": 7,
           "cirq_sel": 3}
for _i in range(8):
    EXPECTED[f"spi{_i}_b_sel"] = ("spi0_b_parents", 3, 1,
                                  (Fraction(125, 8), Fraction(950, 3)))
ROOTS = {"clk26m", "ulposc"}
PLLS = {"mainpll", "univpll"}


def strip_comments(text):
    # Fase 2 do C: splice (barra+newline) some antes dos
    # comentarios; sem isto um comentario de linha terminado
    # em barra comenta a linha seguinte no compilador, mas o
    # checker ainda a contava (fail-open).
    text = text.replace("\\\r\n", "").replace("\\\n", "")
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def check_texts(top, apm, soc):
    """(0, msg) PASS ou (1, msg) FAIL; puro p/ mutantes em memoria."""
    top, apm, soc = (strip_comments(t) for t in (top, apm, soc))
    def fail(msg):
        return 1, msg

    m = re.search(r"#define MT6899_PLL_FMIN\s+\((\d+)UL \* MHZ\)", apm)
    n = re.search(r"#define MT6899_PLL_FMAX\s+\((\d+)UL \* MHZ\)", apm)
    if not m or not n:
        return fail("fmin/fmax apmixedsys nao encontrados")
    fmin, fmax = Fraction(int(m.group(1))), Fraction(int(n.group(1)))
    if (fmin, fmax) != (1500, 3800):
        return fail(f"fmin/fmax {fmin}/{fmax} != 1500/3800 MHz")

    roots = {}
    for label in sorted(ROOTS):
        r = re.search(rf"\b{label}: {label} \{{.*?clock-frequency = <(\d+)>;",
                      soc, re.S)
        if not r:
            return fail(f"raiz fixed-clock {label} ausente")
        roots[label] = Fraction(int(r.group(1)), 10**6)
    if roots != {"clk26m": 26, "ulposc": 520}:
        return fail(f"rates das raizes {roots} != clk26m=26/ulposc=520 MHz")

    # Duplicata (nome ou id) nunca sobrescreve em silencio: uma
    # copia boa dentro de #if 0 apos um fator real alterado
    # mascarava o rate real no dict (fail-open, lote 0432).
    factors = {}
    seen_ids = set()
    for fid, name, par, mult, div in re.findall(
            r'FACTOR\((CLK_TOP_\w+), "(\w+)", "(\w+)", (\d+), (\d+)\)',
            top):
        if name in factors or fid in seen_ids:
            return fail(f"fator duplicado {fid}/{name} (copia em "
                        "#if 0 nao mascara o fator real)")
        seen_ids.add(fid)
        factors[name] = (par, int(mult), int(div))
    if len(factors) != 21:
        return fail(f"top_divs: {len(factors)} fatores != 21")

    def rate(name):
        """(lo, hi, exato) em MHz de um pai de mux."""
        if name not in factors:
            return None
        par, mult, div = factors[name]
        if par in roots:
            v = roots[par] * mult / div
            return v, v, True
        if par in PLLS:
            # Piso com pos-divisor pd /4 (clk-rates secao 6);
            # teto com pd /1. Sem o /4 o piso era fmin/div e
            # todo envelope comecava nos 26 MHz do indice 0.
            return fmin * mult / (4 * div), fmax * mult / div, False
        return None

    arrays = {}
    for a, body in re.findall(
            r"static const char \* const (\w+_parents)\[\] = \{(.*?)\};",
            top, re.S):
        parents = []
        for entry in body.split(","):
            entry = entry.strip()
            if not entry:
                continue
            em = re.fullmatch(r'"(\w+)"', entry)
            if not em:
                return fail(f"{a}: entrada {entry!r} nao e string "
                            "literal (ocupa slot/desloca indices sem "
                            "contar como pai)")
            parents.append(em.group(1))
        if a in arrays:
            return fail(f"array de pais duplicado {a} (copia em "
                        "#if 0 nao mascara o array real)")
        arrays[a] = parents
    muxes = {}
    for name, arr in re.findall(
            r'MUX_(?:CLR_SET_UPD|GATE_HWV_FENC_CLR_SET_UPD)\(\s*'
            r'CLK_TOP_\w+,\s*"(\w+)",\s*(\w+_parents),', top):
        if name in muxes:
            return fail(f"mux duplicado {name}")
        muxes[name] = arr
    if set(muxes) != set(EXPECTED):
        return fail(f"muxes {sorted(muxes)} != {sorted(EXPECTED)}")

    for name, (arr, width, n_exact, env) in EXPECTED.items():
        if muxes[name] != arr or arr not in arrays:
            return fail(f"{name}: array {muxes[name]} != {arr}")
        parents = arrays[arr]
        if len(parents) != len(set(parents)):
            return fail(f"{name}: pai duplicado em {parents}")
        if len(parents) > 2**width:
            return fail(f"{name}: {len(parents)} pais > 2^{width} slots")
        if name not in PARTIAL and len(parents) != 2**width:
            return fail(f"{name}: {len(parents)} pais, esperado "
                        f"{2**width} (slots cheios; parcial so pinado)")
        if name in PARTIAL and len(parents) != PARTIAL[name]:
            return fail(f"{name}: {len(parents)} pais != {PARTIAL[name]} "
                        "(indices acima devem seguir invalidos)")
        rates = []
        for p in parents:
            r = rate(p)
            if r is None:
                return fail(f"{name}: pai {p} nao e fator top_divs sobre "
                            "raiz fixa/mainpll/univpll (PLL direto?)")
            rates.append(r)
        exact = [r for r in rates if r[2]]
        if len(exact) != n_exact:
            return fail(f"{name}: {len(exact)} pais de rate exato != "
                        f"{n_exact} (fallback offline)")
        got = (min(r[0] for r in rates), max(r[1] for r in rates))
        if got != env:
            return fail(f"{name}: envelope selecionavel {got} MHz != {env}")
        if not parents or parents[0] != "tck_26m_mx9_ck":
            return fail(f"{name}: indice 0 = {parents[:1]} != "
                        "tck_26m_mx9_ck (26 MHz exatos)")
    return 0, ("PASS mux-rates: 23 muxes, indice0=26MHz exato, "
               "envelopes pd/4 axi [375/16,1900/7] peri [375/56,1900/7] "
               "uart [125/16,950/3] spi [125/8,950/3] MHz")


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve(
        ).parent.parent
    pf = root / "path-final" if (root / "path-final").is_dir() else root
    try:
        top = (pf / "drivers/clk/mediatek/clk-mt6899.c").read_text()
        apm = (pf / "drivers/clk/mediatek/"
               "clk-mt6899-apmixedsys.c").read_text()
        soc = (pf / "arch/arm64/boot/dts/mediatek/mt6899.dtsi").read_text()
    except OSError as e:
        print(f"FAIL leitura: {e}")
        return 1
    rc, msg = check_texts(top, apm, soc)
    print(msg)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
