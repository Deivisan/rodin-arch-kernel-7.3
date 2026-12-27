#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed closed-allowlist checker: MT6899 LVTS props (rodin, 7.3).

NAO-FLASHABLE, HW=0, authorizes_flip sempre false. Somente leitura.

Angulo novo vs checkers LVTS existentes (check-lvts-dts-exact.py,
check_lvts_calib_cooling.py, pin e7f4029): eles conferem valores
(reg/SPIs/canais/trips) e uma DENYLIST de props de provider
(clocks/resets/nvmem-cells/power-domains/cooling). Qualquer outra
prop intrusa -- mediatek,* arbitraria, thermal-governor,
sustainable-power, dmas, iommus, boolean sem valor -- no no LVTS,
numa zona ou num trip passaria. Aqui a allowlist e FECHADA e exata:
prop fora da lista, prop duplicada, prop faltante, filho nao
previsto ou /delete-* reprova, nos tres niveis + override &lvts
da board + containers thermal-zones/trips (zero props).

Uso: check-lvts-prop-allowlist.py [--dtsi FILE] [--board FILE]
Exit: 0 PASS estrutural, 1 bloqueado, 2 ilegivel.
"""
import argparse
import json
import re
import sys
from pathlib import Path

# Allowlist fechada e exata por escopo (medida no DTS pin e7f4029).
ALLOW = {
    "lvts": {"compatible", "#thermal-sensor-cells", "reg",
             "interrupts", "status"},
    "board-override": {"status"},
    "thermal-zones": set(),
    "zone": {"status", "polling-delay", "polling-delay-passive",
             "thermal-sensors"},
    "trips": set(),
    "trip": {"temperature", "hysteresis", "type"},
}
# Filhos permitidos por escopo: (min, max, escopo-filho ou None=nome livre)
CHILDREN = {
    "lvts": (0, 0, None),
    "board-override": (0, 0, None),
    "thermal-zones": (29, 29, "zone"),
    "zone": (1, 1, "trips"),
    "trips": (1, 1, "trip"),
    "trip": (0, 0, None),
}
EXPECTED_ZONES = 29


def strip_c_comments(text):
    """Remove /* */ e // sem apagar conteudo entre aspas."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            out.append(" ")
        elif text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif text[i] in "\"'":
            q, j = text[i], i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == q:
                    j += 1
                    break
                if text[j] == "\n" and q == "'":
                    break
                j += 1
            out.append(text[i:j])
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def extract_body(text, anchor_re):
    """Corpo {...} do primeiro match da ancora, brace-matched e
    string-aware. Retorna None se nao achar/fechar."""
    m = re.search(anchor_re, text)
    if not m:
        return None
    i = text.index("{", m.start())
    depth, j, n = 0, i, len(text)
    while j < n:
        c = text[j]
        if c in "\"'":
            q = c
            j += 1
            while j < n and text[j] != q:
                j += 2 if text[j] == "\\" else 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[i + 1:j]
        j += 1
    return None


def parse_body(body):
    """(props: [(nome, valor)], filhos: [(nome, corpo)]) de um corpo
    DTS. Levanta ValueError em sintaxe nao reconhecida (fail-closed:
    statement que nao e prop nem filho nao passa em silencio)."""
    props, children = [], []
    i, n = 0, len(body)
    while True:
        while i < n and body[i].isspace():
            i += 1
        if i >= n:
            return props, children
        # Cabecalho ate o primeiro ';' (prop) ou '{' (filho), fora de string.
        j = i
        while j < n:
            c = body[j]
            if c in "\"'":
                q = c
                j += 1
                while j < n and body[j] != q:
                    j += 2 if body[j] == "\\" else 1
                j += 1
                continue
            if c in ";{":
                break
            j += 1
        if j >= n:
            raise ValueError(f"statement sem terminador: {body[i:i+40]!r}")
        head = body[i:j].strip()
        if body[j] == ";":
            if not head:
                raise ValueError("statement vazio ';'")
            name, eq, value = head.partition("=")
            name = name.strip()
            # Nome de prop DTS: sem espacos; label: nome nao e prop.
            if not re.fullmatch(r"[#A-Za-z0-9_,.+@/-]+", name) \
                    or ":" in name:
                raise ValueError(f"prop invalida: {head[:40]!r}")
            props.append((name, value.strip() if eq else None))
            i = j + 1
        else:
            # Filho: [label:] nome[@unit] { ... };
            name = head.rsplit(":", 1)[-1].strip()
            if not re.fullmatch(r"[A-Za-z0-9_,.+@/-]+", name):
                raise ValueError(f"filho invalido: {head[:40]!r}")
            inner = extract_body(body[j:], r"\{")
            if inner is None:
                raise ValueError(f"filho sem fechar: {name}")
            children.append((name, inner))
            # Avanca alem de '};' correspondente.
            k = j + 1 + len(inner) + 1  # '{' + corpo + '}'
            while k < n and body[k].isspace():
                k += 1
            if k >= n or body[k] != ";":
                raise ValueError(f"filho sem ';' apos }}: {name}")
            i = k + 1


