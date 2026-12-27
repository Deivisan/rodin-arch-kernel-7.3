#!/usr/bin/env python3
"""Ratchet de orfaos CI (rodin MT6899, NAO-FLASHABLE, HW=0).

Orfao = checker (scripts/check*.py|sh, scripts/ci/check*.py) nao
referenciado transitivamente pelos workflows e nao exercitado por
nenhum teste executado no CI, ou teste (tests/test_*.py, fora do
papel test_swarm_*) nao executado (run-lane-tests explicitos/globs
+ python3 direto em workflow; glob de sintaxe nao conta).

Baseline scripts/ci/ci-orfaos-baseline.txt lista os orfaos
conhecidos (FAIL/hang/pin velho, nao plugaveis sem correcao).
FAIL se: orfao novo fora da baseline (mutante), ou entrada da
baseline que deixou de ser orfa/inexistente (ratchet so encolhe:
plugou, remove a linha). Enforcement apenas, zero celula.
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
    """Remove docstrings e linhas de comentario: mencao em prosa
    (ex.: check-scp-mt6899.sh na docstring do teste do sucessor)
    nao e execucao nem referencia de CI."""
    text = re.sub(r'"""(?:.|\n)*?"""', "", text)
    text = re.sub(r"'''(?:.|\n)*?'''", "", text)
    return "\n".join(ln for ln in text.splitlines()
                     if not ln.strip().startswith("#"))


def orphans(root):
    wf = sorted(glob.glob(os.path.join(root,
                                       ".github/workflows/ci-*.yml")))
    wf = [os.path.relpath(p, root) for p in wf]
    if not wf:
        raise SystemExit("FAIL: nenhum workflow em .github/workflows/")
    wf_text = [read(root, f) for f in wf]
    # scripts referenciados transitivamente a partir dos workflows
    queue = []
    for t in wf_text:
        queue += re.findall(r"scripts/[A-Za-z0-9_./-]+\.(?:py|sh)",
                            code_only(t))
    referenced = set()
    while queue:
        p = queue.pop()
        if p in referenced or not os.path.isfile(os.path.join(root, p)):
            continue
        referenced.add(p)
        queue += re.findall(r"scripts/[A-Za-z0-9_./-]+\.(?:py|sh)",
                             code_only(read(root, p)))
    # testes executados: explicitos+globs do run-lane + direto no workflow
    executed = set()
    lane = os.path.join(root, "scripts/ci/run-lane-tests.sh")
    if os.path.isfile(lane):
        txt = read(root, "scripts/ci/run-lane-tests.sh")
        m = re.search(r"explicitos=\((.*?)\)", txt, re.S)
        if m:
            executed |= set(re.findall(
                r"(?:tests|scripts(?:/ci)?)/test_[A-Za-z0-9_.-]+\.py",
                m.group(1)))
    for pat in ("tests/test_73_real_*.py", "tests/test_rodin_audio_*.py"):
        executed |= {os.path.relpath(p, root)
                     for p in glob.glob(os.path.join(root, pat))}
    for t in wf_text:
        executed |= set(re.findall(r"python3 (tests/test_[A-Za-z0-9_.-]+\.py)", t))
    exec_text = [code_only(read(root, t)) for t in sorted(executed)
                 if os.path.isfile(os.path.join(root, t))]
    cand = []
    for pat in ("scripts/check*.py", "scripts/check*.sh",
                "scripts/ci/check*.py"):
        cand += [os.path.relpath(p, root)
                 for p in glob.glob(os.path.join(root, pat))]
    orphan_checkers = sorted(
        c for c in cand if c not in referenced
        and not any(os.path.basename(c) in t for t in exec_text))
    tests = [os.path.relpath(p, root)
             for p in glob.glob(os.path.join(root, "tests/test_*.py"))]
    orphan_tests = sorted(
        t for t in tests if t not in executed
        and not os.path.basename(t).startswith("test_swarm_"))
    return orphan_checkers, orphan_tests, len(cand), len(tests)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--print-orphans", action="store_true")
    args = ap.parse_args()
    oc, ot, n_check, n_test = orphans(args.root)
    current = {f"checker {c}" for c in oc} | {f"test {t}" for t in ot}
    if args.print_orphans:
        print("\n".join(sorted(current)))
        return 0
    base_path = os.path.join(args.root, "scripts/ci/ci-orfaos-baseline.txt")
    if not os.path.isfile(base_path):
        print("FAIL: baseline ausente scripts/ci/ci-orfaos-baseline.txt",
              file=sys.stderr)
        return 1
    baseline = {ln.strip() for ln in read(
        args.root, "scripts/ci/ci-orfaos-baseline.txt").splitlines()
        if ln.strip() and not ln.strip().startswith("#")}
    new = sorted(current - baseline)
    stale = sorted(baseline - current)
    for n in new:
        print(f"FAIL orfao novo fora da baseline: {n}", file=sys.stderr)
    for s in stale:
        print(f"FAIL baseline obsoleta (remover linha): {s}", file=sys.stderr)
    if new or stale:
        return 1
    print(f"OK orfaos CI ratchet: checkers={n_check} testes={n_test} "
          f"orfaos_conhecidos={len(current)} "
          f"(checker={len(oc)} test={len(ot)}) novos=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
