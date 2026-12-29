#!/usr/bin/env python3
"""Testes da trava self-hosted x fork (tuplas exatas, parser duro).

Inclui os bypasses provados contra a versao anterior do checker
(lane4 loop50): runs-on d8 sozinho/lista/quotes, matrix, job com
underscore/maiuscula, segundo job D8, secrets herdado do top-level.
Rodar: python3 tests/test_check_self_hosted_fork.py
"""
import importlib.util
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "chk", RAIZ / "scripts/ci/check-self-hosted-fork.py")
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)

D8 = "[self-hosted, Linux, ARM64, d8, kernel]"
MODAL = "[self-hosted, modal, x64, kernel64]"


def wf(job="build", runs="ubuntu-24.04", trig="  pull_request:\n",
       extra="", cabecalho=""):
    return (f"name: x\non:\n{trig}{cabecalho}permissions:\n"
            f"  contents: read\njobs:\n  {job}:\n"
            f"    runs-on: {runs}\n{extra}    steps:\n"
            "      - run: echo ok\n")


def caso(arquivo, texto):
    with tempfile.TemporaryDirectory() as d:
        wf_dir = Path(d) / ".github/workflows"
        wf_dir.mkdir(parents=True)
        (wf_dir / arquivo).write_text(texto, encoding="utf-8")
        return chk.checar(d)


# (nome, arquivo, texto, deve_reprovar)
CASOS = [
    ("controle-ubuntu-pr", "ci-testes-a.yml", wf(), False),
    ("controle-modal-dispatch", "kernel-modal.yml",
     wf(runs=MODAL, trig="  workflow_dispatch:\n"), False),
    ("controle-kernel-d8-dispatch", "kernel-d8.yml",
     wf(runs=D8, trig="  workflow_dispatch:\n"), False),
    ("ci-build-d8-sem-tupla", "ci-build.yml",
     wf(job="kernel-mini", runs=D8,
        trig="  push:\n  workflow_dispatch:\n"), True),
    ("kernel-d8-com-push", "kernel-d8.yml",
     wf(runs=D8, trig="  push:\n  workflow_dispatch:\n"), True),
    ("kernel-d8-push-aspas", "kernel-d8.yml",
     "name: kernel-d8\non:\n  'push':\n  workflow_dispatch:\n"
     f"jobs:\n  build:\n    runs-on: {D8}\n"
     "    steps:\n      - run: echo ok\n", True),
    ("kernel-d8-schedule", "kernel-d8.yml",
     wf(runs=D8, trig="  schedule:\n  workflow_dispatch:\n"), True),
    ("kernel-d8-workflow-run", "kernel-d8.yml",
     wf(runs=D8, trig="  workflow_run:\n  workflow_dispatch:\n"), True),
    ("kernel-d8-secrets", "kernel-d8.yml",
     wf(runs=D8, trig="  workflow_dispatch:\n",
        extra="    env:\n      T: ${{ secrets.ALGO }}\n"), True),
    ("selfhosted-pr", "evil.yml", wf(runs="[self-hosted, d8]"), True),
    ("runs-on-d8-sozinho", "evil.yml", wf(runs="d8"), True),
    ("runs-on-lista-d8", "evil.yml", wf(runs="[d8]"), True),
    ("runs-on-aspas", "evil.yml", wf(runs="'d8'"), True),
    ("runs-on-matrix", "evil.yml",
     wf(runs="${{ matrix.os }}",
        extra="    strategy:\n      matrix:\n        os: [d8]\n"), True),
    ("job-underscore", "evil.yml",
     wf(job="meu_job", runs="[self-hosted, d8]"), True),
    ("job-maiuscula", "evil.yml",
     wf(job="Build", runs="[self-hosted, d8]"), True),
    ("runs-on-multilinha", "evil.yml",
     "name: x\non:\n  pull_request:\njobs:\n  build:\n"
     "    runs-on:\n      - self-hosted\n      - d8\n"
     "    steps:\n      - run: echo ok\n", True),
    ("on-flow-pr", "kernel-d8.yml",
     "name: kernel-d8\non: [pull_request, workflow_dispatch]\n"
     f"jobs:\n  build:\n    runs-on: {D8}\n"
     "    steps:\n      - run: echo ok\n", True),
    ("on-aspas-pr", "kernel-d8.yml",
     "name: kernel-d8\n'on':\n  'pull_request':\n"
     f"  workflow_dispatch:\njobs:\n  build:\n"
     f"    runs-on: {D8}\n    steps:\n      - run: echo ok\n", True),
    ("segundo-job-d8", "kernel-d8.yml",
     "name: kernel-d8\non:\n  workflow_dispatch:\njobs:\n"
     f"  build:\n    runs-on: {D8}\n"
     "    steps:\n      - run: echo ok\n"
     "  extra_job:\n    runs-on: [self-hosted, d8]\n"
     "    steps:\n      - run: echo pwn\n", True),
    ("reusable-uses", "evil.yml",
     "name: x\non:\n  pull_request:\njobs:\n  build:\n"
     "    uses: ./.github/workflows/ci-build.yml\n", True),
    ("secrets-heranca", "kernel-d8.yml",
     wf(runs=D8, trig="  workflow_dispatch:\n",
        cabecalho="env:\n  T: ${{ secrets.ALGO }}\n"), True),
    ("modal-com-push", "kernel-modal.yml",
     wf(runs=MODAL, trig="  push:\n  workflow_dispatch:\n"), True),
    ("d8-label-trocado", "kernel-d8.yml",
     wf(runs="[self-hosted, d8, kernel]",
        trig="  workflow_dispatch:\n"), True),
    ("pull-request-target", "evil.yml",
     wf(trig="  pull_request_target:\n"), True),
]


def main():
    falhas = []
    for nome, arquivo, texto, deve_reprovar in CASOS:
        erros = caso(arquivo, texto)
        ok = bool(erros) == deve_reprovar
        print(f"{'ok  ' if ok else 'FAIL'} {nome}: {erros}")
        if not ok:
            falhas.append(nome)
    print(f"{len(CASOS) - len(falhas)}/{len(CASOS)} casos ok")
    return 1 if falhas else 0


if __name__ == "__main__":
    raise SystemExit(main())