def check_scope(scope, label, body, errors):
    """Allowlist exata de props + filhos previstos, recursivo."""
    try:
        props, children = parse_body(body)
    except ValueError as exc:
        errors.append(f"{label}:PARSE:{exc}")
        return
    names = [p for p, _ in props]
    for name in names:
        if name.startswith("/delete-") or name not in ALLOW[scope]:
            errors.append(f"{label}:PROP_FORA_ALLOWLIST:{name}")
    for name in sorted(set(names)):
        if names.count(name) > 1:
            errors.append(f"{label}:PROP_DUPLICADA:{name}")
    for name in sorted(ALLOW[scope] - set(names)):
        errors.append(f"{label}:PROP_FALTANTE:{name}")
    lo, hi, child_scope = CHILDREN[scope]
    if not lo <= len(children) <= hi:
        errors.append(
            f"{label}:FILHOS={len(children)} esperado {lo}..{hi}")
    # status, onde existe, continua disabled (allowlist nao vira flip).
    for name, value in props:
        if name == "status" and value != '"disabled"':
            errors.append(f"{label}:STATUS!=\"disabled\":{value}")
    for child_name, child_body in children:
        if scope == "zone" and child_name != "trips":
            errors.append(f"{label}:FILHO_NAO_PREVISTO:{child_name}")
            continue
        if child_scope is None:
            errors.append(f"{label}:FILHO_NAO_PREVISTO:{child_name}")
            continue
        check_scope(child_scope, f"{label}/{child_name}",
                    child_body, errors)


def check(dtsi_raw, board_raw):
    errors = []
    dtsi = strip_c_comments(dtsi_raw)
    board = strip_c_comments(board_raw)
    if "/delete-" in dtsi or "/delete-" in board:
        errors.append("DELETE_NODE_OU_PROP_PRESENTE")
    lvts = extract_body(dtsi, r"lvts:\s*thermal-sensor@10315000\s*\{")
    if lvts is None:
        errors.append("LVTS_NO_NAO_ENCONTRADO")
    else:
        check_scope("lvts", "lvts", lvts, errors)
    zones = extract_body(dtsi, r"(?<![\w-])thermal-zones\s*\{")
    if zones is None:
        errors.append("THERMAL_ZONES_NAO_ENCONTRADO")
    else:
        check_scope("thermal-zones", "thermal-zones", zones, errors)
    override = extract_body(board, r"&lvts\s*\{")
    if override is None:
        errors.append("BOARD_OVERRIDE_LVTS_NAO_ENCONTRADO")
    else:
        check_scope("board-override", "&lvts(board)", override, errors)
    # Nenhum outro &lvts { ... } escondido na board alem do conferido.
    if len(re.findall(r"&lvts\s*\{", board)) != 1:
        errors.append("BOARD_OVERRIDE_LVTS!=1")
    return errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dtsi", default="arch/arm64/boot/dts/mediatek/"
                    "mt6899.dtsi")
    ap.add_argument("--board", default="arch/arm64/boot/dts/mediatek/"
                    "mt6899-rodin.dts")
    args = ap.parse_args()
    try:
        dtsi_raw = Path(args.dtsi).read_text()
        board_raw = Path(args.board).read_text()
    except OSError as exc:
        print(json.dumps({"result": "UNREADABLE", "error": str(exc),
                          "authorizes_flip": False}))
        return 2
    errors = check(dtsi_raw, board_raw)
    print(json.dumps({
        "result": "PASS" if not errors else "FAIL",
        "checker": "check-lvts-prop-allowlist",
        "allowlist": {k: sorted(v) for k, v in ALLOW.items()},
        "zones_expected": EXPECTED_ZONES,
        "errors": errors,
        "authorizes_flip": False,
        "hw": "0/190 NAO-FLASHABLE",
    }, indent=2, ensure_ascii=False))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
