#!/usr/bin/env python3
"""Checker reposicao-1412 lane03: arch timer PPI ordem (fail-closed).

NAO-FLASHABLE, HW=0/190. Sem flip CONFIG/status: o no timer nao ganha
nem perde status; isto so trava a ordem/arity ja presente em
mt6899.dtsi @82daa12, que nenhum checker do HEAD cobria (dedupe:
scripts/ sem timer; stagings 1312/1342/caca-1356/bindings-1356/
caca-fix-1302 sem timer; tema original SCPSYS/EMI-busprot ja era
reposicao-1312/03-scpsys, por isso a troca).

Binding arm,armv8-timer: interrupts na ordem secure-phys,
non-secure-phys, virtual, hypervisor. Trocar 11<->10 mantem o
conjunto e mesmo assim e bug (virt/hyp trocados) -- por isso a
comparacao e de sequencia exata, nao de conjunto.
clock-frequency do timer tem de bater com o clk13m vizinho
(13000000); divergir e o classico erro de copiar o clk26m.
interrupt-names tambem e travado na sequencia exata: o driver
arm_arch_timer resolve os PPIs pelo nome quando a propriedade
existe, entao trocar "virt"<->"hyp-phys" quebra o mapeamento
mesmo com a ordem numerica certa. interrupts-extended e
proibido (tem precedencia sobre interrupts na resolucao de
IRQ) e comentarios sao removidos antes de qualquer regex --
propriedade comentada nao conta como presente, e um segundo
no timer rotulado (timer2: timer) reprova na contagem.

Merge de DTS tambem e travado (lote-0318): reabrir o no via
&{/timer} { ... }, &timer/&gic/&clk13m { ... } ou timer com
quebra de linha antes do "{" substituiria as propriedades ja
validadas (a ultima vence) sem tocar no corpo lido aqui, e
propriedade duplicada no corpo ou inline apos ";" escapava
das ancoras de inicio de linha (status = "disabled" inline
desligava o timer com PASS). Por isso: referencia-override
desses nos reprova, cada propriedade travada tem de aparecer
exatamente 1x no corpo, proibidas valem em qualquer posicao
e /delete-node/ timer e /delete-property/ no corpo reprovam.

Os nomes GIC_PPI/IRQ_TYPE_LEVEL_HIGH sao macros locais do
dtsi (lote-0374): trocar o valor do #define (PPI 1->0 vira
SPI, LEVEL_HIGH 4->8 vira LEVEL_LOW) mantinha o texto do no
intacto e passava, compilando IRQ errada -- por isso cada
macro travada tem de aparecer 1x, com valor exato, antes do
no timer, sem #undef. Idem /delete-node/ &timer; (com label)
apagava o no validado sem tocar no corpo lido.

Espaco apos o "#" e splice de linha tambem sao diretiva real
(lote-0378): "# define GIC_PPI 0" apos o define legitimo e
"#def\\<newline>ine GIC_PPI 0" redefinem a macro no cpp
(PPI vira SPI) sem casar "#define" colado -- por isso as
regexes aceitam #[ \\t]*define/undef e o splice barra-newline
e desfeito antes de strip_comments (ordem do cpp, lote-0400).

Lexing do cpp tambem e travado (lote-0400): splice barra-newline
vem ANTES de strip_comments (ordem das fases do cpp) -- desfazer
depois deixava "/* x *\\<newline>/ status=disabled" invisivel
aqui e vivo no cpp. block() ignora chaves dentro de string
(x-note="}" truncava o corpo antes de um status). Valor de
#define travado e ancorado no fim da linha ("#define GIC_PPI 1 0"
expandia celula extra). Condicional cpp (#if/#ifdef/...) que
cruza timer/clk13m/gic ou macro travada reprova: "#if 0" em volta
do timer apagava o no validado com PASS.

Conteudo de string tambem nao e propriedade (lote-0426):
x-note = "interrupts = <GIC_PPI 13 ...>; clock-frequency =
<13000000>;" com as propriedades reais removidas passava,
porque strip_comments preserva strings e as regexes casavam
dentro delas. Por isso o conteudo das strings e mascarado
(mesmo comprimento) e estrutura/propriedades nao-string sao
validadas no texto mascarado; compatible/interrupt-names sao
ancorados pelo offset da atribuicao real no corpo original.

Uso: check-rodin-arch-timer-ppi.py [raiz] | --dtsi <path> | --stdin
Exit 0 = PASS, 1 = FAIL (fail-closed: arquivo ausente/vazio reprova).
"""
import re
import sys
from pathlib import Path

