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

Uso: check-rodin-arch-timer-ppi.py [raiz] | --dtsi <path> | --stdin
Exit 0 = PASS, 1 = FAIL (fail-closed: arquivo ausente/vazio reprova).
"""
import re
import sys
from pathlib import Path

EXPECTED_PPI = [13, 14, 11, 10]  # secure, non-secure, virt, hyp
EXPECTED_HZ = 13000000


def block(text, pattern):
    """Corpo do primeiro no que casa pattern, por contagem de chaves."""
    m = re.search(pattern, text)
    if not m:
        return None
    start = text.index("{", m.start())
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
    return None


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


TIMER_NODE = r"(?m)^[ \t]*(?:[A-Za-z_][\w-]*:[ \t]*)?timer(?:@[0-9a-fA-F]+)?[ \t]*\{"


def check_text(text):
    fails = []
    if not text.strip():
        return ["mt6899.dtsi vazio/ausente (fail-closed)"]
    text = strip_comments(text)

    timers = re.findall(TIMER_NODE, text)
    if len(timers) != 1:
        fails.append(f"esperado 1 no timer, achei {len(timers)}")
    body = block(text, TIMER_NODE)
    if body is None:
        return fails + ["no timer nao encontrado/sem fechamento"]

    if not re.search(r'compatible\s*=\s*"arm,armv8-timer"\s*;', body):
        fails.append('compatible != "arm,armv8-timer"')
    if not re.search(r"interrupt-parent\s*=\s*<&gic>\s*;", body):
        fails.append("interrupt-parent != <&gic>")
    if re.search(r"(?m)^\s*status\s*=", body):
        fails.append("status presente no timer (sem flip nesta lane)")
    if re.search(r"(?m)^\s*(reg|clocks)\s*=", body):
        fails.append("reg/clocks inventado no timer")
    if re.search(r"(?m)^\s*interrupts-extended\s*=", body):
        fails.append("interrupts-extended no timer "
                     "(precedencia sobre interrupts, fora da trava)")
    names = re.findall(r"(?m)^\s*interrupt-names\s*=", body)
    if len(names) != 1 or not re.search(
            r'interrupt-names\s*=\s*"sec-phys"\s*,\s*"phys"\s*,'
            r'\s*"virt"\s*,\s*"hyp-phys"\s*;', body):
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

    clk = block(text, r"(?m)^\tclk13m:\s*clk13m\s*\{")
    if clk is None:
        fails.append("no clk13m nao encontrado")
    else:
        m = re.search(r"clock-frequency\s*=\s*<\s*(\d+)\s*>\s*;", clk)
        if not m or int(m.group(1)) != EXPECTED_HZ:
            fails.append("clk13m clock-frequency != 13000000")
        elif timer_hz is not None and int(m.group(1)) != timer_hz:
            fails.append("timer clock-frequency != clk13m")

    gic = block(text, r"(?m)^\tgic:\s*interrupt-controller@")
    if gic is None:
        fails.append("no gic nao encontrado")
    elif not re.search(r"#interrupt-cells\s*=\s*<\s*3\s*>\s*;", gic):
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
