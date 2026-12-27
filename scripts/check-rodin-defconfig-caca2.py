#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate caca-erros rodada2 defconfig/fragmentos rodin 7.3. HW=0.

Fecha furos medidos na arvore staged (main 8072df3 + index):
 1. Estrangeiro ligado escapando dos prefixos do roundtrip
    (XILINX_/ALTERA_/SERIAL_FSL_/SERIAL_SPRD nao casavam):
    12 pins =y/=m sem peca no MT6899. Token de vendor alheio
    ligado em defconfig/seed/fragmento = FAIL.
 2. Drift seed: seed-off e espelho, mas o regen tolerava
    simbolo so-no-defconfig (MTK_WIFI_BT_MT6899=n). Aqui a
    diferenca simetrica e o valor tem que ser zero.
 3. Fragmento orfao: todo rodin-73-*.config tem que estar no
    registro docs/real/73-defconfig-fragmentos.md e vice-versa;
    fragmento sem simbolo so com marca comment-only no registro.
 4. Pin duplicado entre fragmentos: 156 simbolos/174 pins extras (medido integracao)
    medidos (espelhos concordantes). Baseline e teto: duplicar
    pin novo = FAIL; conflito de valor = FAIL sempre.
 5. Header drift: "(N =y, M =m)" e "canonico, N linhas" no
    header tem que bater com o medido do proprio arquivo.

