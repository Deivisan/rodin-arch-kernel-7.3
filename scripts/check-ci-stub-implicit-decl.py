#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate anti declaracao implicita nos stub-compile (lane08, HW=0).

Causa medida (2026-12-29, amostra 36 failures recentes): stub-compile
reprovou 2x por implicit declaration (mtk_dsi_mt6899.c:207
platform_irq_count @a78d609 testes-a e @94d9543 testes-b) e so foi
descoberto no shard de testes, depois do push. As causas maiores ja
tem lane: orfao/baseline (lane6), ld ausente (lane1 preflight
HOSTCC), pin/fixture defasado (lanes2-4), hook pre-push (lane5),
ccache D8 (lane7). Esta e a proxima nao coberta.

Este gate deriva os alvos da arvore (nada hardcoded): todo
tests/test_*.py com gcc -fsyntax-only nomeia um .c; para cada .c
resolvido em drivers/, toda chamada de funcao minuscula precisa ter
declaracao visivel em um destes lugares derivados:
 1. definicao no proprio .c ou #define macro;
 2. header irmao (.h no mesmo diretorio do .c);
 3. stub/declaracao dentro do proprio teste que compila (string
    com o prototipo, ex.: "int platform_irq_count(...);").
Chamada sem declaracao em nenhum = FAIL nomeado aqui (guardas,
segundos), em vez de implicit-function-declaration no shard.
ALL_CAPS (macro de kernel), keywords C e campo de struct (.x()/->x())
sao isentos. audit() e puro (dict caminho->texto) p/ mutante em
memoria. Uso: [--root .] [--self-test]. Exit 0 PASS, 1 FAIL, 2 IO.
NAO-FLASHABLE, HW=0, sem rede, sem compilar.
"""
import argparse
import pathlib
import re
import sys

KEYWORDS = {
    "if", "for", "while", "switch", "return", "sizeof", "do", "else",
    "case", "goto", "typeof", "alignof", "offsetof", "defined",
    "static_assert", "_static_assert",
}
CALL = re.compile(r"(?<![\w.\->])([a-z_][a-z0-9_]*)\s*\(")
ANYCALL = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)\s*\(")
DEFINE = re.compile(r"^\s*#\s*define\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(", re.M)
CFILE = re.compile(r"([A-Za-z0-9_-]+\.c)\b")


def strip_c(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    text = re.sub(r"//[^\n]*", " ", text)
    text = re.sub(r'"(?:\\.|[^"\\])*"', '""', text)
    text = re.sub(r"'(?:\\.|[^'\\])*'", "''", text)
    return text


def audit(files):
    """files: dict caminho POSIX -> texto. Retorna lista de erros."""
    errors = []
    tests = {p: t for p, t in files.items()
             if p.startswith("tests/") and p.endswith(".py")
             and "fsyntax-only" in t}
    if not tests:
        return ["nenhum teste stub-compile (fsyntax-only) derivado: "
                "gate sem alvo = fail-closed"]
    drivers = {pathlib.PurePosixPath(p).name: p for p in files
               if p.endswith(".c")
               and not p.startswith(("tests/", "lab/", "patches/"))}
    # headers stub versionados (tests/*-stub-include/**.h) declaram
    # a API kernel que o stub-compile enxerga via -I
    stub_declared = set()
    for p, t in files.items():
        if p.startswith("tests/") and p.endswith(".h"):
            stub_declared |= set(ANYCALL.findall(strip_c(t)))
            stub_declared |= set(DEFINE.findall(t))
    checked = 0
    for tpath, ttext in sorted(tests.items()):
        targets = sorted(set(CFILE.findall(ttext)))
        declared_test = set(ANYCALL.findall(ttext))
        for name in targets:
            cpath = drivers.get(name)
            if cpath is None:
                continue  # .c gerado/fixture do teste, nao e driver
            checked += 1
            ctext = strip_c(files[cpath])
            declared = (set(declared_test) | stub_declared
                        | set(DEFINE.findall(ctext)))
            parent = str(pathlib.PurePosixPath(cpath).parent)
            for p, t in files.items():
                if p.startswith(parent + "/") and p.endswith(".h"):
                    declared |= set(ANYCALL.findall(strip_c(t)))
                    declared |= set(DEFINE.findall(t))
            # definicoes no proprio .c: nome(...) { (com ou sem static)
            declared |= set(re.findall(
                r"(?m)^[A-Za-z_][\w\s\*]*?\b([a-z_][a-z0-9_]*)\s*"
                r"\([^;{}]*\)\s*\{", ctext))
            for fn in sorted(set(CALL.findall(ctext))):
                if fn in KEYWORDS or fn in declared:
                    continue
                errors.append(
                    f"{cpath}: chamada sem declaracao visivel: {fn}() "
                    f"(stub em {tpath} nao declara; implicit "
                    f"declaration no stub-compile)")
    if checked == 0:
        errors.append("nenhum .c de drivers/ derivado dos testes "
                      "stub-compile: fail-closed")
    return errors


def self_test():
    base = {
        "tests/test_x.py": (
            'cmd = ["gcc", "-fsyntax-only", "drv_mt6899.c"]\n'
            'stub = "int platform_irq_count(void);"\n'),
        "drivers/gpu/drv_mt6899.c": (
            '#include "drv_mt6899.h"\n'
            "static int probe(void) { return platform_irq_count() "
            "+ helper(); }\n"),
        "drivers/gpu/drv_mt6899.h": "int helper(void);\n",
    }
    cases = []
    cases.append(("positivo", audit(base) == []))
    mut = dict(base)
    mut["tests/test_x.py"] = base["tests/test_x.py"].replace(
        "platform_irq_count", "outra_coisa")
    cases.append(("mutante sem stub reprova",
                  any("platform_irq_count" in e for e in audit(mut))))
    mut2 = dict(base)
    mut2["drivers/gpu/drv_mt6899.c"] = base["drivers/gpu/drv_mt6899.c"] \
        .replace("helper()", "funcao_nova_sem_decl()")
    cases.append(("mutante chamada nova reprova",
                  any("funcao_nova_sem_decl" in e for e in audit(mut2))))
    cases.append(("sem alvo fail-closed", audit({}) != []))
    ok = True
    for name, passed in cases:
        print(("PASS " if passed else "FAIL ") + "self-test " + name)
        ok = ok and passed
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    root = pathlib.Path(args.root)
    files = {}
    try:
        for p in sorted(root.rglob("*")):
            rel = p.relative_to(root).as_posix()
            if rel.startswith(("lab/", "patches/", ".git/")):
                continue
            if p.is_file() and p.suffix in (".py", ".c", ".h"):
                    files[p.relative_to(root).as_posix()] = \
                        p.read_text(errors="replace")
    except OSError as e:
        print(f"FAIL io: {e}", file=sys.stderr)
        return 2
    errors = audit(files)
    for e in errors:
        print("FAIL " + e)
    if errors:
        print(f"FAIL stub-implicit-decl: {len(errors)} finding(s)")
        return 1
    print("PASS stub-implicit-decl: toda chamada dos alvos "
          "stub-compile tem declaracao derivada (HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
