#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate battery/fuel-gauge MT6363/MT6899 (rodin) -- fail-closed, HW=0.

Escopo distinto dos checkers existentes: check-rodin-bateria-et7480.py
valida o driver diag/ET7480 e check-rodin-charger-gates-anti-decoy.py
fixa 3 fragmentos nomeados. Este varre TODOS os .dts/.dtsi de
arch/arm64/boot/dts/mediatek/ (um flip num fragmento novo nao escapa):
no/override cujo label, nome ou compatible casa fuel|battery|gauge|
bq28z610|mt6363 com status="okay"/"ok" direto reprova -- o gate esta
fechado (et7480/psy/limits=0, sem prova HW nao ha flip). Definicao de
fuel/battery/gauge sem status explicito tambem reprova (default DT e
habilitado). Flip indireto tambem reprova: /delete-property/ status;
(remove o disabled) e overlay fragment/target(-path) p/ no
fuel/battery/gauge com status="okay"/delete no __overlay__.
Comentarios sao removidos antes do parse (decoy nao
conta). Arquivo esperado ausente, varredura vazia ou gate enfraquecido
reprovam. Nao toca no charger (driver proprio, lote-2033).

Uso: check-rodin-battery-fuelgauge-gate.py [raiz]
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    pathlib.Path(__file__).resolve().parents[1]
DTS_DIR = "arch/arm64/boot/dts/mediatek"
EXPECTED = [
    f"{DTS_DIR}/mt6899-charger-battery.dtsi",
    f"{DTS_DIR}/mt6899-mt6363.dtsi",
    f"{DTS_DIR}/mt6899-rodin.dts",
    "drivers/power/supply/rodin-battery-gate.h",
    "drivers/power/supply/rodin-battery-diag.c",
]
# (label, compatible) que tem de existir disabled no fragmento charger.
PINNED = [("fuel_gauge", "ti,bq28z610"),
          ("mt6375_gauge", "mediatek,mt6375-gauge")]
IDENT = re.compile(r"fuel|battery|bateria|gauge|bq28z610|mt6363", re.I)
STRICT = re.compile(r"fuel|battery|bateria|gauge|bq28z610", re.I)
# status pode vir com label(s) de propriedade (x: status = ...) e como
# string-list (status = "okay", "disabled";): dtc so avisa
# (status_is_string) e o kernel le a 1a string (of_get_property), ou
# seja "okay" habilita -- regex estrito demais nao reconhecia a prop
# e o override passava como "sem status" (fail-open). Captura a 1a.
STATUS = re.compile(
    r'^\s*(?:[A-Za-z_][A-Za-z0-9_]*\s*:\s*)*status\s*=\s*'
    r'"([^"]*)"(?:\s*,\s*"[^"]*")*\s*$')
COMPAT = re.compile(r'^\s*compatible\s*=\s*"([^"]*)"')
# Remover o status="disabled" reabilita o no (default DT = okay):
# /delete-property/ status; num override/overlay e um flip sem "okay".
DELETE_STATUS = re.compile(r"^/delete-property/\s+status$")
# Overlay: fragment { target=<&fuel_gauge>; __overlay__ { ... }; }
# nao carrega label/compatible proprios -- a identidade vem do alvo.
TARGET = re.compile(r"^target\s*=\s*<&([A-Za-z0-9_]+)>\s*$")
TARGET_PATH = re.compile(r'^target-path\s*=\s*"([^"]*)"\s*$')
ALIAS = re.compile(r"^([A-Za-z0-9_-]+)\s*=\s*&([A-Za-z0-9_]+)$")
ALIAS_PATH = re.compile(r'^([A-Za-z0-9_-]+)\s*=\s*"([^"]*)"$')
# Labels/aliases que apontam p/ no fuel/battery/gauge: &alias nao
# carrega identidade no header, entao sem resolver o alias um
# &bat { status = "okay"; } (bat = &fuel_gauge) escapa do gate.
SENSITIVE = {label for label, _ in PINNED}
# Nomes (ultimo segmento do path) de nos ident: &{/soc/.../bms@55}
# nao casa IDENT se o no pinned for renomeado p/ nome opaco.
SENSITIVE_NAMES = set()


