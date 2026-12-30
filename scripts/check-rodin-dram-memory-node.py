#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Gate fail-closed: no memory/DRAM rodin (MT6899) 7.3, NAO-FLASHABLE.

Furo que fecha (reposicao-1620 lane07, main 39a3205): o unico pin do
mapa de DRAM era substring em check-rodin-memory-failclosed.py --
`"reg = <0 0x40000000 0 0x40000000>;" in dts` sobre mt6899-rodin.dts,
sem strip de comentarios e sem contar nos. Passavam verdes:
  - segundo no memory@<banco inventado> (mapa DRAM nao medido; dtc
    aceita, binding generico aceita, nenhum checker contava nos);
  - reg real alterado com a substring antiga preservada num
    comentario (o pin casava o comentario, nao o no);
  - no memory definido num .dtsi do SoC (checker so lia o board);
  - device_type removido/trocado, prop extra no no (ex.:
    linux,usable-memory-range) ou reg com 2 tuplas (2 bancos).
O placeholder vendor e 1 GiB em 0x40000000 e o LK patcha o tamanho
real no boot (12 GiB nesta unidade): qualquer outro banco/tamanho
escrito na arvore e claim de DRAM sem fonte primaria nem prova HW.

Regra: exatamente um no memory em todos os .dts/.dtsi de
arch/arm64/boot/dts/mediatek, somente em mt6899-rodin.dts, sem
label (label habilita override &label em outro arquivo), unit
40000000, corpo exato device_type="memory" + reg de uma tupla
<0 0x40000000 0 0x40000000>, sem prop extra/duplicada/filho.
linux,usable-memory-range e /delete-node/ de memory reprovam em
qualquer arquivo. Comentarios nao contam (strip antes de ler).

Furo fechado (lane 0214, main a7e80ab): o scan FDT de memoria do
kernel casa device_type="memory", nao o nome do no. Um segundo
banco com outro nome (ex.: banco-inventado@80000000 {
device_type="memory"; reg=<...>; }) nao era contado e passava
verde. Regra extra: exatamente um device_type="memory" em todos
os arquivos (o do no canonico) e todo device_type tem de ser
string simples -- byte-array/lista pode codificar "memory" sem
a substring e reprova fail-closed.
Furos fechados (lane 0294-retry/lote-0302, main 173d6ac): o no
canonico nao tinha label, mas override por path nao precisa de
label -- &{/memory@40000000} { reg = <banco inventado>; },
/delete-node/ &{/memory@40000000};, alias dram =
&{/memory@40000000} + &dram { reg = ...; } e overlay
target-path="/memory@40000000" passavam verdes (NODE exige
'memory {' e o delete-node so casava &label/nome). Tambem
passava 2o banco escondido atras de "//" ou "/*" dentro de
string (strip de comentarios nao era string-aware: apagava
codigo real que o dtc ve) e #include fora do diretorio
escaneado (../x.dtsi, "x.h" local) trazendo no nao contado.
Regra extra: referencia por path a componente memory,
target-path p/ memory e include nao escaneado reprovam;
strip de comentarios respeita string literal.
Furo fechado (lote 0394, main a536ddf): escape octal em string
o dtc decodifica -- device_type = "memor\171"; vira "memory" no
DTB (provado com dtc 1.7.0) e "memory\0..." casa no strcmp do
scan FDT, mas a comparacao literal nao contava nenhum dos dois:
2o banco com outro nome passava verde. Mesmo truque em
target-path ("/memor\171@40000000") e em /include/ com escape
decodificando p/ fora do diretorio escaneado. Regra extra:
escape (backslash) em valor de device_type, target-path ou
alvo de include reprova fail-closed -- os valores legitimos
da arvore (memory/cpu/pci, paths, includes locais) nao usam
escape nenhum.
Furo fechado (lote 0419, main 368b15e): computed include do
cpp -- #define X "../evil.dtsi" + #include X -- nao tinha
literal nenhum no #include, o regex de include nao casava e
arquivo fora do diretorio escaneado trazia 2o banco verde
(provado: mutante PASS no checker, cpp expande a macro).
Mesma familia: "# include" com espaco, #import e
#include_next (buscam fora do diretorio). Regra extra: so
#include//include/ com alvo literal; qualquer outra forma
de diretiva de include reprova fail-closed.
Furo fechado (lote 0443): splice cpp \\<newline> nao era
normalizado -- devi\\<nl>ce_type="memory" vira device_type
no cpp (fase 2, antes do dtc) e 2o banco passava verde.
Regra extra: remover splice antes do strip/scan.
HW=0/190: nada aqui autoriza flash/probe; flip exige fonte
primaria do mapa + prova HW + OK do Deivison.

