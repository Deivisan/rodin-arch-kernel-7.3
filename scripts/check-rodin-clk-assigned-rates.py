#!/usr/bin/env python3
"""Gate clk pais/divisores/rates MT6899: assigned-clock-* e baud.

NAO-FLASHABLE, HW=0. Complemento a check-rodin-clk-parents.py
(fatores/muxes topckgen), check-rodin-clk-rates.py (aritmetica
fator/PLL) e check-rodin-clk-mux-rates.py (envelope dos muxes):
nenhum dos tres olha o lado do CONSUMIDOR no DTS. Um
assigned-clock-parents/rates futuro reparentaria um mux para um
divisor de PLL (rate nao medido) ou pediria rate nao divisivel
pela cadeia pai/divisor sem tocar em nenhum daqueles gates.

Invariantes fail-closed (comentarios removidos antes de medir):
 1. zero assigned-clocks/assigned-clock-parents/
    assigned-clock-rates em mt6899.dtsi, mt6899-clocks.dtsi,
    mt6899-rodin.dts e em todo .dts/.dtsi da closure transitiva
    de #include "..." a partir deles (34 arquivos em fd71307:
    um assigned-* num consumidor incluido, ex.
    mt6899-opp-cpufreq.dtsi, nao pode passar fora da lista);
    include local ausente ou fora do diretorio DTS = FAIL
    (fail-closed) -- rate/pai so muda em lane com prova de
    divisor, nunca por assigned-* silencioso;
 2. raizes fixed-clock exatas clk26m=26M, clk13m=13M,
    ulposc=520M, com divisores inteiros entre raizes
    (clk26m/clk13m=2, ulposc/clk26m=20);
 3. timer clock-frequency=13M == clk26m/2 exato;
 4. uart0..3: pai do baud e &clk26m direto (26M exatos), nunca
    uart_sel/topckgen (divisor de univpll nao medido); sao os
    unicos 4 usos de &clk26m na closure inteira e &clk13m/
    &ulposc nao sao pai de ninguem nela (raiz orfa pinada, nao
    esquecida). Definicao no dtsi nao basta: override &label ou
    reabertura por caminho (clk26m {, timer {, serial@1100x000 {)
    em qualquer arquivo da closure -- rodin.dts inclui o dtsi e
    sobrescreve depois -- nao pode tocar clocks/clock-names/
    clock-frequency nem reabrir raiz/timer/uart, senao rate/pai
    efetivo muda sem tocar nos checks 2-4;
 5. console 921600 (bootargs+stdout-path) sobre o pai de 26M:
    razao exata 8125/288, divisor inteiro mais proximo 28 com
    erro <1%, e divisor 16x entre 1 e 2 (sem divisor inteiro
    16x -- fato aritmetico, nao afirmacao de HW).

Uso: check-rodin-clk-assigned-rates.py [raiz] (com/sem path-final/)
Exit 0 = PASS.
"""
import re
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
PF = ROOT / "path-final" if (ROOT / "path-final").is_dir() else ROOT
DTS = PF / "arch/arm64/boot/dts/mediatek"
FILES = ("mt6899.dtsi", "mt6899-clocks.dtsi", "mt6899-rodin.dts")
fails = []


def check(cond, msg):
    print(("ok  " if cond else "FAIL") + " " + msg)
    if not cond:
        fails.append(msg)


def strip_comments(text):
    # Fase 2 do cpp antes de tudo: backslash-newline cola as
    # linhas, entao "assigned-\\<newline>clock-rates" vira a
    # propriedade real no DT sem o literal aparecer no fonte;
    # sem desfazer o splice aqui o gate passava fail-open.
    text = re.sub(r"\\[ \t]*\r?\n", "", text)
    # String-aware: // ou /* dentro de "..." nao e comentario;
    # sem isto, note = " // "; assigned-clock-rates = <...>;
    # sumia ate o fim da linha e o gate passava fail-open.
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == '"':
                    j += 1
                    break
                j += 1
            out.append(text[i:j])
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


texts = {}
for name in FILES:
    path = DTS / name
    if not path.is_file():
        check(False, f"{name} ausente em {DTS}")
        texts[name] = ""
    else:
        texts[name] = strip_comments(path.read_text())
dtsi, rodin = texts["mt6899.dtsi"], texts["mt6899-rodin.dts"]

# 1a: closure transitiva dos #include "..." locais. Sem isto o
# gate so via 3 arquivos e um assigned-clock-parents/rates em
# qualquer consumidor incluido pelo rodin.dts/mt6899.dtsi
# reparentaria/forcaria rate sem tocar neste checker.
queue = list(FILES)
while queue:
    for inc in re.findall(r'#include\s+"([^"]+\.dtsi?)"',
                          texts[queue.pop()]):
        if inc in texts:
            continue
        rel = Path(inc)
        path = DTS / rel
        if rel.is_absolute() or ".." in rel.parts or not path.is_file():
            check(False, f"include local nao resolvido: {inc}")
            texts[inc] = ""
            continue
        texts[inc] = strip_comments(path.read_text())
        queue.append(inc)
check(len(texts) > len(FILES),
      f"closure de includes expandiu alem dos {len(FILES)} base "
      f"({len(texts)} arquivos)")

