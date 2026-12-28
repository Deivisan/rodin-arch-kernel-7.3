#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed pin do enum de status DTS/binding (rodin MT6899, 7.3).

NAO-FLASHABLE, HW=0, sem flip: nenhum status e alterado aqui.

O buraco: gpu/xsphy/mtu3/xhci sao os unicos bindings com
status enum [disabled, okay] (os demais sao const disabled ou
enum [disabled]).  O enum sozinho nao prova nada -- um flip
so-DTS disabled->okay e "valido" para o schema, e os expanders
de fonte existentes (dts-integrity, dts-disabled-coerente,
dts-okay-driver) descartam #include <...> nao-dt-bindings, logo
um flip escondido num header angle-incluido (cpp resolve via
-I include/, dtc mescla, last-wins) passava nas guardas de
fonte e so morria no checker de DTB do build.  /delete-node/
no topo tambem e pulado em silencio pelo parser do
dts-integrity (redefinir sem status = implicit-okay).

Este checker fecha a camada de fonte, sem depender de dtc:

  B1 censo fechado: exatamente os 4 bindings pinados podem ter
     enum contendo "okay"; enum novo/ampliado, const "okay" ou
     valor fora de {disabled, okay} em qualquer binding = FAIL.
     Binding pinado que perde o enum = FAIL (mudar o gate exige
     atualizar o pin no mesmo patch, revisado).
  B2 gate allOf intacto nos 4: status=okay exige TODOS os
     providers e status=disabled proibe TODOS (conjuntos iguais
     e nao-vazios); exemplo com status="okay" = FAIL.
  D1 todo status em arch/arm64/boot/dts/mediatek/*.{dts,dtsi}
     (closure ou nao, shape incluso) e string simples
     "disabled", exceto exatamente um "okay" em
     mt6899-rodin.dts (pin &uart0).  "ok", macro, multi-string,
     status booleano ou celula = FAIL.
  D2 bypass de expansao proibido em qualquer DTS/DTSI:
     #include <...> fora de dt-bindings/, /include/,
     /delete-node/, /delete-property/, /plugin/ = FAIL.
     Backslash-newline (splice do cpp) tambem: sta\<newline>tus
     = "okay" some do regex D1 mas o dtc ve status = "okay"
     (censo na main: 0 splices, proibir nao gera falso positivo).
  Piso ratchet exato: >=408 status disabled (405 HEAD 7ad134b +1 suspend lote A +2 stubs L4;
  folga = remocao silenciosa de status, L1 coord3), >=60 bindings.
  D1 e recursivo e cobre .dtso; o unico okay tem que ser o bloco
  &uart0 do board (swap uart0-off/outro-okay reprova nesta camada).

Usage: check-rodin-dts-status-enum.py [--root DIR]
Exit 0 = PASS, 1 = FAIL.
"""
import argparse
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("FAIL: PyYAML ausente; censo de bindings nao provado "
          "(fail-closed)")
    sys.exit(1)

DTS_DIR = "arch/arm64/boot/dts/mediatek"
BINDINGS_DIR = "Documentation/devicetree/bindings"
BOARD = "mt6899-rodin.dts"
# Unicos bindings autorizados a descrever status="okay" (gate B2).
PINNED_ENUM_OKAY = {
    "gpu/mediatek,mt6899-mali.yaml",
    "phy/mediatek,mt6899-xsphy.yaml",
    "usb/mediatek,mt6899-mtu3.yaml",
    "usb/mediatek,mt6899-xhci.yaml",
}
ALLOWED = {"disabled", "okay"}


def strip_comments(text):
    """Remove /* */ e // preservando strings (status em comentario
    nao conta; // dentro de string nao abre comentario)."""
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


