#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate fonte-unica do rodin_defconfig (base pinada 5579580). HW=0.

LIMITE DECLARADO: isto NAO e o regen Kconfig real
(olddefconfig -> savedefconfig). Esse exige a arvore kernel completa
(13044 arquivos na base) + flex/bison, indisponiveis nesta lane
(so arquivos baixados via gh API, sem clone/build pesado). O header
do proprio defconfig diz o mesmo: seed, regerar na arvore pinada
(deivihome) antes de consolidar. Este gate prova o que e provavel
sem a arvore e que o regen pressupoe:

  1. rodin_defconfig sem simbolo duplicado (mesmo valor ou nao),
     sem conflito (=y/=m vs "# CONFIG_X is not set"), sem linha
     malformada e sem CONFIG_X=n literal (savedefconfig nunca emite).
  2. Idempotencia estrutural da forma canonica: parse -> serializa
     -> parse -> serializa; diff da 2a passagem vazio. (Ordem =
     ordem do arquivo; ordem Kconfig real so o regen prova.)
  3. Fragmentos rodin-73-*.config sao espelho: valor divergente do
     defconfig ou de outro fragmento = FAIL (merge order nunca
     decide). Simbolo so-no-fragmento e contado (proposta nao
     consolidada), nao e conflito.

Sem DEBT/allowlist: qualquer finding = FAIL. Complementa
check-rodin-defconfig-roundtrip.py (que tem DEBT e atuacao perigosa).

Uso: check-defconfig-fonte-unica.py [--root <dir-com-arch/arm64/configs>]
Exit: 0 PASS, 1 FAIL, 2 uso/IO.
"""
import argparse
import pathlib
import re
import sys

CFG_DIR = "arch/arm64/configs"
DEFCONFIG = "rodin_defconfig"
SET = re.compile(r"^(CONFIG_[A-Za-z0-9_]+)=(.+)$")
UNSET = re.compile(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$")


def parse(text, label, findings):
    """Retorna [(sym, valor)] na ordem; valor 'n' = not set."""
    entries, seen = [], {}
    for lineno, line in enumerate(text.splitlines(), 1):
        m, u = SET.match(line), UNSET.match(line)
        if m:
            sym, val = m.groups()
            if val == "n":
                findings.append(f"{label}:{lineno}: {sym}=n literal "
                                f"(savedefconfig emite '# {sym} is not set')")
        elif u:
            sym, val = u.group(1), "n"
        elif not line.strip() or line.startswith("#"):
            continue
        else:
            findings.append(f"{label}:{lineno}: linha malformada: {line!r}")
            continue
        if sym in seen:
            prev_val, prev_line = seen[sym]
            kind = "duplicado" if prev_val == val else "conflito"
            findings.append(f"{label}:{lineno}: {kind} {sym}={val} "
                            f"(antes ={prev_val} na linha {prev_line})")
            continue
        seen[sym] = (val, lineno)
        entries.append((sym, val))
    return entries


def serialize(entries):
    return "".join(f"# {s} is not set\n" if v == "n" else f"{s}={v}\n"
                   for s, v in entries)


def audit(root):
    cfg = pathlib.Path(root) / CFG_DIR
    findings = []
    defc_path = cfg / DEFCONFIG
    entries = parse(defc_path.read_text(), DEFCONFIG, findings)
    defc = dict(entries)

    # Idempotencia: 2a passagem parse->serializa tem diff vazio.
    canon1 = serialize(entries)
    findings2 = []
    canon2 = serialize(parse(canon1, "canonico", findings2))
    if canon1 != canon2 or findings2:
        findings.append("idempotencia: diff nao-vazio na 2a passagem "
                        f"({findings2 or 'serializacao divergiu'})")

    frag_owner, only_frag = {}, []
    frags = sorted(cfg.glob("rodin-73-*.config"))
    for frag in frags:
        for sym, val in parse(frag.read_text(), frag.name, findings):
            if sym in defc and defc[sym] != val:
                findings.append(f"{frag.name}: conflito {sym}={val} "
                                f"vs {DEFCONFIG} ={defc[sym]}")
            if sym in frag_owner and frag_owner[sym][1] != val:
                findings.append(f"{frag.name}: conflito {sym}={val} vs "
                                f"{frag_owner[sym][0]} ={frag_owner[sym][1]}")
            frag_owner.setdefault(sym, (frag.name, val))
            if sym not in defc:
                only_frag.append(f"{sym}@{frag.name}")
    stats = {"defconfig_syms": len(defc), "fragments": len(frags),
             "fragment_syms": len(frag_owner), "only_fragment": only_frag}
    return findings, stats


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".",
                    help="raiz com arch/arm64/configs (default: .)")
    args = ap.parse_args(argv)
    try:
        findings, stats = audit(args.root)
    except OSError as e:
        print(f"ERRO IO: {e}", file=sys.stderr)
        return 2
    for f in findings:
        print(f"FAIL {f}")
    print(f"defconfig={stats['defconfig_syms']} simbolos, "
          f"fragmentos={stats['fragments']} "
          f"({stats['fragment_syms']} simbolos), "
          f"so-no-fragmento={len(stats['only_fragment'])} "
          f"{stats['only_fragment']}")
    print("PASS fonte-unica (sem regen Kconfig real: ver limite no "
          "docstring)" if not findings else
          f"FAIL fonte-unica: {len(findings)} finding(s)")
    return 0 if not findings else 1


if __name__ == "__main__":
    sys.exit(main())