# 1: nenhum assigned-clock-* (pai/rate forcado pelo consumidor)
for name in sorted(texts):
    hits = re.findall(r"assigned-clock[\w-]*", texts[name])
    check(not hits, f"{name}: zero assigned-clock-* ({hits})")

# 2: raizes e divisores entre raizes
roots = {}
for label in ("clk26m", "clk13m", "ulposc"):
    m = re.search(rf"\b{label}:\s*{label}\s*\{{(.*?)\}};", dtsi, re.S)
    f = re.search(r"clock-frequency\s*=\s*<(\d+)>", m.group(1)) if m else None
    roots[label] = int(f.group(1)) if f else None
check(roots == {"clk26m": 26_000_000, "clk13m": 13_000_000,
                "ulposc": 520_000_000},
      f"raizes fixed-clock exatas ({roots})")
if all(roots.values()):
    check(roots["clk26m"] == 2 * roots["clk13m"],
          "clk26m/clk13m = divisor 2 exato")
    check(roots["ulposc"] == 20 * roots["clk26m"],
          "ulposc/clk26m = divisor 20 exato")

# 3: timer = clk26m/2
m = re.search(r"\btimer\s*\{(.*?)\};", dtsi, re.S)
f = re.search(r"clock-frequency\s*=\s*<(\d+)>", m.group(1)) if m else None
check(f is not None and int(f.group(1)) * 2 == roots["clk26m"],
      f"timer clock-frequency = clk26m/2 ({f.group(1) if f else None})")

# 4: baud das UARTs sobre clk26m direto; raizes orfas pinadas
for i in range(4):
    m = re.search(rf"\buart{i}:\s*serial@\w+\s*\{{(.*?)\}};", dtsi, re.S)
    body = m.group(1) if m else ""
    check(re.search(r"clocks\s*=\s*<&clk26m>;", body) is not None
          and 'clock-names = "baud";' in body
          and "topckgen" not in body,
          f"uart{i}: baud pai=&clk26m direto, sem uart_sel/topckgen")
check(dtsi.count("&clk26m") == 4,
      f"&clk26m so nos 4 baud ({dtsi.count('&clk26m')})")
check("&clk13m" not in dtsi and "&ulposc" not in dtsi,
      "clk13m/ulposc nao sao pai no dtsi (orfas pinadas)")

# 4b: override/reabertura fora da definicao. &clk26m { clock-
# frequency }, &uart0 { clocks = <&ulposc> } ou / { timer {
# clock-frequency } } no rodin.dts (ou fragmento da closure)
# mudam o DT efetivo sem tocar nos checks 2-4, que so leem a
# definicao no mt6899.dtsi. Fail-closed em toda a closure:
# referencias as raizes so os 4 baud, override de raiz/uart sem
# clocks/clock-names/clock-frequency (status segue livre), e
# cada no de raiz/timer/uart aberto uma unica vez.
for label, want in (("clk26m", 4), ("clk13m", 0), ("ulposc", 0)):
    n = sum(t.count(f"&{label}") for t in texts.values())
    check(n == want, f"&{label} na closure = {want} ({n})")
for name in sorted(texts):
    for m in re.finditer(r"&(clk26m|clk13m|ulposc|uart[0-3])\s*\{",
                         texts[name]):
        depth, i = 1, m.end()
        while i < len(texts[name]) and depth:
            depth += {"{": 1, "}": -1}.get(texts[name][i], 0)
            i += 1
        body = texts[name][m.end():i]
        check(depth == 0 and not re.search(
            r"\b(clocks|clock-names|clock-frequency)\b", body),
            f"{name}: &{m.group(1)} override sem clocks/rate")
for node in ("clk26m", "clk13m", "ulposc", "timer",
             "serial@11001000", "serial@11002000",
             "serial@11003000", "serial@11004000"):
    n = sum(len(re.findall(rf"\b{re.escape(node)}\s*\{{", t))
            for t in texts.values())
    check(n == 1, f"{node} aberto so na definicao ({n})")
for name in sorted(texts):
    check(not re.search(
        r"/delete-(?:node|property)/[^;]*\b(clk26m|clk13m|ulposc|"
        r"timer|uart[0-3]|serial@1100[1-4]000|clocks|"
        r"clock-frequency)\b", texts[name]),
        f"{name}: sem /delete-*/ de raiz/timer/uart/clocks")

# 5: console 921600 sobre 26M -- aritmetica exata do divisor
check("console=ttyS0,921600n8" in rodin
      and 'stdout-path = "serial0:921600n8";' in rodin,
      "console/stdout 921600 pinados no rodin.dts")
if roots["clk26m"]:
    ratio = Fraction(roots["clk26m"], 921600)
    check(ratio == Fraction(8125, 288),
          f"26M/921600 = {ratio} exato")
    err = abs(Fraction(roots["clk26m"], 28) - 921600) / 921600
    check(err < Fraction(1, 100),
          f"divisor inteiro 28: erro {float(err) * 100:.3f}% < 1%")
    over = Fraction(roots["clk26m"], 16 * 921600)
    check(1 < over < 2,
          f"divisor 16x = {over} entre 1 e 2 (sem inteiro 16x)")

print("PASS" if not fails else f"FAIL {len(fails)}")
sys.exit(1 if fails else 0)
