#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Drop silencioso de defconfig reprova (lane44). NAO-FLASHABLE HW=0.

Buraco que fecha: check-rodin-defconfig-roundtrip.py roda bare no
ci-guardas e PASSA com RESOLVED-MISSING registrado no DEBT (round-trip
nao provado), e ninguem compara savedefconfig normalizado com o
rodin_defconfig. O mini-build (ci-build) reprova simbolo descartado
no .config real, mas aceita =m->=y em bloco e not-set ausente, com
allowlist inline sem motivo por simbolo nem ratchet.

Este gate nao tem DEBT: divergencia seed x resolvido/savedefconfig
so passa via DROP_ALLOW versionado, com motivo por simbolo, e
allowlist que cresce sem uso real (stale) ou sem motivo reprova.
Sem --resolved e sem --savedefconfig e FAIL (nunca PASS nao provado),
exceto --self-test (mutantes em memoria, p/ workflow leve).
Simbolo pode ter minuscula (ex.: MT76x0U no seed real): fora do
regex ele sumia do seed e o drop passava. Comentario "# CONFIG_..."
fora da forma exata "is not set" e MALFORMED, nunca comentario
ignorado: senao o off pretendido some e o resolvido pode ligar.
Espaco/tab na borda da linha tambem e MALFORMED, sem strip antes
de validar: linha indentada ou off com espaco no fim nao e a forma
canonica que Kconfig emite, e normalizar escondia a divergencia.

Uso real (arvore pinada/mini-build, fora deste overlay):
  make ARCH=arm64 O=<out> rodin_defconfig
  make ARCH=arm64 O=<out> savedefconfig   # gera <out>/defconfig
  check-rodin-defconfig-drop.py --resolved <out>/.config \
      --savedefconfig <out>/defconfig
