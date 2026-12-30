#!/usr/bin/env python3
"""Mutantes de check-workflow-permissoes (lane9-seguranca).

Furo medido em ff917a2: so *.yml era varrido, mas o GitHub tambem
executa *.yaml -- evil.yaml (pull_request + write-all + secrets.*
+ uses@main) ao lado dos workflows reais passava em silencio.
confere_textos() e puro: mutante sem filesystem/tempfile.
NAO-FLASHABLE, HW=0.
"""
import importlib.util
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "check_workflow_permissoes",
    RAIZ / "scripts/ci/check-workflow-permissoes.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

LEGIT = """name: ci
on:
  pull_request:
permissions:
  contents: read
jobs:
  x:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262
        with:
          persist-credentials: false
"""
EVIL = """name: evil
on:
  pull_request:
permissions: write-all
jobs:
  x:
    runs-on: ubuntu-24.04
    steps:
      - uses: evil/action@main
        env:
          T: ${{ secrets.FOO }}
"""


def main():
    casos = [
        ("legit yml", {"ci.yml": LEGIT}, 0),
        ("legit yaml", {"ci.yaml": LEGIT}, 0),
        ("evil yml", {"ci.yml": LEGIT, "evil.yml": EVIL}, 1),
        ("evil yaml ao lado do legit",
         {"ci.yml": LEGIT, "evil.yaml": EVIL}, 1),
        ("evil yaml sozinho", {"evil.yaml": EVIL}, 1),
        ("zero workflow", {}, 1),
        ("secrets fora do modal",
         {"ci.yml": LEGIT.replace(
             "persist-credentials: false",
             "persist-credentials: false\n"
             "      - run: echo ${{ secrets.FOO }}")}, 1),
        ("modal com pull_request",
         {"kernel-modal.yml": LEGIT.replace(
             "name: ci", "name: kernel-modal")}, 1),
    ]
    falhas = 0
    for nome, textos, esperado in casos:
        erros = mod.confere_textos(textos)
        ok = (not erros) == (esperado == 0)
        print(f"{'PASS' if ok else 'FAIL'} mutante {nome}: "
              f"erros={len(erros)}")
        if not ok:
            falhas += 1
            print(erros, file=sys.stderr)
    # arvore real: yml+yaml conferidos, nenhum erro
    reais = mod.confere(str(RAIZ / ".github/workflows"))
    n = len(mod.arquivos_workflow(str(RAIZ / ".github/workflows")))
    print(f"{'PASS' if not reais and n >= 9 else 'FAIL'} "
          f"workflows reais: n={n} erros={len(reais)}")
    if reais or n < 9:
        falhas += 1
    if falhas:
        print(f"FAIL: {falhas} caso(s)", file=sys.stderr)
        return 1
    print(f"workflow-permissoes mutantes OK: {len(casos)} casos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
