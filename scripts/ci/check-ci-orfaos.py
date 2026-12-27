#!/usr/bin/env python3
"""Ratchet de orfaos CI (rodin MT6899, NAO-FLASHABLE, HW=0).

Orfao = checker (scripts/check*.py|sh, scripts/ci/check*.py|sh) nao
referenciado transitivamente pelos workflows e nao exercitado por
nenhum teste executado no CI, ou teste (tests/test_*.py|sh,
scripts/test[-_]*.py, scripts/ci/test_*.py, fora do papel
test_swarm_*) nao executado (run-lane-tests explicitos/globs +
python3/bash direto em workflow ou script transitivamente
referenciado; glob de sintaxe nao conta).

Referencia quebrada tambem reprova: workflow/script transitivo
apontando para scripts/... inexistente, ou teste explicito/direto
ausente, nao passa mais silencioso (antes o queue pulava o
inexistente e o orfao sumia do placar).

Baseline scripts/ci/ci-orfaos-baseline.txt lista os orfaos
conhecidos (FAIL/hang/pin velho, nao plugaveis sem correcao).
FAIL se: orfao novo fora da baseline (mutante), entrada da
baseline que deixou de ser orfa/inexistente (ratchet so encolhe:
plugou, remove a linha), linha duplicada/malformada na baseline,
ou referencia quebrada. Enforcement apenas, zero celula.

Exercitado por teste = basename como token com fronteira
(noite-0650 caca3 lane3): substring de nome maior
(xcheck-x.py.bak, check-x.py.orig) NAO exercita check-x.py;
antes `basename in texto` mascarava o orfao e ainda forcava
remover a linha da baseline como "obsoleta".
"""
import argparse
import glob
import os
import re
import sys


def read(root, rel):
    with open(os.path.join(root, rel), errors="ignore") as f:
        return f.read()


def code_only(text):
    """Remove docstrings e comentarios (linha inteira e inline):
    mencao em prosa (ex.: check-scp-mt6899.sh na docstring do
    teste do sucessor, ou '# scripts/check-x.py' no fim de uma
    linha de workflow/Python) nao e execucao nem referencia de
    CI. Fail-closed: '#' em string pode esconder referencia real
    na mesma linha e gerar orfao visivel, nunca mascara um."""
    text = re.sub(r'"""(?:.|\n)*?"""', "", text)
    text = re.sub(r"'''(?:.|\n)*?'''", "", text)
    return "\n".join(re.sub(r"\s#.*$", "", ln)
                     for ln in text.splitlines()
                     if not ln.strip().startswith("#"))


def exercised(checker, exec_text):
    """Basename como token inteiro: fronteira = nao [A-Za-z0-9_.-]
    dos dois lados (aspas/barra/espaco valem; prefixo/sufixo de
    nome maior nao). Referencia legitima (path completo ou
    basename entre aspas) continua contando."""
    pat = re.compile(r"(?<![A-Za-z0-9_.-])"
                     + re.escape(os.path.basename(checker))
                     + r"(?![A-Za-z0-9_.-])")
    return any(pat.search(t) for t in exec_text)