Exit: 0 PASS, 1 FAIL, 2 uso/IO. Saida ordenada deterministica.
"""
import argparse
import pathlib
import re
import sys

DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
# Allowlist versionada: simbolo -> motivo (>=10 chars). Vazia = zero
# drop tolerado. Entrada sem drop real correspondente = stale = FAIL
# (ratchet: nao cresce preventivamente). Quitar = corrigir seed/Kconfig
# e remover a entrada no mesmo commit.
DROP_ALLOW = {}

SET_RE = re.compile(r"^CONFIG_([A-Za-z0-9_]+)=(.*)$")
OFF_RE = re.compile(r"^# CONFIG_([A-Za-z0-9_]+) is not set$")
# Comentario que comeca como linha de config mas nao e o off exato
# acima: intencao ambigua/drop silencioso, nunca ignorar.
COMMENT_CFG_RE = re.compile(r"^#+\s*CONFIG_")


def parse(text, label, findings):
    cfg = {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        # Sem strip: borda com espaco/tab nao e forma canonica de
        # defconfig/.config; normalizar aceitava indentado e off
        # com espaco no fim como se fossem a linha exata.
        line = raw
        if line != line.strip():
            findings.add(f"MALFORMED:{lineno}@{label}")
            continue
        if not line or (line.startswith("#") and not OFF_RE.match(line)):
            if line.startswith("CONFIG_") or COMMENT_CFG_RE.match(line):
                findings.add(f"MALFORMED:{lineno}@{label}")
            continue
        m = SET_RE.match(line) or OFF_RE.match(line)
        if not m:
            findings.add(f"MALFORMED:{lineno}@{label}")
            continue
        sym = m.group(1)
        val = m.group(2) if SET_RE.match(line) else "n"
        if sym in cfg:
            findings.add(f"DUPLICATE:{sym}@{label}")
        if val == "n" and SET_RE.match(line):
            findings.add(f"LITERAL-N:{sym}@{label}")
        cfg[sym] = val
    return cfg


def compare(seed, other, kind, allow, findings, allowed):
    """Todo simbolo do seed ausente/alterado em other = DROP nomeado.

    kind: ROUNDTRIP (resolvido) ou SAVEDEFCONFIG. Simbolo so em
    savedefconfig = EXTRA (seed nao e a fonte canonica). Resolvido
    tem simbolos legitimos fora do seed (defaults/select): sem EXTRA.
    Retorna conjunto de simbolos de allow efetivamente usados.
    """
    used = set()
    for sym, val in sorted(seed.items()):
        if other.get(sym) == val:
            continue
        if sym in allow and len(str(allow[sym]).strip()) >= 10:
            used.add(sym)
            allowed.add(f"ALLOW-DROP:{kind}:{sym}:seed={val},"
                        f"other={other.get(sym, 'absent')}:"
                        f"{allow[sym]}")
        else:
            findings.add(f"{kind}-DROP:{sym}:seed={val},"
                         f"other={other.get(sym, 'absent')}")
    if kind == "SAVEDEFCONFIG":
        for sym, val in sorted(other.items()):
            if sym not in seed:
                findings.add(f"SAVEDEFCONFIG-EXTRA:{sym}={val}")
    return used


def audit(seed_text, resolved_text=None, savedefconfig_text=None,
          allow=None):
    allow = DROP_ALLOW if allow is None else allow
    findings, allowed = set(), set()
    seed = parse(seed_text, "rodin_defconfig", findings)
    if not seed:
        findings.add("EMPTY-SEED@rodin_defconfig")
    for sym, motivo in sorted(allow.items()):
        if len(str(motivo).strip()) < 10:
            findings.add(f"ALLOW-DROP-SEM-MOTIVO:{sym}")
    used = set()
    compared = False
    if resolved_text is not None:
        compared = True
        resolved = parse(resolved_text, "resolved", findings)
        used |= compare(seed, resolved, "ROUNDTRIP", allow,
                        findings, allowed)
    if savedefconfig_text is not None:
        compared = True
        saved = parse(savedefconfig_text, "savedefconfig", findings)
        used |= compare(seed, saved, "SAVEDEFCONFIG", allow,
                        findings, allowed)
    if not compared:
        findings.add("RESOLVED-REQUIRED-MISSING@defconfig")
    for sym in sorted(set(allow) - used):
        if compared:
            findings.add(f"ALLOW-DROP-STALE:{sym}")
        else:
            findings.add(f"ALLOW-DROP-NAO-PROVADO:{sym}")
    return findings, allowed, seed


def self_test():
    seed = ("# NAO-FLASHABLE HW=0\nCONFIG_ARCH_MEDIATEK=y\n"
            "CONFIG_INPUT=m\n# CONFIG_KGDB is not set\n"
            "CONFIG_PANIC_TIMEOUT=0\n")
    clean = seed + "CONFIG_TTY=y\n"
    cases = []

    def case(name, expect_fail, needle, **kw):
        findings, allowed, _ = audit(seed, **kw)
        blob = "\n".join(sorted(findings | allowed))
        ok = (bool(findings) == expect_fail
              and (needle in blob if needle else True))
        cases.append(ok)
        print(f"{'PASS' if ok else 'FAIL'} {name}: "
              f"{'reprovou' if findings else 'passou'} "
              f"[{'; '.join(sorted(findings)) or 'sem finding'}]")

    case("limpo-resolvido", False, "", resolved_text=clean)
    case("limpo-savedefconfig", False, "",
         savedefconfig_text=seed)
    # (a) simbolo inexistente pinado no seed some no resolvido.
    findings, _, _ = audit(seed + "CONFIG_SIMBOLO_INEXISTENTE_XYZ=y\n",
                           resolved_text=clean)
    ok = any("SIMBOLO_INEXISTENTE_XYZ" in f for f in findings)
    cases.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} mutante-seed-inexistente: "
          f"{sorted(findings)}")
    # (b) dependencia insatisfeita: seed =y, resolvido not-set.
    case("mutante-dep-insatisfeita", True, "ROUNDTRIP-DROP:ARCH_MEDIATEK",
         resolved_text=clean.replace("CONFIG_ARCH_MEDIATEK=y",
                                     "# CONFIG_ARCH_MEDIATEK is not set"))
    # (c) forcado =y no Kconfig, seed pede =m: divergencia nomeada
    # (mini-build aceita =m->=y em bloco; aqui so via allowlist).
    case("mutante-m-forcado-y", True, "ROUNDTRIP-DROP:INPUT:seed=m,other=y",
         resolved_text=clean.replace("CONFIG_INPUT=m", "CONFIG_INPUT=y"))
    # savedefconfig omite simbolo do seed (promptless/default).
    case("mutante-savedefconfig-drop", True,
         "SAVEDEFCONFIG-DROP:PANIC_TIMEOUT",
         savedefconfig_text=seed.replace("CONFIG_PANIC_TIMEOUT=0\n", ""))
    case("mutante-savedefconfig-extra", True, "SAVEDEFCONFIG-EXTRA:TTY=y",
         savedefconfig_text=seed + "CONFIG_TTY=y\n")
    # Sem prova nenhuma nunca e PASS.
    case("sem-resolvido-fail", True, "RESOLVED-REQUIRED-MISSING")
    # Allowlist com motivo cobre drop conhecido e lista o motivo.
    case("allow-com-motivo", False, "ALLOW-DROP:ROUNDTRIP:INPUT",
         resolved_text=clean.replace("CONFIG_INPUT=m", "CONFIG_INPUT=y"),
         allow={"INPUT": "select forca =y, provado no mini-build"})
    # Allowlist sem motivo nao cobre.
    case("allow-sem-motivo-fail", True, "ALLOW-DROP-SEM-MOTIVO:INPUT",
         resolved_text=clean.replace("CONFIG_INPUT=m", "CONFIG_INPUT=y"),
         allow={"INPUT": "ok"})
    # Ratchet: allowlist cresce sem drop real = stale = FAIL.
    case("allow-stale-fail", True, "ALLOW-DROP-STALE:INPUT",
         resolved_text=clean,
         allow={"INPUT": "motivo longo o bastante aqui"})
    # Minuscula real do seed (MT76x0U): off ausente no resolvido e
    # drop nomeado, igual ao controle maiusculo; presente nos dois
    # lados passa. Antes sumia do seed e o drop era PASS.
    off_min = "# CONFIG_MT76x0U is not set\n"
    findings, _, _ = audit(seed + off_min, resolved_text=clean)
    ok = "ROUNDTRIP-DROP:MT76x0U:seed=n,other=absent" in findings
    cases.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} mutante-minusculo-ausente: "
          f"{sorted(findings)}")
    findings, _, _ = audit(seed + off_min,
                           resolved_text=clean + off_min)
    ok = not findings
    cases.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} minusculo-presente: "
          f"{sorted(findings)}")
    # Off malformado nao vira comentario ignorado: com o resolvido
    # ligando o simbolo, antes era PASS; agora e MALFORMED no seed.
    findings, _, _ = audit(
        seed + "# CONFIG_DEBUG_INFO is not set extra\n",
        resolved_text=clean + "CONFIG_DEBUG_INFO=y\n")
    ok = any(f.startswith("MALFORMED:") and f.endswith("@rodin_defconfig")
             for f in findings)
    cases.append(ok)
    print(f"{'PASS' if ok else 'FAIL'} mutante-off-malformado: "
          f"{sorted(findings)}")
    # Borda com espaco/tab nao normaliza: indentado, off e set com
    # espaco no fim sao MALFORMED nos dois lados, nunca a linha
    # canonica. Antes o strip() fazia todos passarem sem finding.
    for name, seed_mut, resolved_mut in (
            ("mutante-indentado-seed",
             seed.replace("CONFIG_INPUT=m", " CONFIG_INPUT=m"), clean),
            ("mutante-tab-seed",
             seed.replace("CONFIG_INPUT=m", "\tCONFIG_INPUT=m"), clean),
            ("mutante-off-trailing-seed",
             seed.replace("# CONFIG_KGDB is not set",
                          "# CONFIG_KGDB is not set "), clean),
            ("mutante-set-trailing-seed",
             seed.replace("CONFIG_INPUT=m", "CONFIG_INPUT=m "), clean),
            ("mutante-indentado-resolvido", seed,
             clean.replace("CONFIG_INPUT=m", " CONFIG_INPUT=m")),
            ("mutante-off-trailing-resolvido", seed,
             clean.replace("# CONFIG_KGDB is not set",
                           "# CONFIG_KGDB is not set "))):
        findings, _, _ = audit(seed_mut, resolved_text=resolved_mut)
        ok = any(f.startswith("MALFORMED:") for f in findings)
        cases.append(ok)
        print(f"{'PASS' if ok else 'FAIL'} {name}: {sorted(findings)}")
    print(f"self-test: {sum(cases)}/{len(cases)} casos ok")
    return all(cases)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--resolved")
    ap.add_argument("--savedefconfig")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return 0 if self_test() else 1
    seed_path = pathlib.Path(args.root) / DEFCONFIG
    try:
        seed_text = seed_path.read_text()
        resolved = (pathlib.Path(args.resolved).read_text()
                    if args.resolved else None)
        saved = (pathlib.Path(args.savedefconfig).read_text()
                 if args.savedefconfig else None)
    except OSError as e:
        print(f"FAIL IO: {e}", file=sys.stderr)
        return 2
    findings, allowed, seed = audit(seed_text, resolved, saved)
    for line in sorted(allowed):
        print(line)
    for line in sorted(findings):
        print(f"FAIL: {line}", file=sys.stderr)
    print(f"{'PASS' if not findings else 'FAIL'}: defconfig-drop "
          f"seed={len(seed)} simbolos, dropados/divergencias="
          f"{len(findings)}, allowlist_usada={len(allowed)} "
          f"NAO-FLASHABLE HW=0")
    return 0 if not findings else 1


if __name__ == "__main__":
    sys.exit(main())
