#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Bounds do indice de resets=<&provider N> (rodin 7.3, MT6899).

Complementa check-rodin-arity-clock-irq-names.py, que ja reprova
reset-names orfao/duplicado/vazio, contagem names != entradas,
2+ entradas anonimas, provider inexistente/sem #reset-cells e
numero de celulas errado.  O que passava por ele (so clocks tinha
checagem de especificador repetido):

- indice fora da faixa do provider: resets = <&rst 99999> com
  #reset-cells = <1> tem aridade certa e nenhum limite era lido;
- token nao numerico/desconhecido como indice (<&rst FOO>,
  <&rst -1>): so a contagem de celulas era conferida;
- mesmo especificador repetido sob dois nomes:
  resets = <&rst 1>, <&rst 1>; reset-names = "a", "b".

Fail-closed: PROVIDER_MAX comeca vazio porque no HEAD nao ha
provider nem consumidor de resets no DTS e nenhuma contagem foi
provada de driver/binding.  Qualquer consumidor novo reprova ate
o integrador registrar aqui o maior indice provado do provider
(contagem do driver, nao chute de vendor).  Indice por macro so
resolve se definido em include/dt-bindings/reset/*.h.
NAO-FLASHABLE, HW=0: leitura de fonte, nada de hardware.
Uso: $0 [--root <repo-root>]
"""
import re
import sys
from pathlib import Path

# label do provider -> maior indice valido provado (driver/binding).
# Vazio de proposito: sem prova, consumidor de resets nao entra.
PROVIDER_MAX = {}


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def parse_dts(text):
    """[(nome_no, {prop: valor}, [props resets/#reset-cells dup])]."""
    nodes, stack, buf = [], [], ""
    for tok in re.split(r"([{};])", strip_comments(text)):
        if tok == "{":
            stack.append([buf.strip().split("\n")[-1].strip(), {}, []])
            buf = ""
        elif tok == "}":
            if stack:
                nodes.append(stack.pop())
            buf = ""
        elif tok == ";":
            s = buf.strip()
            if stack and "=" in s:
                k, v = s.split("=", 1)
                k = k.strip()
                if k in ("resets", "#reset-cells") and k in stack[-1][1]:
                    stack[-1][2].append(k)
                stack[-1][1][k] = v.strip()
            elif stack and s in ("resets", "#reset-cells"):
                stack[-1][2].append(s + " (booleana, sem valor)")
                stack[-1][1].setdefault(s, "")
            buf = ""
        else:
            buf += tok
    if stack:
        raise ValueError("chaves nao fechadas no DTS")
    return nodes


def parse_macros(text):
    out = {}
    for name, val in re.findall(
            r"^#define\s+([A-Za-z_]\w*)\s+\(?\s*(0x[0-9a-fA-F]+|\d+)\s*\)?\s*$",
            text, flags=re.M):
        out[name] = int(val, 0)
    return out


def resolve_index(tok, macros):
    if re.fullmatch(r"0x[0-9a-fA-F]+|\d+", tok):
        return int(tok, 0)
    return macros.get(tok)


def check_texts(dts_texts, macros, provider_max):
    """Retorna (erros, stats). provider_max: label -> maior indice."""
    errs, parsed = [], {}
    for path, text in sorted(dts_texts.items()):
        try:
            parsed[path] = parse_dts(text)
        except ValueError as e:
            errs.append(f"{path}: {e}")
    providers = {}
    for nodes in parsed.values():
        for name, props, _dups in nodes:
            m = re.match(r"([A-Za-z_]\w*)\s*:", name)
            if m and "#reset-cells" in props:
                if m.group(1) in providers:
                    errs.append(f"provider &{m.group(1)}: "
                                "#reset-cells definido 2x")
                providers[m.group(1)] = props["#reset-cells"]
    for label in sorted(provider_max):
        if label not in providers:
            errs.append(f"PROVIDER_MAX[{label!r}] sem provider "
                        "#reset-cells no DTS (tabela obsoleta)")
    stats = {"providers": len(providers), "consumers": 0, "entries": 0}
    for path, nodes in sorted(parsed.items()):
        for name, props, dups in nodes:
            for d in dups:
                errs.append(f"{path} {name}: prop duplicada/malformada {d}")
            if "resets" not in props:
                continue
            stats["consumers"] += 1
            seen = set()
            for group in re.findall(r"<([^<>]*)>", props["resets"]):
                toks = group.split()
                stats["entries"] += 1
                if not toks or not re.fullmatch(r"&[A-Za-z_]\w*", toks[0]):
                    errs.append(f"{path} {name}: resets sem phandle "
                                f"&label em <{group.strip()}>")
                    continue
                if any(t.startswith("&") for t in toks[1:]):
                    errs.append(f"{path} {name}: resets agrupado "
                                f"<{group.strip()}> nao suportado; "
                                "uma entrada por grupo <...>")
                    continue
                label = toks[0][1:]
                raw = providers.get(label)
                if raw is None:
                    errs.append(f"{path} {name}: resets provider "
                                f"&{label} sem #reset-cells no DTS")
                    continue
                cells = re.findall(r"<([^<>]*)>", raw)
                ctoks = cells[0].split() if len(cells) == 1 else []
                if len(ctoks) != 1 or not ctoks[0].isdigit():
                    errs.append(f"{path} {name}: &{label} "
                                f"#reset-cells malformado {raw!r}")
                    continue
                ncells = int(ctoks[0])
                if ncells > 1:
                    errs.append(f"{path} {name}: &{label} "
                                f"#reset-cells=<{ncells}> nao suportado "
                                "(indice unico esperado)")
                    continue
                if len(toks) - 1 != ncells:
                    errs.append(f"{path} {name}: resets "
                                f"<{group.strip()}> tem {len(toks) - 1} "
                                f"celulas, &{label} #reset-cells=<{ncells}>")
                    continue
                if ncells == 0:
                    spec = (label, None)
                    if spec in seen:
                        errs.append(f"{path} {name}: resets <&{label}> "
                                    "repetido")
                    seen.add(spec)
                    continue
                idx = resolve_index(toks[1], macros)
                if idx is None:
                    errs.append(f"{path} {name}: resets indice "
                                f"{toks[1]!r} nao resolve (numero ou "
                                "macro de dt-bindings/reset)")
                    continue
                if (label, idx) in seen:
                    errs.append(f"{path} {name}: resets <&{label} {idx}> "
                                "repetido sob outro nome")
                seen.add((label, idx))
                if label not in provider_max:
                    errs.append(f"{path} {name}: resets <&{label} {idx}> "
                                "sem contagem provada em PROVIDER_MAX "
                                "(registrar maior indice do driver)")
                elif idx > provider_max[label]:
                    errs.append(f"{path} {name}: resets indice {idx} "
                                f"fora da faixa de &{label} "
                                f"(max provado {provider_max[label]})")
    return errs, stats


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else \
        Path(__file__).resolve().parent.parent
    if argv[1:2] == ["--root"] and len(argv) > 2:
        root = Path(argv[2])
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    if not dts_dir.is_dir():
        print(f"FAIL: sem DTS em {dts_dir}", file=sys.stderr)
        return 1
    dts = {str(p.relative_to(root)): p.read_text()
           for p in sorted(dts_dir.iterdir())
           if p.suffix in (".dts", ".dtsi")}
    if not dts:
        print("FAIL: sem DTS/DTSI", file=sys.stderr)
        return 1
    macros = {}
    reset_inc = root / "include/dt-bindings/reset"
    if reset_inc.is_dir():
        for p in sorted(reset_inc.rglob("*.h")):
            macros.update(parse_macros(p.read_text()))
    errs, stats = check_texts(dts, macros, PROVIDER_MAX)
    if errs:
        for e in errs:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print(f"OK resets-idx: {stats['providers']} providers, "
          f"{stats['consumers']} consumidores, {stats['entries']} "
          f"entradas dentro da faixa provada NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