Uso: check-rodin-dram-memory-node.py [--root DIR]
Exit 0 = pass, 1 = gate violado, 2 = entrada ruim.
"""
import argparse
import re
import sys
from pathlib import Path

DTS_DIR = "arch/arm64/boot/dts/mediatek"
BOARD = "mt6899-rodin.dts"
WANT_REG = [0, 0x40000000, 0, 0x40000000]
NODE = re.compile(
    r"(?<![\w-])(?:(?P<label>[\w-]+)\s*:\s*)?"
    r"(?<![\w-])memory(?:@(?P<unit>[0-9a-fA-F]+))?\s*\{")


def strip_comments(text):
    # String-aware: "//" ou "/*" dentro de string literal nao e
    # comentario -- sem isto, model = "//"; <2o banco na linha>
    # sumia do scan mas continuava no DTB que o dtc gera.
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def balanced(text, start):
    depth, i = 1, start
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return None if depth else text[start:i - 1]


def check(files):
    """files: {nome: texto} dos .dts/.dtsi mediatek. Retorna erros."""
    erros = []
    if BOARD not in files:
        return [f"{BOARD} ausente (fail-closed, nao skip)"]
    achados = []
    dt_memory = 0
    for nome in sorted(files):
        # cpp fase 2 apaga splice \<newline> antes do dtc:
        # devi\\<nl>ce_type vira device_type; normalizar antes
        # do scan, senao 2o banco spliced passa invisivel.
        t = strip_comments(re.sub(r"\\(?:\r\n|\n|\r)", "",
                                  files[nome]))
        # O scan FDT de memoria casa device_type, nao o nome do
        # no: contar todo device_type, nao so o do no memory.
        for m in re.finditer(
                r"(?<![\w,-])device_type\s*=\s*([^;]*);", t):
            valor = m.group(1).strip()
            simples = re.fullmatch(r'"([^"]*)"', valor)
            if not simples:
                erros.append(f"{nome}: device_type nao e string "
                             f"simples ({valor!r}); byte-array/"
                             "lista pode codificar \"memory\"")
            elif "\\" in simples.group(1):
                # dtc decodifica escape octal: "memor\171" vira
                # "memory" no DTB e "memory\0..." casa no
                # strcmp do scan FDT; literal nao contaria.
                erros.append(f"{nome}: device_type com escape "
                             f"({valor!r}); dtc decodifica p/ "
                             "\"memory\"/NUL sem a substring")
            elif simples.group(1) == "memory":
                dt_memory += 1
        if "linux,usable-memory-range" in t:
            erros.append(f"{nome}: linux,usable-memory-range "
                         "(recorte de DRAM sem fonte primaria)")
        if re.search(r"/delete-node/\s*&?\w*memory", t):
            erros.append(f"{nome}: /delete-node/ de memory")
        # Override/delete/alias por path dispensa label:
        # &{/memory@40000000} { reg = <inventado>; }; reescreve
        # o no canonico sem casar NODE nem /delete-node/ &label.
        for m in re.finditer(r"&\s*\{([^}]*)\}", t):
            partes = [p.split("@")[0].strip()
                      for p in m.group(1).split("/")]
            if "memory" in partes:
                erros.append(f"{nome}: referencia por path a "
                             f"memory &{{{m.group(1).strip()}}} "
                             "(override/delete/alias sem label)")
        for m in re.finditer(r'target-path\s*=\s*"([^"]*)"', t):
            # Escape decodifica no dtc: "/memor\171@40000000"
            # mira o no canonico sem a substring /memory.
            if "\\" in m.group(1) or re.search(
                    r"/memory(?:@[^/]*)?(?:/|$)", m.group(1)):
                erros.append(f"{nome}: overlay target-path p/ "
                             f"memory ({m.group(1)!r})")
        # Include fora do scan (outro dir, .h local) pode trazer
        # no memory nao contado; so vale .dts/.dtsi local
        # escaneado ou <dt-bindings/...h>.
        for m in re.finditer(
                r'(#[ \t]*include(?:_next)?\b|#[ \t]*import\b'
                r'|/include/)\s*(?:"([^"]+)"|<([^>]+)>)?', t):
            alvo = m.group(2) or m.group(3)
            if alvo is None or "include_next" in m.group(1) \
                    or "import" in m.group(1):
                # Computed include (#define X "../x.dtsi" +
                # #include X): cpp expande a macro e traz
                # arquivo fora do scan sem literal no
                # #include; #import/#include_next buscam fora
                # do diretorio. So alvo literal e escaneavel.
                erros.append(f"{nome}: include nao literal "
                             f"{m.group(1)!r} (macro/import/"
                             "include_next pode trazer no memory "
                             "fora do scan)")
                continue
            if m.group(3):
                ok = alvo.startswith("dt-bindings/") and \
                    alvo.endswith(".h")
            else:
                ok = "/" not in alvo and \
                    alvo.endswith((".dts", ".dtsi"))
            if "\\" in alvo:
                # /include/ decodifica escape no dtc: alvo sem
                # "/" literal pode virar "../x.dtsi" fora do scan.
                ok = False
            if not ok:
                erros.append(f"{nome}: include nao escaneado "
                             f"{alvo!r} (pode trazer no memory)")
        for m in NODE.finditer(t):
            # reserved-memory { e filhos *-memory { nao sao o no:
            # o regex exige 'memory' como nome inteiro do no.
            corpo = balanced(t, m.end())
            achados.append((nome, m.group("label"),
                            m.group("unit"), corpo))
    if dt_memory != 1:
        erros.append(f"esperado exatamente 1 device_type="
                     f"\"memory\", achados {dt_memory} (banco "
                     "DRAM pode ter outro nome de no)")
    if len(achados) != 1:
        erros.append(f"esperado exatamente 1 no memory, "
                     f"achados {len(achados)}: "
                     f"{[a[0] for a in achados]}")
        return erros
    nome, label, unit, corpo = achados[0]
    if nome != BOARD:
        erros.append(f"no memory em {nome}, so pode em {BOARD}")
    if label:
        erros.append(f"no memory com label {label!r} "
                     "(habilita override &label fora do board)")
    if unit is None or int(unit, 16) != 0x40000000:
        erros.append(f"unit-address memory@{unit}, esperado 40000000")
    if corpo is None:
        erros.append("corpo do no memory desbalanceado")
        return erros
    if "{" in corpo:
        erros.append("no memory com filho (shape nao provado)")
    props = re.findall(r"(?<![\w,-])([\w,-]+)\s*(?:=|;)", corpo)
    if sorted(props) != ["device_type", "reg"]:
        erros.append(f"props do no memory {sorted(props)}, "
                     "esperado exato [device_type, reg]")
    if len(props) != len(set(props)):
        erros.append("prop duplicada no no memory (last-wins)")
    dt = re.search(r'device_type\s*=\s*"([^"]*)"\s*;', corpo)
    if not dt or dt.group(1) != "memory":
        erros.append('device_type != "memory" no no memory')
    reg = re.search(r"(?<![\w,-])reg\s*=\s*<([^>]*)>\s*;", corpo)
    celulas = None
    if reg:
        try:
            celulas = [int(x, 0) for x in reg.group(1).split()]
        except ValueError:
            celulas = None
    if celulas != WANT_REG:
        erros.append(f"reg do no memory {celulas}, esperado "
                     f"placeholder vendor {WANT_REG} (1 tupla; "
                     "LK patcha o real, nao inventar banco)")
    return erros


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(
        Path(__file__).resolve().parents[1]))
    args = ap.parse_args()
    d = Path(args.root) / DTS_DIR
    try:
        files = {p.name: p.read_text()
                 for p in sorted(d.iterdir())
                 if p.suffix in (".dts", ".dtsi")}
    except OSError as e:
        print(f"FAIL dram-memory-node: {e}", file=sys.stderr)
        return 2
    if not files:
        print(f"FAIL dram-memory-node: {d} vazio", file=sys.stderr)
        return 2
    erros = check(files)
    for e in erros:
        print(f"FAIL dram-memory-node: {e}", file=sys.stderr)
    if erros:
        return 1
    print("dram-memory-node OK: 1 no memory@40000000 placeholder "
          "vendor 1GiB, sem banco/recorte inventado (HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
