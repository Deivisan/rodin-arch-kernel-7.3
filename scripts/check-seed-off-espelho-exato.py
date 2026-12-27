#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate espelho-exato seed-off.config x rodin_defconfig. HW=0/190.

Gap provado na HEAD 8072df3: check-defconfig-fonte-unica.py usa glob
rodin-73-*.config (seed-off.config fica fora) e
check_defconfig_perigoso.py --seed so exige os 36 KNOWN + SND_FOREIGN
e divergencia fragmento x seed. Resultado: simbolo presente no
rodin_defconfig e ausente/divergente no seed-off (a "fonte duplicada"
que o header do seed-off declara ser espelho reconciliado do
defconfig) passava nos dois (ambos PASS com
CONFIG_MTK_WIFI_BT_MT6899 omitido no seed-off).

Regra concreta (sem allowlist, fail-closed):
  1. Mesmo conjunto de simbolos nos dois arquivos (omissao em
     qualquer lado = FAIL: merge/regen nunca decide por ausencia).
  2. Mesmo valor por simbolo (divergencia = FAIL).
  3. Sem duplicado, sem linha CONFIG malformada, sem CONFIG_X=n
     literal em nenhum dos dois.
Nao julga valor perigoso ligado (isso e do check_defconfig_perigoso)
nem fragmento rodin-73-*.config (fonte-unica): so fecha o espelho
que nenhum dos dois cobre.

Uso: check-seed-off-espelho-exato.py [--root DIR]
Exit: 0 PASS, 1 FAIL, 2 uso/IO.
"""
import argparse
import pathlib
import re
import sys

CFG_DIR = "arch/arm64/configs"
DEFCONFIG = "rodin_defconfig"
SEED = "seed-off.config"
SET = re.compile(r"^(CONFIG_[A-Za-z0-9_]+)=(.+)$")
UNSET = re.compile(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$")


def parse(path, findings):
    entries = {}
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        m, u = SET.match(line), UNSET.match(line)
        if m:
            sym, val = m.groups()
            if val == "n":
                findings.append(f"{path.name}:{lineno}: {sym}=n literal")
        elif u:
            sym, val = u.group(1), "n"
        elif line.startswith("CONFIG_") or line.startswith("# CONFIG_"):
            findings.append(f"{path.name}:{lineno}: malformada: {line!r}")
            continue
        else:
            continue
        if sym in entries:
            findings.append(f"{path.name}:{lineno}: duplicado {sym}")
            continue
        entries[sym] = val
    return entries


def audit(root):
    cfg = pathlib.Path(root) / CFG_DIR
    findings = []
    defc = parse(cfg / DEFCONFIG, findings)
    seed = parse(cfg / SEED, findings)
    for sym in sorted(set(defc) - set(seed)):
        findings.append(f"omissao {SEED}: {sym}={defc[sym]} "
                        f"so no {DEFCONFIG}")
    for sym in sorted(set(seed) - set(defc)):
        findings.append(f"orfao {SEED}: {sym}={seed[sym]} "
                        f"sem espelho no {DEFCONFIG}")
    for sym in sorted(set(defc) & set(seed)):
        if defc[sym] != seed[sym]:
            findings.append(f"divergencia {sym}: {DEFCONFIG}={defc[sym]} "
                            f"{SEED}={seed[sym]}")
    return findings, len(defc), len(seed)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".",
                    help="raiz com arch/arm64/configs (default: .)")
    args = ap.parse_args(argv)
    try:
        findings, n_defc, n_seed = audit(args.root)
    except OSError as e:
        print(f"ERRO IO: {e}", file=sys.stderr)
        return 2
    for f in findings:
        print(f"FAIL {f}")
    if findings:
        print(f"FAIL espelho-exato defconfig={n_defc} seed-off={n_seed} "
              f"achados={len(findings)}")
        return 1
    print(f"PASS espelho-exato defconfig={n_defc} seed-off={n_seed} "
          f"simbolos identicos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