audit() e puro (dict nome->texto) p/ mutante em memoria, sem
tempfile. Uso: [--root .] [--self-test]. Exit 0 PASS, 1 FAIL, 2 IO.
NAO-FLASHABLE, HW=0, sem flash/reboot/UFS.
"""
import argparse
import collections
import pathlib
import re
import sys

CFG = "arch/arm64/configs"
REGISTRY = "docs/real/73-defconfig-fragmentos.md"
SET = re.compile(r"^(CONFIG_[A-Z0-9_]+)=(.*)$")
UNSET = re.compile(r"^# (CONFIG_[A-Z0-9_]+) is not set$")
FOREIGN_TOKENS = ("XILINX", "ALTERA", "SERIAL_FSL_", "SERIAL_SPRD",
                  "QCOM", "QUALCOMM", "EXYNOS", "TEGRA", "SUNXI",
                  "ROCKCHIP", "RENESAS", "HISILICON", "UNISOC",
                  "ZYNQ", "VERSAL", "SIFIVE", "STARFIVE")
BASELINE_DUP_SYMS = 172  # medido integracao caca2 (54 fragmentos)


def parse(text):
    out = {}
    for line in text.splitlines():
        m = SET.match(line) or UNSET.match(line)
        if m:
            out[m.group(1)] = m.group(2) if SET.match(line) else "n"
    return out


def audit(files, registry, baseline_dup=BASELINE_DUP_SYMS):
    """files: {basename: texto} de arch/arm64/configs."""
    findings = []
    parsed = {name: parse(text) for name, text in files.items()}
    for name, syms in sorted(parsed.items()):
        for sym, val in sorted(syms.items()):
            if val in ("y", "m") and any(t in sym for t in FOREIGN_TOKENS):
                findings.append(f"estrangeiro-ligado {sym}={val}@{name}")
    defc = parsed.get("rodin_defconfig", {})
    seed = parsed.get("seed-off.config", {})
    for sym in sorted(set(defc) ^ set(seed)):
        onde = "defconfig" if sym in defc else "seed-off"
        findings.append(f"drift-seed {sym} so-no-{onde}")
    for sym in sorted(set(defc) & set(seed)):
        if defc[sym] != seed[sym]:
            findings.append(f"drift-seed {sym} defconfig={defc[sym]} "
                            f"seed={seed[sym]}")
    for name in ("rodin_defconfig", "seed-off.config"):
        text, syms = files.get(name, ""), parsed.get(name, {})
        m = re.search(r"\((\d+) =y, (\d+) =m\)", text)
        if m and (int(m.group(1)), int(m.group(2))) != (
                sum(v == "y" for v in syms.values()),
                sum(v == "m" for v in syms.values())):
            findings.append(f"header-drift {name} declara "
                            f"{m.group(1)}y/{m.group(2)}m")
        m = re.search(r"canonico, (\d+) linhas", text)
        if m and int(m.group(1)) != len(text.splitlines()):
            findings.append(f"header-drift {name} declara "
                            f"{m.group(1)} linhas, real "
                            f"{len(text.splitlines())}")
    frags = {n: s for n, s in parsed.items()
             if n.startswith("rodin-73-") and n.endswith(".config")}
    reg = {}
    for line in registry.splitlines():
        m = re.search(r"(rodin-73-[a-z0-9-]+\.config)(.*)", line)
        if m:
            reg[m.group(1)] = m.group(2)
    for name in sorted(set(frags) - set(reg)):
        findings.append(f"fragmento-orfao {name} fora do registro")
    for name in sorted(set(reg) - set(frags)):
        findings.append(f"registro-fantasma {name} sem arquivo")
    for name, syms in sorted(frags.items()):
        if not syms and "comment-only" not in reg.get(name, ""):
            findings.append(f"fragmento-vazio {name} sem marca "
                            "comment-only")
    where = collections.defaultdict(list)
    for name, syms in frags.items():
        for sym, val in syms.items():
            where[sym].append((name, val))
    dup = {s: v for s, v in where.items() if len(v) > 1}
    for sym, owners in sorted(dup.items()):
        if len({v for _, v in owners}) > 1:
            findings.append(f"pin-conflito {sym} {owners}")
    if len(dup) > baseline_dup:
        findings.append(f"pin-duplicado {len(dup)} simbolos > "
                        f"baseline {baseline_dup}")
    stats = {"defconfig": len(defc), "seed": len(seed),
             "fragmentos": len(frags), "dup_syms": len(dup),
             "dup_extra": sum(len(v) - 1 for v in dup.values())}
    return findings, stats


def self_test():
    base_files = {
        "rodin_defconfig": "# (1 =y, 0 =m)\nCONFIG_INPUT=y\n"
                           "# CONFIG_MTK_WIFI_BT_MT6899 is not set\n",
        "seed-off.config": "# (1 =y, 0 =m)\nCONFIG_INPUT=y\n"
                           "# CONFIG_MTK_WIFI_BT_MT6899 is not set\n",
        "rodin-73-a.config": "CONFIG_INPUT=y\n",
        "rodin-73-b.config": "# CONFIG_SND is not set\n",
    }
    base_reg = "- rodin-73-a.config\n- rodin-73-b.config\n"
    cases = []

    def mutant(name, files, reg=base_reg, baseline=0):
        findings, _ = audit(files, reg, baseline_dup=baseline)
        cases.append((name, bool(findings),
                      findings[0] if findings else "SEM FINDING"))

    ok, _ = audit(base_files, base_reg, baseline_dup=0)
    cases.append(("base-limpa-passa", not ok, ok[0] if ok else "PASS"))
    f = dict(base_files); f["rodin_defconfig"] += "CONFIG_XILINX_SDFEC=m\n"
    f["seed-off.config"] += "CONFIG_XILINX_SDFEC=m\n"
    mutant("estrangeiro-ligado", f)
    f = dict(base_files); f["rodin_defconfig"] += "CONFIG_NOVO=y\n"
    mutant("drift-seed-so-defconfig", f)
    f = dict(base_files)
    f["seed-off.config"] = f["seed-off.config"].replace(
        "CONFIG_INPUT=y", "# CONFIG_INPUT is not set")
    mutant("drift-seed-valor", f)
    f = dict(base_files); f["rodin-73-orfa.config"] = "CONFIG_INPUT=y\n"
    mutant("fragmento-orfao", f)
    mutant("registro-fantasma", base_files,
           base_reg + "- rodin-73-fantasma.config\n")
    f = dict(base_files); f["rodin-73-b.config"] = "# so comentario\n"
    mutant("fragmento-vazio-sem-marca", f)
    f = dict(base_files); f["rodin-73-b.config"] = "CONFIG_INPUT=y\n"
    mutant("pin-duplicado-novo", f)
    f = dict(base_files)
    f["rodin-73-b.config"] = "# CONFIG_INPUT is not set\n"
    mutant("pin-conflito", f)
    f = dict(base_files)
    f["rodin_defconfig"] = f["rodin_defconfig"].replace(
        "(1 =y, 0 =m)", "(2589 =y, 908 =m)")
    mutant("header-drift", f)
    bad = [c for c in cases if not c[1]]
    for name, passed, detail in cases:
        print(f"{'OK ' if passed else 'BAD'} {name}: {detail}")
    print(f"self-test: {len(cases) - len(bad)}/{len(cases)}")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    root = pathlib.Path(args.root)
    try:
        files = {p.name: p.read_text()
                 for p in sorted((root / CFG).glob("*"))
                 if p.is_file()}
        registry = (root / REGISTRY).read_text()
    except OSError as exc:
        print(f"IO: {exc}")
        return 2
    findings, stats = audit(files, registry)
    for finding in findings:
        print(f"FAIL {finding}")
    print(f"{'FAIL' if findings else 'PASS'} caca2 {stats} "
          f"findings={len(findings)} NAO-FLASHABLE HW=0")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
