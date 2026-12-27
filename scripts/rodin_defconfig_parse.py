#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Parser unico defconfig/fragmentos rodin 7.3 (MT6899). HW=0.

Fonte unica verificavel: este modulo e o UNICO parser de
rodin_defconfig/seed-off.config/rodin-73-*.config. Antes o mesmo
parse() estava triplicado (check-defconfig-fonte-unica.py,
check-rodin-defconfig-regen.py, regen-rodin-defconfig.py) e os tres
tinham o mesmo furo medido em 71ab07c: linha quase-not-set
('#CONFIG_X is not set', '# CONFIG_X is not set ' com espaco final)
era comentario ignorado -- conflito escondido passava nos tres -- e
valor fora da gramatica Kconfig ('CONFIG_X=y ', '=y # comentario',
'=maybe') era aceito como valor. Arquivo fora do canon em
arch/arm64/configs/ (ex.: extra.config, rodin-74-x.config) tambem
era invisivel: os gates so globavam rodin-73-*.config/*_defconfig,
ou seja fonte paralela sem dono. Tudo isso agora e finding.

Gramatica de valor: y/m, numero (sinal opcional), hex 0x ou string
entre aspas -- o que savedefconfig emite e o que a arvore real usa
(medido: 616 sets no defconfig, zero fora da gramatica). CONFIG_X=n
literal segue finding proprio. Comentario comum (incl. citar
CONFIG_X=y no meio da frase) continua comentario: quase-not-set so
casa linha inteira em forma de unset fora da forma canonica.
"""
import re

SET = re.compile(r"^(CONFIG_[A-Za-z0-9_]+)=(.+)$")
UNSET = re.compile(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$")
NEAR_UNSET = re.compile(
    r"^#\s*(CONFIG_[A-Za-z0-9_]+)\s+is\s+not\s+set[.\s]*$")
VALID_VALUE = re.compile(
    r'^(?:[ym]|-?[0-9]+|0x[0-9a-fA-F]+|"(?:[^"\\]|\\.)*")$')
KNOWN_SOURCES = frozenset({"rodin_defconfig", "seed-off.config"})
FRAGMENT = re.compile(r"^rodin-73-.+\.config$")


def parse(text, label, findings):
    """Retorna [(sym, valor)] na ordem; valor 'n' = not set."""
    entries, seen = [], {}
    for lineno, line in enumerate(text.splitlines(), 1):
        m, u = SET.match(line), UNSET.match(line)
        if m:
            sym, val = m.groups()
            if val == "n":
                findings.append(
                    f"{label}:{lineno}: {sym}=n literal "
                    f"(savedefconfig emite '# {sym} is not set')")
            elif not VALID_VALUE.match(val):
                findings.append(
                    f"{label}:{lineno}: valor invalido {sym}={val!r} "
                    f"(esperado y/m/numero/hex/string entre aspas, "
                    f"sem espaco nem comentario no fim)")
        elif u:
            sym, val = u.group(1), "n"
        elif NEAR_UNSET.match(line):
            sym = NEAR_UNSET.match(line).group(1)
            findings.append(
                f"{label}:{lineno}: quase-not-set malformado "
                f"{line!r} (forma canonica: '# {sym} is not set'; "
                f"fora dela era comentario ignorado)")
            continue
        elif not line.strip() or line.startswith("#"):
            continue
        else:
            findings.append(
                f"{label}:{lineno}: linha malformada: {line!r}")
            continue
        if sym in seen:
            prev_val, prev_line = seen[sym]
            kind = "duplicado" if prev_val == val else "conflito"
            findings.append(
                f"{label}:{lineno}: {kind} {sym}={val} "
                f"(antes ={prev_val} na linha {prev_line})")
            continue
        seen[sym] = (val, lineno)
        entries.append((sym, val))
    return entries


def serialize(entries):
    return "".join(f"# {s} is not set\n" if v == "n" else f"{s}={v}\n"
                   for s, v in entries)


def unknown_sources(names):
    """Finding p/ arquivo em arch/arm64/configs fora do canon."""
    return [f"fonte-desconhecida arch/arm64/configs/{name}: fora de "
            f"rodin_defconfig/seed-off.config/rodin-73-*.config "
            f"(fonte paralela invisivel aos gates)"
            for name in sorted(names)
            if name not in KNOWN_SOURCES and not FRAGMENT.match(name)]
