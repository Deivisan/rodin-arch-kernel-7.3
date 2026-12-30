#!/usr/bin/env python3
"""Double-claim de IRQ GIC no DTS rodin (vigia-0405 lane6).

NAO-FLASHABLE, HW=0, sem flip: nenhum status/IRQ e alterado aqui.

Furo medido em 06681ae: trocar o SPI do apu_wdt (271, no
disabled) por 761 -- o SPI do &uart0, unico no okay, com
CONFIG_SERIAL_8250_MT6577=y no defconfig -- passava em
check-rodin-dts-okay-driver, -arity-clock-irq-names,
-dts-status-enum, -apu-iommu-power, -phandles e -dts-integrity
(todos rc=0). Nenhum gate provava unicidade de claim
GIC_SPI/GIC_PPI entre nos: 9 SPIs (271/291/301/763/836-840)
nem eram mencionados em scripts/tests/.github. Um no disabled
reivindicando a IRQ de outro e armadilha de flip: ao habilitar
o subsistema, dois drivers disputam a mesma linha (console
inclusive) ou a IRQ roteia p/ o bloco errado em silencio.

Regras, todas fail-closed:
 1. Censo exato medido em 06681ae: 62 GIC_SPI + 5 GIC_PPI em
    codigo (comentario nao conta, #define nao conta) em
    arch/arm64/boot/dts/mediatek/*.dts*. Claim novo, apagado
    ou renumerado = FAIL ate atualizar o censo no mesmo patch
    revisado (ratchet, padrao dos demais censos da arvore).
 2. Nenhum (tipo, numero) reivindicado mais de uma vez:
    double-claim = FAIL nomeando os dois sitios arquivo:linha.
 3. Ancora DTS x defconfig: GIC_SPI 761 exatamente 1x, em
    mt6899.dtsi (&uart0), e CONFIG_SERIAL_8250_MT6577=y
    exatamente 1x no rodin_defconfig -- o unico no okay nao
    pode perder o driver nem dividir a IRQ.
 4. Forma crua tambem e claim: GIC_SPI=0/GIC_PPI=1 (defines em
    mt6899.dtsi), logo interrupts = <0 N flags> e o mesmo claim
    que <GIC_SPI N ...> -- 28 SPIs crus (camera/eint/i2c-spi/
    iommu-smi/shape/usb) nao eram contados e trocar o usb
    <0 697 4> por <0 761 4> duplicava o uart0 com rc=0 (medido
    em 1438ea8). Censo cru exato separado + double-claim
    unificado token x cru (inclusive interrupts-extended cru).
    Unica duplicata tolerada: 481/488 no shape de display
    (copias verbatim p/ dtc, fora da serie/Makefile) x rodin.dts.
 5. Hex tambem e claim: celula DTS aceita 0x2f9 (=761), mas
    CLAIM_RE so casava decimal e o tipo cru so 0|1 decimal --
    <GIC_SPI 0x2f9 4> e <0x0 761 4> duplicavam o uart0 com
    rc=0 (medido em 7600b8de, lote 0420). Numero/tipo hex
    (0x/0X) entra no mesmo censo/double-claim.
 6. Marcador de comentario dentro de string nao abre
    comentario: note = "//"; interrupts = <GIC_SPI 761 4>; na
    mesma linha passava (strip regex apagava o claim; dtc ve
    os dois). strip_comments e string-aware (lote 0445).
Interrupts sob pai nao-GIC (pio/eint 2 celulas, spmi) nao usam
o token GIC_SPI/GIC_PPI e ficam fora por construcao; a aridade
deles e do check-rodin-phandles/-arity-clock-irq-names.

check_texts() e puro (dict nome->texto + defconfig) p/ mutante
em memoria. Uso: check-rodin-dts-irq-doubleclaim.py [--root .]
Exit 0 PASS, 1 FAIL, 2 uso/IO. NAO-FLASHABLE, HW=0.
"""
import argparse
import collections
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DTS_DIR = "arch/arm64/boot/dts/mediatek"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
UART0_SPI = 761