EXPECTED_PPI = [13, 14, 11, 10]  # secure, non-secure, virt, hyp
EXPECTED_HZ = 13000000
# dt-bindings arm-gic.h/irq.h: valores que os nomes no no assumem
EXPECTED_DEFINES = {"GIC_SPI": "0", "GIC_PPI": "1",
                    "IRQ_TYPE_LEVEL_HIGH": "4"}


def block_span(text, pattern):
    """(corpo, inicio, fim) do primeiro no que casa pattern.

    Contagem de chaves ciente de string: "}" dentro de aspas nao
    fecha o no (x-note="}" truncava o corpo e escondia o resto).
    """
    m = re.search(pattern, text)
    if not m:
        return None
    start = text.index("{", m.start())
    depth = 0
    i = start
    while i < len(text):
        c = text[i]
        if c == '"':
            i += 1
            while i < len(text) and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i], m.start(), i + 1, start + 1
        i += 1
    return None


def block(text, pattern):
    span = block_span(text, pattern)
    return span[0] if span else None


def conditional_spans(text):
    """Regioes sob #if/#ifdef/#ifndef..#endif (cpp pode apagar o
    conteudo validado sem tocar no texto lido aqui)."""
    spans, stack = [], []
    for m in re.finditer(
            r"(?m)^[ \t]*#[ \t]*(if|ifdef|ifndef|elif|else|endif)\b[^\n]*",
            text):
        kind = m.group(1)
        if kind in ("if", "ifdef", "ifndef"):
            stack.append(m.start())
        elif kind == "endif":
            spans.append((stack.pop() if stack else 0, m.end()))
        elif not stack:  # #else/#elif orfao: cpp reprova, aqui tambem
            spans.append((0, len(text)))
    spans += [(start, len(text)) for start in stack]
    return spans


def strip_comments(text):
    """Remove /* */ e // preservando strings (regex nao casa comentario)."""
    out = []
    i = 0
    while i < len(text):
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = len(text) if end < 0 else end + 2
        elif text.startswith("//", i):
            end = text.find("\n", i)
            i = len(text) if end < 0 else end
        elif text[i] == '"':
            end = i + 1
            while end < len(text) and text[end] != '"':
                end += 2 if text[end] == "\\" else 1
            out.append(text[i:end + 1])
            i = end + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def mask_strings(text):
    """Apaga o conteudo das strings (mesmo comprimento, aspas
    mantidas): texto dentro de aspas nao e propriedade/no/diretiva,
    entao decoy em x-note="interrupts = ..." nao conta."""
    out = list(text)
    i = 0
    while i < len(text):
        if text[i] != '"':
            i += 1
            continue
        i += 1
        while i < len(text) and text[i] != '"':
            step = 2 if text[i] == "\\" and i + 1 < len(text) else 1
            for j in range(i, min(i + step, len(text))):
                if out[j] != "\n":
                    out[j] = " "
            i += step
        i += 1  # aspas de fechamento (ou EOF: fail-closed depois)
    return "".join(out)


# Sem ancora de linha e com \s* antes do "{": reabertura do no
# (timer\n{, / { timer {) tambem conta como segundo no timer.
# O lookbehind exclui &timer e &{/timer}, tratados como override.
TIMER_NODE = (r"(?<![\w&/.-])(?:[A-Za-z_][\w-]*:[ \t]*)?"
              r"timer(?:@[0-9a-fA-F]+)?\s*\{")
OVERRIDE_REF = (r"&\{[^}]*\btimer\b[^}]*\}\s*\{|&timer\s*\{"
                r"|&gic\s*\{|&clk13m\s*\{")