def fail(msg):
    print(f"FAIL battery-fuelgauge-gate: {msg}")
    sys.exit(1)


def read(rel):
    p = ROOT / rel
    if not p.is_file():
        fail(f"arquivo esperado ausente: {rel}")
    return p.read_text(errors="replace")


def strip_comments(text):
    """Remove /* */ e // preservando strings (status vive em string)."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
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


def _skip_string(body, i):
    """Indice apos a string que comeca em i (com escapes)."""
    j, n = i + 1, len(body)
    while j < n and body[j] != '"':
        j += 2 if body[j] == "\\" else 1
    return min(j + 1, n)


def parse(body):
    """(props diretas, [(header, corpo)]) por brace-matching.

    String-aware: "}"/"{" dentro de string (ex.: foo = "}"; antes de
    status = "okay";) e dado valido em DTS, nao fecha/abre no -- sem
    isto o brace-matching encerra o no na string e o status seguinte
    cai fora do parse (fail-open). Idem referencia por caminho
    &{/soc/.../fuel-gauge@55} { status = "okay"; }: o "{" do caminho
    nao abre o corpo -- sem tratar &{...} como token atomico o header
    vira "&", o corpo vira o caminho e o status cai num no anonimo
    (fail-open; dtc aceita e flipa o no pinned).
    """
    props, nodes, i, n = [], [], 0, len(body)
    while i < n:
        j = i
        while j < n and body[j] not in "{;":
            if body[j] == '"':
                j = _skip_string(body, j)
            elif body[j] == "&":
                k = j + 1
                while k < n and body[k] in " \t\r\n":
                    k += 1
                if k < n and body[k] == "{":
                    end = body.find("}", k + 1)
                    if end < 0:
                        fail("referencia &{path} nao fechada em DTS")
                    j = end + 1
                else:
                    j += 1
            else:
                j += 1
        if j >= n:
            break
        # #include/#define nao tem ';': fora do header/prop seguinte.
        chunk = "\n".join(
            ln for ln in body[i:j].splitlines()
            if not ln.lstrip().startswith("#")).strip()
        if body[j] == "{":
            chunk = chunk.splitlines()[-1].strip() if chunk else ""
        if body[j] == ";":
            if chunk:
                props.append(chunk)
            i = j + 1
            continue
        depth, k = 1, j + 1
        while k < n and depth:
            if body[k] == '"':
                k = _skip_string(body, k)
                continue
            depth += (body[k] == "{") - (body[k] == "}")
            k += 1
        if depth:
            fail("chave nao fechada em DTS")
        nodes.append((chunk, body[j + 1:k - 1]))
        i = k
    return props, nodes


def collect_sensitive(header, body):
    """Labels de nos ident + aliases p/ eles (chamado ate estabilizar,
    pois alias pode apontar p/ alias definido depois/outro arquivo)."""
    props, children = parse(body)
    compats = [s for p in props if COMPAT.match(p)
               for s in re.findall(r'"([^"]*)"', p)]
    if IDENT.search(header) or any(IDENT.search(c) for c in compats):
        SENSITIVE.update(x.strip() for x in header.split(":")[:-1])
        name = header.split(":")[-1].strip()
        if name and not name.startswith("&"):
            SENSITIVE_NAMES.add(name)
    if header.split(":")[-1].strip() == "aliases":
        for p in props:
            if (m := ALIAS.match(p)) and (IDENT.search(m.group(2))
                                          or m.group(2) in SENSITIVE):
                SENSITIVE.add(m.group(1))
            elif (m := ALIAS_PATH.match(p)) and IDENT.search(m.group(2)):
                SENSITIVE.add(m.group(1))
    for child_header, child_body in children:
        collect_sensitive(child_header, child_body)


def check_node(header, body, where, pinned, inherited=False):
    props, children = parse(body)
    statuses = [m.group(1) for p in props if (m := STATUS.match(p))]
    # Todas as strings do compatible: o driver casa qualquer uma,
    # nao so a primeira (2a string nao pode esconder fuel-gauge).
    compats = [s for p in props if COMPAT.match(p)
               for s in re.findall(r'"([^"]*)"', p)]
    ref = header[1:].strip() if header.startswith("&") else ""
    path_tail = ""
    if ref.startswith("{") and ref.endswith("}"):
        path_tail = ref[1:-1].strip().rstrip("/").rsplit("/", 1)[-1]
    ident = inherited or ref in SENSITIVE or \
        path_tail in SENSITIVE_NAMES or bool(
            IDENT.search(header)) or any(IDENT.search(c) for c in compats)
    # Alvo de overlay fuel/battery/gauge: filhos (__overlay__) herdam
    # a identidade, senao status="okay" la dentro escapa do parse.
    target_ident = any(
        (m := TARGET.match(p)) and (IDENT.search(m.group(1)) or
                                    m.group(1) in SENSITIVE)
        or (m := TARGET_PATH.match(p)) and IDENT.search(m.group(1))
        for p in props)
    if ident and any(DELETE_STATUS.match(p) for p in props):
        fail(f"{where}: {header!r} /delete-property/ status remove o "
             "disabled (default okay) sem gate (HW=0)")
    if ident:
        if len(statuses) > 1:
            fail(f"{where}: {header!r} status duplicado {statuses}")
        if statuses and statuses[0] in ("okay", "ok"):
            fail(f"{where}: {header!r} status={statuses[0]!r} sem gate "
                 "(HW=0, et7480/psy/limits nao provados)")
        if statuses and statuses[0] != "disabled":
            fail(f"{where}: {header!r} status invalido {statuses[0]!r}")
        strict = bool(STRICT.search(header)) or any(
            STRICT.search(c) for c in compats)
        # Definicao (nao &override) strict sem status = habilitado no DT.
        if strict and not header.startswith("&") and not statuses:
            fail(f"{where}: {header!r} sem status explicito (default okay)")
        if any(p.startswith("monitored-battery") for p in props):
            fail(f"{where}: {header!r} monitored-battery sem bateria "
                 "validada em HW")
        for label, compat in PINNED:
            if header.split(":")[0].strip() == label:
                if compat not in compats or statuses != ["disabled"]:
                    fail(f"{where}: {label} nao e {compat} disabled")
                pinned.add(label)
    for child_header, child_body in children:
        check_node(child_header, child_body, where, pinned,
                   inherited=target_ident or inherited)


def main():
    texts = {rel: read(rel) for rel in EXPECTED}
    # Gate fechado e imposto: enfraquecer qualquer trava reprova.
    for needle in ("!in->et7480_present", "!in->fuel_gauge_psy_present",
                   "!in->limits_validated"):
        if needle not in texts[EXPECTED[3]]:
            fail(f"gate sem {needle!r}")
    for needle in (".et7480_present = 0", ".fuel_gauge_psy_present = 0",
                   ".limits_validated = 0"):
        if needle not in texts[EXPECTED[4]]:
            fail(f"diag sem {needle!r} (gate aberto sem prova HW)")
    dts_dir = ROOT / DTS_DIR
    if not dts_dir.is_dir():
        fail(f"diretorio esperado ausente: {DTS_DIR}")
    files = sorted(p for p in dts_dir.iterdir()
                   if p.suffix in (".dts", ".dtsi") and p.is_file())
    if not files:
        fail(f"varredura vazia em {DTS_DIR}")
    trees = []
    for path in files:
        rel = f"{DTS_DIR}/{path.name}"
        text = texts.get(rel) or path.read_text(errors="replace")
        _, nodes = parse(strip_comments(text))
        trees.append((rel, nodes))
    size = -1
    while len(SENSITIVE) != size:
        size = len(SENSITIVE)
        for _, nodes in trees:
            for header, body in nodes:
                collect_sensitive(header, body)
    pinned = set()
    for rel, nodes in trees:
        for header, body in nodes:
            check_node(header, body, rel, pinned)
    missing = {label for label, _ in PINNED} - pinned
    if missing:
        fail(f"no(s) esperado(s) ausente(s): {sorted(missing)}")
    print(f"PASS battery-fuelgauge-gate: {len(files)} DTS varridos, "
          f"{sorted(pinned)} disabled, gate fechado")
    return 0


if __name__ == "__main__":
    sys.exit(main())