def orphans(root):
    # todos os workflows, nao so ci-*: kernel-modal.yml e
    # qemu-smoke.yml tambem executam/referenciam scripts e uma
    # referencia quebrada neles nao pode passar silenciosa
    wf = sorted(glob.glob(os.path.join(root, ".github/workflows/*.yml"))
                + glob.glob(os.path.join(root,
                                         ".github/workflows/*.yaml")))
    wf = [os.path.relpath(p, root) for p in wf]
    if not wf:
        raise SystemExit("FAIL: nenhum workflow em .github/workflows/")
    wf_text = [read(root, f) for f in wf]
    # scripts referenciados transitivamente a partir dos workflows;
    # referenciado-mas-inexistente e FAIL, nunca skip silencioso
    queue = []
    for t in wf_text:
        queue += re.findall(r"scripts/[A-Za-z0-9_./-]+\.(?:py|sh)",
                            code_only(t))
    referenced = set()
    broken = set()
    while queue:
        p = queue.pop()
        if p in referenced or p in broken:
            continue
        if not os.path.isfile(os.path.join(root, p)):
            broken.add(p)
            continue
        referenced.add(p)
        queue += re.findall(r"scripts/[A-Za-z0-9_./-]+\.(?:py|sh)",
                             code_only(read(root, p)))
    # testes executados: explicitos+globs do run-lane + direto no
    # workflow + teste em scripts/ chamado por script referenciado
    # (ex.: mini-build.sh -> scripts/test-check-series-*.py)
    executed = set()
    lane = os.path.join(root, "scripts/ci/run-lane-tests.sh")
    if os.path.isfile(lane):
        txt = read(root, "scripts/ci/run-lane-tests.sh")
        m = re.search(r"explicitos=\((.*?)\)", txt, re.S)
        if m:
            executed |= set(re.findall(
                r"(?:tests|scripts(?:/ci)?)/test[-_][A-Za-z0-9_.-]+\.py",
                m.group(1)))
    for pat in ("tests/test_73_real_*.py", "tests/test_rodin_audio_*.py"):
        executed |= {os.path.relpath(p, root)
                     for p in glob.glob(os.path.join(root, pat))}
    for t in wf_text:
        executed |= set(re.findall(
            r"(?:python3|bash) ((?:tests|scripts(?:/ci)?)/"
            r"test[-_][A-Za-z0-9_.-]+\.(?:py|sh))", t))
    executed |= {p for p in referenced
                 if re.search(r"/test[-_][^/]+\.py$", p)}
    broken |= {t for t in executed
               if not os.path.isfile(os.path.join(root, t))}
    exec_text = [code_only(read(root, t)) for t in sorted(executed)
                 if os.path.isfile(os.path.join(root, t))]
    cand = []
    for pat in ("scripts/check*.py", "scripts/check*.sh",
                "scripts/ci/check*.py", "scripts/ci/check*.sh"):
        cand += [os.path.relpath(p, root)
                 for p in glob.glob(os.path.join(root, pat))]
    orphan_checkers = sorted(
        c for c in cand if c not in referenced
        and not exercised(c, exec_text))
    tests = []
    for pat in ("tests/test_*.py", "tests/test_*.sh",
                "scripts/test_*.py", "scripts/test-*.py",
                "scripts/ci/test_*.py"):
        tests += [os.path.relpath(p, root)
                  for p in glob.glob(os.path.join(root, pat))]
    orphan_tests = sorted(
        t for t in tests if t not in executed
        and not os.path.basename(t).startswith("test_swarm_"))
    return (orphan_checkers, orphan_tests, len(cand), len(tests),
            sorted(broken))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--print-orphans", action="store_true")
    args = ap.parse_args()
    oc, ot, n_check, n_test, broken = orphans(args.root)
    current = {f"checker {c}" for c in oc} | {f"test {t}" for t in ot}
    if args.print_orphans:
        print("\n".join(sorted(current)))
        for b in broken:
            print(f"broken {b}")
        return 1 if broken else 0
    base_path = os.path.join(args.root, "scripts/ci/ci-orfaos-baseline.txt")
    if not os.path.isfile(base_path):
        print("FAIL: baseline ausente scripts/ci/ci-orfaos-baseline.txt",
              file=sys.stderr)
        return 1
    lines = [ln.strip() for ln in read(
        args.root, "scripts/ci/ci-orfaos-baseline.txt").splitlines()
        if ln.strip() and not ln.strip().startswith("#")]
    baseline = set(lines)
    bad = sorted({ln for ln in lines if lines.count(ln) > 1}
                 | {ln for ln in lines
                    if not re.fullmatch(
                        r"(checker|test) (scripts|tests)/\S+", ln)})
    new = sorted(current - baseline)
    stale = sorted(baseline - current)
    for b in broken:
        print(f"FAIL referencia quebrada (inexistente): {b}",
              file=sys.stderr)
    for b in bad:
        print(f"FAIL baseline duplicada/malformada: {b}",
              file=sys.stderr)
    for n in new:
        print(f"FAIL orfao novo fora da baseline: {n}", file=sys.stderr)
    for s in stale:
        print(f"FAIL baseline obsoleta (remover linha): {s}", file=sys.stderr)
    if broken or bad or new or stale:
        return 1
    print(f"OK orfaos CI ratchet: checkers={n_check} testes={n_test} "
          f"orfaos_conhecidos={len(current)} "
          f"(checker={len(oc)} test={len(ot)}) novos=0 quebradas=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
