#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate fonte-unica defconfig rodin (lane07 noite-2242, base 8244830). HW=0.

Fecha o furo medido nos checkers existentes: seed-off.config e o 2o
espelho (2024 simbolos), mas check-defconfig-fonte-unica.py nao o le e
check-rodin-defconfig-roundtrip.py so confere o subconjunto SND_SOC.
Mutante CONFIG_INPUT=y->not-set so no seed-off PASSAVA nos dois.

Este gate FAIL (exit 1) se:
  1. != 1 arquivo *_defconfig em arch/arm64/configs (dupla fonte);
  2. duplicado/conflito/malformado/CONFIG_X=n literal em defconfig,
     seed-off ou fragmento rodin-73-*.config;
  3. fragmento diverge do defconfig ou de outro fragmento;
  4. seed-off diverge do defconfig em simbolo comum, ou tem simbolo
     que o defconfig nao tem (fonte paralela). Simbolo so-no-defconfig
     e contado, nao falha (medido: CONFIG_MTK_WIFI_BT_MT6899=n).
  5. idempotencia estrutural parse->serializa->parse->serializa quebra.

REGEN real (olddefconfig->savedefconfig) NAO e provado aqui: exige
Makefile/Kconfig/scripts/kconfig da arvore pinada 7.3.11, ausentes
neste repo (overlay). O gate reporta REGEN=BLOCKED com a evidencia e
nunca imprime PASS de regen. Exit: 0 fonte-unica PASS, 1 FAIL, 2 IO.
Uso: scripts/check-rodin-defconfig-regen.py [--root .] [--self-test]
"""
import argparse
import pathlib
import re
import shutil
import sys
import tempfile

CFG = "arch/arm64/configs"
SET = re.compile(r"^(CONFIG_[A-Za-z0-9_]+)=(.+)$")
UNSET = re.compile(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$")


def parse(text, label, findings):
    entries, seen = [], {}
    for lineno, line in enumerate(text.splitlines(), 1):
        m, u = SET.match(line), UNSET.match(line)
        if m:
            sym, val = m.groups()
            if val == "n":
                findings.append(f"{label}:{lineno}: {sym}=n literal")
        elif u:
            sym, val = u.group(1), "n"
        elif not line.strip() or line.startswith("#"):
            continue
        else:
            findings.append(f"{label}:{lineno}: malformada {line!r}")
            continue
        if sym in seen:
            kind = "duplicado" if seen[sym][0] == val else "conflito"
            findings.append(f"{label}:{lineno}: {kind} {sym}={val} "
                            f"(antes ={seen[sym][0]} linha {seen[sym][1]})")
            continue
        seen[sym] = (val, lineno)
        entries.append((sym, val))
    return entries


def serialize(entries):
    return "".join(f"# {s} is not set\n" if v == "n" else f"{s}={v}\n"
                   for s, v in entries)


def audit(root):
    root = pathlib.Path(root)
    cfg = root / CFG
    findings = []
    defconfigs = sorted(p.name for p in cfg.glob("*_defconfig"))
    if defconfigs != ["rodin_defconfig"]:
        findings.append(f"dupla-fonte: *_defconfig={defconfigs} "
                        f"(esperado ['rodin_defconfig'])")
        return findings, {}
    entries = parse((cfg / "rodin_defconfig").read_text(),
                    "rodin_defconfig", findings)
    defc = dict(entries)
    canon1 = serialize(entries)
    f2 = []
    if canon1 != serialize(parse(canon1, "canonico", f2)) or f2:
        findings.append(f"idempotencia: 2a passagem diverge {f2}")

    seed = dict(parse((cfg / "seed-off.config").read_text(),
                      "seed-off.config", findings))
    for sym in sorted(set(seed) & set(defc)):
        if seed[sym] != defc[sym]:
            findings.append(f"seed-off: divergencia {sym}={seed[sym]} "
                            f"vs rodin_defconfig ={defc[sym]}")
    for sym in sorted(set(seed) - set(defc)):
        findings.append(f"seed-off: simbolo sem defconfig {sym}="
                        f"{seed[sym]} (fonte paralela)")

    frag_owner, only_frag = {}, []
    frags = sorted(cfg.glob("rodin-73-*.config"))
    for frag in frags:
        for sym, val in parse(frag.read_text(), frag.name, findings):
            if sym in defc and defc[sym] != val:
                findings.append(f"{frag.name}: divergencia {sym}={val} "
                                f"vs rodin_defconfig ={defc[sym]}")
            if sym in frag_owner and frag_owner[sym][1] != val:
                findings.append(f"{frag.name}: divergencia {sym}={val} "
                                f"vs {frag_owner[sym][0]} "
                                f"={frag_owner[sym][1]}")
            frag_owner.setdefault(sym, (frag.name, val))
            if sym not in defc:
                only_frag.append(f"{sym}@{frag.name}")
    stats = {"defconfig_syms": len(defc),
             "y": sum(v == "y" for v in defc.values()),
             "m": sum(v == "m" for v in defc.values()),
             "n": sum(v == "n" for v in defc.values()),
             "other": sum(v not in "ymn" for v in defc.values()),
             "seed_syms": len(seed),
             "only_defconfig": sorted(set(defc) - set(seed)),
             "fragments": len(frags),
             "fragment_syms": len(frag_owner),
             "only_fragment": len(only_frag)}
    return findings, stats


def regen_blocked(root):
    root = pathlib.Path(root)
    missing = [p for p in ("Makefile", "Kconfig", "arch/arm64/Kconfig",
                           "scripts/kconfig/conf.c")
               if not (root / p).exists()]
    return missing


def self_test(root):
    base = pathlib.Path(root)
    cases = []

    def mutant(name, mutate):
        with tempfile.TemporaryDirectory() as td:
            dst = pathlib.Path(td)
            shutil.copytree(base / CFG, dst / CFG)
            mutate(dst / CFG)
            findings, _ = audit(dst)
            cases.append((name, bool(findings),
                          findings[0] if findings else "SEM FINDING"))

    def flip_seed(cfg):
        p = cfg / "seed-off.config"
        p.write_text(p.read_text().replace(
            "\nCONFIG_INPUT=y\n", "\n# CONFIG_INPUT is not set\n", 1))

    def seed_only(cfg):
        with open(cfg / "seed-off.config", "a") as fh:
            fh.write("CONFIG_RODIN_MUTANTE_SEED=y\n")

    def second_defconfig(cfg):
        (cfg / "rodin2_defconfig").write_text("CONFIG_INPUT=y\n")

    def frag_diverge(cfg):
        with open(cfg / "rodin-73-usb.config", "a") as fh:
            fh.write("# CONFIG_INPUT is not set\n")

    def dup_defconfig(cfg):
        with open(cfg / "rodin_defconfig", "a") as fh:
            fh.write("CONFIG_INPUT=y\n")

    mutant("mutante-seed-off-divergente", flip_seed)
    mutant("mutante-seed-off-simbolo-paralelo", seed_only)
    mutant("mutante-segundo-defconfig", second_defconfig)
    mutant("mutante-fragmento-divergente", frag_diverge)
    mutant("mutante-defconfig-duplicado", dup_defconfig)
    ok = True
    for name, failed_as_expected, detail in cases:
        ok &= failed_as_expected
        print(f"{'PASS' if failed_as_expected else 'FAIL'} {name}: "
              f"gate {'reprovou' if failed_as_expected else 'APROVOU'} "
              f"({detail})")
    print(f"self-test: {sum(c[1] for c in cases)}/{len(cases)} "
          f"mutantes reprovados")
    return ok


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    try:
        findings, stats = audit(args.root)
    except OSError as e:
        print(f"ERRO IO: {e}", file=sys.stderr)
        return 2
    for f in findings:
        print(f"FAIL {f}")
    if stats:
        print(f"defconfig={stats['defconfig_syms']} simbolos "
              f"(y={stats['y']} m={stats['m']} n={stats['n']} "
              f"outros={stats['other']}), seed-off="
              f"{stats['seed_syms']}, so-no-defconfig="
              f"{stats['only_defconfig']}, fragmentos="
              f"{stats['fragments']} ({stats['fragment_syms']} "
              f"simbolos, so-no-fragmento={stats['only_fragment']})")
    missing = regen_blocked(args.root)
    if missing:
        print(f"REGEN=BLOCKED olddefconfig->savedefconfig: ausentes "
              f"{missing} (arvore pinada 7.3.11 nao esta neste repo)")
    print("PASS fonte-unica (defconfig+seed-off+fragmentos, sem DEBT)"
          if not findings else
          f"FAIL fonte-unica: {len(findings)} finding(s)")
    if findings:
        return 1
    if args.self_test and not self_test(args.root):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