def prop_count(body, prop):
    """Ocorrencias de `prop =` em qualquer posicao do corpo."""
    return len(re.findall(rf"(?<![\w-]){re.escape(prop)}\s*=", body))


def check_text(text):
    fails = []
    if not text.strip():
        return ["mt6899.dtsi vazio/ausente (fail-closed)"]
    # Fase 2 do cpp ANTES dos comentarios (fase 3): barra-newline
    # junta as linhas primeiro ("#def\<newline>ine" == "#define"
    # e "/* x *\<newline>/" fecha o comentario, expondo o resto).
    text = (text.replace("\\\r\n", "").replace("\\\n", "")
                .replace("\\\r", ""))
    text = strip_comments(text)
    # Estrutura e props nao-string valem no texto mascarado; o
    # original so serve p/ os valores string, pelo mesmo offset.
    masked = mask_strings(text)

    timers = re.findall(TIMER_NODE, masked)
    if len(timers) != 1:
        fails.append(f"esperado 1 no timer, achei {len(timers)}")
    span = block_span(masked, TIMER_NODE)
    if span is None:
        return fails + ["no timer nao encontrado/sem fechamento"]
    body = span[0]
    orig_body = text[span[3]:span[2] - 1]
    if re.search(OVERRIDE_REF, masked):
        fails.append("override &{/timer}/&timer/&gic/&clk13m "
                     "(merge substituiria o corpo validado)")
    if re.search(r"/delete-node/\s*(?:timer\b|&(?:timer|gic|clk13m)\b"
                 r"|&\{[^}]*\b(?:timer|gic|clk13m)\b[^}]*\})", masked):
        fails.append("/delete-node/ timer/gic/clk13m (nome ou label)")
    timer_at = re.search(TIMER_NODE, masked)
    cond = conditional_spans(masked)
    locked_spans = [block_span(masked, pat) for pat in
                    (TIMER_NODE, r"(?m)^\tclk13m:\s*clk13m\s*\{",
                     r"(?m)^\tgic:\s*interrupt-controller@")]
    if any(span and any(span[1] < end and start < span[2]
                        for start, end in cond)
           for span in locked_spans):
        fails.append("condicional cpp cruzando timer/clk13m/gic "
                     "(#if 0 apagaria o no validado)")
    for name, want in EXPECTED_DEFINES.items():
        defs = list(re.finditer(
            rf"(?m)^[ \t]*#[ \t]*define[ \t]+{name}\b[^\n]*", masked))
        vals = [re.match(
                    rf"#[ \t]*define[ \t]+{name}[ \t]+(\S+)[ \t]*$",
                    d.group(0).strip()) for d in defs]
        if (len(defs) != 1 or not vals[0] or vals[0].group(1) != want
                or (defs and any(start <= defs[0].start() < end
                                 for start, end in cond))
                or re.search(rf"(?m)^[ \t]*#[ \t]*undef[ \t]+{name}\b", masked)
                or (timer_at and defs and defs[0].start() > timer_at.start())):
            fails.append(f"#define {name} != {want} (1x, antes do timer, "
                         "sem #undef: nome certo com valor errado "
                         "compila IRQ errada)")
    if "/delete-property/" in body:
        fails.append("/delete-property/ no timer")
    for prop in ("compatible", "interrupt-parent", "interrupts",
                 "interrupt-names", "clock-frequency"):
        n = prop_count(body, prop)
        if n != 1:
            fails.append(f"{prop} aparece {n}x no timer "
                         "(duplicada: a ultima vence no merge)")

    m = re.search(r'compatible\s*=\s*"', body)
    if not m or not re.match(r'compatible\s*=\s*"arm,armv8-timer"\s*;',
                             orig_body[m.start():]):
        fails.append('compatible != "arm,armv8-timer"')
    if not re.search(r"interrupt-parent\s*=\s*<&gic>\s*;", body):
        fails.append("interrupt-parent != <&gic>")
    if re.search(r"(?<![\w-])status\s*=", body):
        fails.append("status presente no timer (sem flip nesta lane)")
    if re.search(r"(?<![\w-])(reg|clocks)\s*=", body):
        fails.append("reg/clocks inventado no timer")
    if re.search(r"(?<![\w-])interrupts-extended\s*=", body):
        fails.append("interrupts-extended no timer "
                     "(precedencia sobre interrupts, fora da trava)")
    m = re.search(r'interrupt-names\s*=\s*"', body)
    if not m or not re.match(
            r'interrupt-names\s*=\s*"sec-phys"\s*,\s*"phys"\s*,'
            r'\s*"virt"\s*,\s*"hyp-phys"\s*;', orig_body[m.start():]):
        fails.append('interrupt-names != "sec-phys", "phys", "virt", '
                     '"hyp-phys" (driver resolve PPI pelo nome)')

    m = re.search(r"interrupts\s*=\s*(.*?);", body, re.S)
    if not m:
        fails.append("interrupts ausente no timer")
    else:
        triples = re.findall(
            r"<\s*(GIC_PPI|GIC_SPI)\s+(\d+)\s+([A-Z_]+)\s*>", m.group(1))
        rest = re.sub(r"<[^>]*>", "", m.group(1)).strip(" ,\n\t")
        if rest:
            fails.append(f"interrupts com lixo fora dos triplets: {rest!r}")
        ppi = [int(n) for kind, n, _ in triples if kind == "GIC_PPI"]
        if len(triples) != 4 or len(ppi) != 4:
            fails.append(f"esperados 4 triplets GIC_PPI, achei {triples}")
        if ppi != EXPECTED_PPI:
            fails.append(
                f"ordem PPI {ppi} != {EXPECTED_PPI} "
                "(secure/non-secure/virt/hyp)")
        bad = [t for _, _, t in triples if t != "IRQ_TYPE_LEVEL_HIGH"]
        if bad:
            fails.append(f"trigger != IRQ_TYPE_LEVEL_HIGH: {bad}")

    m = re.search(r"clock-frequency\s*=\s*<\s*(\d+)\s*>\s*;", body)
    if not m:
        fails.append("clock-frequency ausente no timer")
        timer_hz = None
    else:
        timer_hz = int(m.group(1))
        if timer_hz != EXPECTED_HZ:
            fails.append(f"timer clock-frequency {timer_hz} != {EXPECTED_HZ}")

    clk = block(masked, r"(?m)^\tclk13m:\s*clk13m\s*\{")
    if clk is None:
        fails.append("no clk13m nao encontrado")
    else:
        if prop_count(clk, "clock-frequency") != 1:
            fails.append("clock-frequency duplicada no clk13m")
        m = re.search(r"clock-frequency\s*=\s*<\s*(\d+)\s*>\s*;", clk)
        if not m or int(m.group(1)) != EXPECTED_HZ:
            fails.append("clk13m clock-frequency != 13000000")
        elif timer_hz is not None and int(m.group(1)) != timer_hz:
            fails.append("timer clock-frequency != clk13m")

    gic = block(masked, r"(?m)^\tgic:\s*interrupt-controller@")
    if gic is None:
        fails.append("no gic nao encontrado")
    elif prop_count(gic, "#interrupt-cells") != 1 or not re.search(
            r"#interrupt-cells\s*=\s*<\s*3\s*>\s*;", gic):
        fails.append("gic #interrupt-cells != <3> (arity dos triplets PPI)")

    return fails


def main(argv):
    if "--stdin" in argv:
        text = sys.stdin.read()
    elif "--dtsi" in argv:
        path = Path(argv[argv.index("--dtsi") + 1])
        text = path.read_text() if path.is_file() else ""
    else:
        root = Path(argv[1]) if len(argv) > 1 else \
            Path(__file__).resolve().parent.parent
        path = root / "arch/arm64/boot/dts/mediatek/mt6899.dtsi"
        text = path.read_text() if path.is_file() else ""
    fails = check_text(text)
    for f in fails:
        print(f"FAIL: {f}")
    print("FAIL arch-timer-ppi" if fails else "PASS arch-timer-ppi")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
