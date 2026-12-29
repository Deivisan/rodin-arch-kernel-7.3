#!/usr/bin/env python3
"""Mutantes do check-failfast-guarda.py (fail-fast/dedup).

Legitimo (guarda hosted leve + pesado com needs, D8 dispatch-
only) tem que PASSAR; cada mutante que fura o gate, mascara a
guarda, poe a guarda no self-hosted ou abre trigger p/ fork na
D8 tem que REPROVAR (rc=1). Sem rede; fixtures em tempdir.
Uso: python3 tests/test_check_failfast_guarda.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CHECKER = RAIZ / "scripts" / "ci" / "check-failfast-guarda.py"
CHECKERS = [
    "scripts/ci/check-higiene-repo.py",
    "scripts/ci/check-patches-sanitizados.py",
    "scripts/check-rodin-ci-workflows.py",
    "scripts/ci/check-workflow-permissoes.py",
    "scripts/ci/check-workflow-estrutura.py",
    "scripts/ci/check-self-hosted-fork.py",
    "scripts/ci/check-artefatos-trackeados.py",
    "scripts/ci/check-ci-orfaos.py",
    "scripts/ci/check-failfast-guarda.py",
]
GUARDA = """  guarda:
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262 # v4
        with:
          persist-credentials: false
      - name: guarda leve
        timeout-minutes: 3
        run: |
          set -euo pipefail
""" + "".join(f"          python3 {c}\n" for c in CHECKERS)


def workflow(nome, pesado, runs_on, triggers, needs_extra=""):
    trig = "".join(f"  {t}:\n" for t in triggers)
    needs = "    needs:\n" + needs_extra + "      - guarda\n"
    return (f"name: {nome}\non:\n{trig}permissions:\n  contents: read\n"
            f"jobs:\n{GUARDA}  {pesado}:\n{needs}"
            f"    runs-on: {runs_on}\n    timeout-minutes: 38\n"
            "    steps:\n      - run: echo pesado\n")


def legitimos():
    return {
        "ci-build.yml": workflow("ci-build", "kernel-mini", "ubuntu-24.04",
                                 ["push", "pull_request",
                                  "workflow_dispatch"]),
        "qemu-smoke.yml": workflow("qemu-smoke", "qemu", "ubuntu-24.04",
                                   ["push", "pull_request",
                                    "workflow_dispatch"],
                                   needs_extra="      - self-test\n"),
        "kernel-d8.yml": workflow(
            "kernel-d8", "build",
            "[self-hosted, Linux, ARM64, d8, kernel]",
            ["workflow_dispatch"]),
    }


def roda(arquivos):
    with tempfile.TemporaryDirectory() as td:
        wf = Path(td) / ".github" / "workflows"
        wf.mkdir(parents=True)
        for nome, texto in arquivos.items():
            (wf / nome).write_text(texto, encoding="utf-8")
        r = subprocess.run([sys.executable, str(CHECKER), td],
                           capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr


def mutante(nome, arquivo, velho, novo):
    arqs = legitimos()
    assert velho in arqs[arquivo], f"fixture sem ancora: {nome}"
    arqs[arquivo] = arqs[arquivo].replace(velho, novo, 1)
    rc, saida = roda(arqs)
    assert rc == 1, f"mutante {nome} PASSOU (rc={rc}): {saida}"
    print(f"OK mutante reprovado: {nome}")


def main():
    rc, saida = roda(legitimos())
    assert rc == 0, f"legitimo reprovou (rc={rc}): {saida}"
    print("OK legitimo passa")
    # pesado sem needs da guarda: amplificacao volta
    mutante("build-sem-needs", "ci-build.yml",
            "    needs:\n      - guarda\n", "")
    mutante("qemu-sem-needs-guarda", "qemu-smoke.yml",
            "      - self-test\n      - guarda\n", "      - self-test\n")
    mutante("d8-sem-needs", "kernel-d8.yml",
            "    needs:\n      - guarda\n", "")
    # desvio de gate / mascara
    mutante("pesado-if-always", "ci-build.yml",
            "  kernel-mini:\n", "  kernel-mini:\n    if: always()\n")
    mutante("pesado-continue-on-error", "qemu-smoke.yml",
            "  qemu:\n", "  qemu:\n    continue-on-error: true\n")
    # guarda pesada, self-hosted ou mascarada nao e fail-fast
    mutante("guarda-self-hosted", "kernel-d8.yml",
            "  guarda:\n    runs-on: ubuntu-24.04\n",
            "  guarda:\n    runs-on: [self-hosted, Linux, ARM64, d8, kernel]\n")
    mutante("guarda-timeout-30", "ci-build.yml",
            "  guarda:\n    runs-on: ubuntu-24.04\n    timeout-minutes: 5\n",
            "  guarda:\n    runs-on: ubuntu-24.04\n    timeout-minutes: 30\n")
    mutante("guarda-sem-orfaos", "ci-build.yml",
            "          python3 scripts/ci/check-ci-orfaos.py\n", "")
    mutante("guarda-com-secrets", "qemu-smoke.yml",
            "          set -euo pipefail\n",
            "          set -euo pipefail\n          echo ${{ secrets.X }}\n")
    mutante("guarda-checkout-sem-pin", "ci-build.yml",
            "actions/checkout@11d5960a326750d5838078e36cf38b85af677262",
            "actions/checkout@v4")
    mutante("guarda-credencial-persistida", "ci-build.yml",
            "          persist-credentials: false\n",
            "          persist-credentials: true\n")
    # fork alcancando a D8 / permissoes abertas
    mutante("d8-com-pull-request", "kernel-d8.yml",
            "on:\n  workflow_dispatch:\n",
            "on:\n  pull_request:\n  workflow_dispatch:\n")
    mutante("contents-write", "ci-build.yml",
            "  contents: read\n", "  contents: write\n")
    print("OK: legitimo passa, 13 mutantes reprovam")
    return 0


if __name__ == "__main__":
    sys.exit(main())