# Censo exato em 06681ae (codigo, sem comentario/#define).
EXPECTED_SPI = frozenset({
    271, 280, 290, 291, 292, 301, 337, 338, 430, 431, 437, 438,
    441, 481, 488, 567, 575, 646, 647, 648, 649, 650, 654, 656,
    665, 666, 701, 705, 706, 707, 716, 717, 718, 719, 720, 721,
    722, 723, 748, 749, 750, 754, 761, 762, 763, 764, 769, 770,
    771, 772, 773, 835, 836, 837, 838, 839, 840, 841, 878, 879,
    892, 893,
})
EXPECTED_PPI = frozenset({9, 10, 11, 13, 14})
# Censo cru exato em 1438ea8: interrupts = <0 N flags> (0=GIC_SPI,
# 1=GIC_PPI); nenhum PPI cru. Shape de display e copia verbatim
# fora da serie: so 481/488 podem duplicar o token do rodin.dts.
EXPECTED_RAW_SPI = frozenset({
    302, 307, 353, 372, 373, 379, 400, 401, 402, 403, 404, 442,
    475, 481, 488, 564, 569, 570, 574, 667, 672, 678, 679, 697,
    698, 753, 755, 910,
})
EXPECTED_RAW_PPI = frozenset()
SHAPE_FILE = "mt6899-rodin-display-ports-shape.dts"
SHAPE_DUP_OK = frozenset({481, 488})
NUM = r"(?:0[xX][0-9a-fA-F]+|\d+)"
CLAIM_RE = re.compile(r"\bGIC_(SPI|PPI)\s+(" + NUM + r")\b")
INTERRUPTS_RE = re.compile(
    r"\binterrupts\s*=\s*((?:<[^>;]*>\s*,?\s*)+);")
RAW_CLAIM_RE = re.compile(
    r"<\s*(" + NUM + r")\s+(" + NUM + r")\s+"
    + NUM + r"\s*>")
INTERRUPTS_EXT_RE = re.compile(
    r"\binterrupts-extended\s*=\s*((?:<[^>;]*>\s*,?\s*)+);")
RAW_EXT_CLAIM_RE = re.compile(
    r"<\s*&[\w-]+\s+(" + NUM + r")\s+(" + NUM + r")\s+"
    + NUM + r"\s*>")


def _num(text):
    # Hex explicito; decimal como antes (sem octal do cpp).
    if text[:2].lower() == "0x":
        return int(text, 16)
    return int(text)


def strip_comments(text):
    # String-aware: "//" ou "/*" dentro de literal e dado, nao
    # comentario -- regex apagava o claim apos note = "//";
    # na mesma linha (fail-open, lote 0445). Preserva linhas.
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            out.append(c); i += 1
            while i < n:
                out.append(text[i])
                if text[i] == "\\" and i + 1 < n:
                    out.append(text[i + 1]); i += 2; continue
                i += 1
                if text[i - 1] in '"\n':
                    break
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                out.append(" "); i += 1
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            out.append("".join("\n" if ch == "\n" else " "
                               for ch in text[i:end]))
            i = end
        else:
            out.append(c); i += 1
    return "".join(out)