def check_dts(root, min_disabled, errors):
    dts_dir = root / DTS_DIR
    files = sorted(p for pat in ("*.dts", "*.dtsi", "*.dtso")
                   for p in dts_dir.rglob(pat))
    if not files:
        errors.append(f"D1 nenhum DTS/DTSI em {DTS_DIR} (fail-closed)")
        return 0, 0
    disabled = okay = 0
    board_code = ""
    for path in files:
        code = strip_comments(path.read_text(errors="strict"))
        if path.name == BOARD:
            board_code = code
        for m in re.finditer(r'#\s*include\s*"([^"]+)"', code):
            # L9 G1/G2: include quoted com caminho (../, sub/) sai
            # do dir varrido por todos os checkers de fonte, mas o
            # cpp/dtc resolve relativo ao arquivo: flip/no inteiro
            # escondido fora do censo. So basename .dtsi existente
            # no conjunto varrido (medido: 32 includes assim).
            inc = m.group(1)
            if not re.fullmatch(r"[\w.-]+\.dtsi", inc) or \
                    inc not in {q.name for q in files}:
                errors.append(
                    f"D2 {path.name}: #include \"{inc}\" fora do "
                    "conjunto varrido (so basename .dtsi existente "
                    "em mediatek/; caminho escapa do censo)")
        for m in re.finditer(r'#\s*include\s*<([^>]+)>', code):
            if not m.group(1).startswith("dt-bindings/"):
                errors.append(
                    f"D2 {path.name}: #include <{m.group(1)}> fora de "
                    "dt-bindings/ (expansores de fonte descartam angle "
                    "include; flip escondido passaria)")
        for tok in ("/include/", "/delete-node/", "/delete-property/",
                    "/plugin/"):
            if tok in code:
                errors.append(
                    f"D2 {path.name}: {tok} proibido (esconde status "
                    "do merge; redefinir sem status = implicit-okay)")
        if "\\\n" in code:
            errors.append(
                f"D2 {path.name}: backslash-newline (splice do "
                "cpp) proibido (sta\\<newline>tus = \"okay\" some "
                "do regex D1 e o dtc habilita o no)")
        assigns = re.findall(r'(?<![\w-])status\s*=\s*([^;]+);', code)
        tokens = len(re.findall(r'(?<![\w-])status\b', code))
        if tokens != len(assigns):
            errors.append(
                f"D1 {path.name}: {tokens} tokens status vs "
                f"{len(assigns)} atribuicoes (status booleano/sem =)")
        for raw in assigns:
            val = raw.strip()
            m = re.fullmatch(r'"([^"]*)"', val)
            if not m:
                errors.append(
                    f"D1 {path.name}: status = {val!r} nao e string "
                    "simples (macro/multi-string/celula = flip oculto)")
                continue
            if m.group(1) == "disabled":
                disabled += 1
            elif m.group(1) == "okay":
                okay += 1
                if path.name != BOARD:
                    errors.append(
                        f"D1 {path.name}: status=\"okay\" fora do pin "
                        f"&uart0 em {BOARD} (flip so-DTS proibido)")
            else:
                errors.append(
                    f"D1 {path.name}: status={m.group(1)!r} fora de "
                    "{disabled, okay} (\"ok\" legado tambem habilita)")
    if not re.search(r'&uart0\s*\{\s*status\s*=\s*"okay"\s*;\s*\}',
                     board_code):
        errors.append(
            "D1 unico okay nao e &uart0 { status = \"okay\"; } no "
            "board (swap uart0-off/outro-okay = flip silencioso)")
    if okay != 1:
        errors.append(
            f"D1 exatamente 1 status=\"okay\" (&uart0) exigido, "
            f"achados {okay}")
    if disabled < min_disabled:
        errors.append(
            f"D1 censo {disabled} disabled < piso {min_disabled} "
            "(arvore stub/parcial nao passa)")
    return disabled, okay


def status_schemas(node, out):
    """Coleta schemas de propriedade status (topo ou filho aninhado).

    Condicoes allOf/if/then NAO sao schema da propriedade: o
    const okay do gate nao conta como const okay do binding.
    """
    if isinstance(node, dict):
        props = node.get("properties")
        if isinstance(props, dict) and isinstance(
                props.get("status"), dict):
            out.append(props["status"])
        for key, val in node.items():
            if key not in ("allOf", "if", "then", "else", "not"):
                status_schemas(val, out)
    elif isinstance(node, list):
        for val in node:
            status_schemas(val, out)


def gate_sets(doc):
    """(providers exigidos se okay, proibidos se disabled) do allOf."""
    need, forbid = set(), set()
    for branch in doc.get("allOf") or []:
        if not isinstance(branch, dict):
            continue
        cond = ((branch.get("if") or {}).get("properties") or {})
        const = (cond.get("status") or {}).get("const")
        then = branch.get("then") or {}
        if const == "okay":
            need |= set(then.get("required") or [])
        elif const == "disabled":
            for alt in ((then.get("not") or {}).get("anyOf") or []):
                forbid |= set((alt or {}).get("required") or [])
    return need, forbid


def check_bindings(root, min_bindings, errors):
    base = root / BINDINGS_DIR
    files = sorted(base.rglob("*.yaml"))
    if len(files) < min_bindings:
        errors.append(
            f"B1 censo {len(files)} bindings < piso {min_bindings} "
            "(fail-closed)")
    seen_pinned = set()
    for path in files:
        rel = path.relative_to(base).as_posix()
        try:
            doc = yaml.safe_load(path.read_text(errors="strict"))
        except Exception as exc:  # YAML quebrado nao prova nada
            errors.append(f"B1 {rel}: YAML ilegivel: {exc}")
            continue
        if not isinstance(doc, dict):
            continue
        schemas = []
        status_schemas(doc, schemas)
        for schema in schemas:
            if schema.get("const") == "okay":
                errors.append(f"B1 {rel}: status const okay proibido")
            enum = schema.get("enum")
            if enum is None:
                continue
            vals = set(enum)
            if not vals <= ALLOWED:
                errors.append(
                    f"B1 {rel}: status enum {sorted(vals)} fora de "
                    "{disabled, okay}")
            if "okay" in vals:
                if rel not in PINNED_ENUM_OKAY:
                    errors.append(
                        f"B1 {rel}: enum com okay fora do censo pinado "
                        f"{sorted(PINNED_ENUM_OKAY)} (flip so-DTS "
                        "ganharia schema valido sem revisao)")
                elif vals != ALLOWED:
                    errors.append(
                        f"B1 {rel}: enum pinado deve ser exatamente "
                        f"[disabled, okay], veio {sorted(vals)}")
                else:
                    seen_pinned.add(rel)
        if rel in PINNED_ENUM_OKAY and rel in seen_pinned:
            need, forbid = gate_sets(doc)
            if not need or need != forbid:
                errors.append(
                    f"B2 {rel}: gate allOf quebrado: okay exige "
                    f"{sorted(need)}, disabled proibe {sorted(forbid)} "
                    "(flip so-DTS sem provider passaria no schema)")
        for example in doc.get("examples") or []:
            if isinstance(example, str) and re.search(
                    r'status\s*=\s*"okay"', example):
                errors.append(
                    f"B2 {rel}: exemplo com status=\"okay\" "
                    "(exemplo e so disabled, HW=0)")
    missing = PINNED_ENUM_OKAY - seen_pinned
    if missing:
        errors.append(
            f"B1 bindings pinados sem enum [disabled, okay]: "
            f"{sorted(missing)} (mudar o gate exige atualizar o pin "
            "no mesmo patch)")
    return len(files)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=(
        Path(__file__).resolve().parent.parent))
    ap.add_argument("--min-disabled", type=int, default=408)
    ap.add_argument("--min-bindings", type=int, default=60)
    args = ap.parse_args(argv)
    errors = []
    disabled, okay = check_dts(args.root, args.min_disabled, errors)
    nbind = check_bindings(args.root, args.min_bindings, errors)
    for err in errors:
        print(f"FAIL: {err}")
    if errors:
        print(f"FAIL: {len(errors)} erro(s) status-enum "
              "(NAO-FLASHABLE, HW=0)")
        return 1
    print(f"PASS: status-enum pinado (disabled={disabled} okay={okay} "
          f"&uart0, bindings={nbind}, enum-okay so "
          "gpu/xsphy/mtu3/xhci com gate allOf; NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