def check_texts(files, defconfig):
    errors = []
    if not files:
        errors.append("nenhum DTS/DTSI no conjunto (fail-closed)")
    claims = collections.defaultdict(list)
    token_claims = collections.defaultdict(list)
    raw_claims = collections.defaultdict(list)
    for name in sorted(files):
        code = strip_comments(files[name])
        for lineno, line in enumerate(code.splitlines(), 1):
            if re.match(r"\s*#\s*define\b", line):
                continue  # #define GIC_SPI 0 nao e claim
            for kind, num in CLAIM_RE.findall(line):
                site = f"{name}:{lineno}"
                token_claims[(kind, _num(num))].append(site)
                claims[(kind, _num(num))].append(site)
        # Forma crua <0|1 N flags> em interrupts[-extended]:
        # 3 celulas numericas; pai nao-GIC de 2 celulas (pio/
        # eint) nao casa, 1a celula != 0/1 (spmi/mt6363) idem.
        for prop_re, raw_re in (
                (INTERRUPTS_RE, RAW_CLAIM_RE),
                (INTERRUPTS_EXT_RE, RAW_EXT_CLAIM_RE)):
            for prop in prop_re.finditer(code):
                for m in raw_re.finditer(prop.group(1)):
                    tipo = _num(m.group(1))
                    if tipo not in (0, 1):
                        continue  # pai nao-GIC (spmi/mt6363)
                    kind = "SPI" if tipo == 0 else "PPI"
                    num = _num(m.group(2))
                    lineno = code.count(
                        "\n", 0, prop.start(1) + m.start()) + 1
                    site = f"{name}:{lineno}"
                    raw_claims[(kind, num)].append(site)
                    claims[(kind, num)].append(site)
    for (kind, num), sites in sorted(claims.items()):
        if len(sites) > 1:
            if (kind == "SPI" and num in SHAPE_DUP_OK
                    and len(sites) == 2 and sum(
                        site.startswith(SHAPE_FILE + ":")
                        for site in sites) == 1):
                continue  # copia verbatim do shape, fora da serie
            errors.append(
                f"double-claim GIC_{kind} {num}: "
                f"{' e '.join(sites)} (dois nos, uma linha; "
                f"flip de qualquer um disputa a IRQ)")
    for kind, expected in (("SPI", EXPECTED_SPI),
                           ("PPI", EXPECTED_PPI)):
        got = {num for (k, num) in token_claims if k == kind}
        for num in sorted(got - expected):
            errors.append(
                f"GIC_{kind} {num} fora do censo "
                f"({token_claims[(kind, num)][0]}; claim novo "
                f"exige atualizar o censo no mesmo patch)")
        for num in sorted(expected - got):
            errors.append(
                f"GIC_{kind} {num} do censo sumiu do DTS "
                f"(apagar/renumerar IRQ em silencio)")
    for kind, expected in (("SPI", EXPECTED_RAW_SPI),
                           ("PPI", EXPECTED_RAW_PPI)):
        got = {num for (k, num) in raw_claims if k == kind}
        for num in sorted(got - expected):
            errors.append(
                f"GIC_{kind} {num} cru fora do censo cru "
                f"({raw_claims[(kind, num)][0]}; claim novo "
                f"exige atualizar o censo cru no mesmo patch)")
        for num in sorted(expected - got):
            errors.append(
                f"GIC_{kind} {num} do censo cru sumiu do DTS "
                f"(apagar/renumerar IRQ em silencio)")
    uart0 = claims.get(("SPI", UART0_SPI), [])
    if len(uart0) != 1 or not uart0[0].startswith("mt6899.dtsi:"):
        errors.append(
            f"ancora uart0: GIC_SPI {UART0_SPI} deve ser 1x em "
            f"mt6899.dtsi, veio {uart0}")
    pins = re.findall(r"^CONFIG_SERIAL_8250_MT6577=.*$",
                      defconfig, flags=re.M)
    if pins != ["CONFIG_SERIAL_8250_MT6577=y"]:
        errors.append(
            "defconfig: CONFIG_SERIAL_8250_MT6577=y exatamente "
            f"1x (driver do unico okay &uart0), veio {pins}")
    census = {
        "spi": len({n for (k, n) in token_claims if k == "SPI"}),
        "ppi": len({n for (k, n) in token_claims if k == "PPI"}),
        "raw_spi": len({n for (k, n) in raw_claims
                        if k == "SPI"}),
        "raw_ppi": len({n for (k, n) in raw_claims
                        if k == "PPI"}),
        "uart0_spi": UART0_SPI,
    }
    return errors, census


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(ROOT))
    args = ap.parse_args()
    root = pathlib.Path(args.root)
    try:
        files = {p.name: p.read_text()
                 for p in sorted((root / DTS_DIR).glob("*.dts*"))}
        defconfig = (root / DEFCONFIG).read_text()
    except OSError as exc:
        print(f"FAIL: leitura: {exc}", file=sys.stderr)
        return 2
    errors, census = check_texts(files, defconfig)
    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1
    print(f"PASS: irq-doubleclaim ({census['spi']} GIC_SPI + "
          f"{census['ppi']} GIC_PPI token + "
          f"{census['raw_spi']} GIC_SPI crus unicos, "
          f"censo exato, "
          f"uart0 SPI {census['uart0_spi']} 1x + "
          f"SERIAL_8250_MT6577=y)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
