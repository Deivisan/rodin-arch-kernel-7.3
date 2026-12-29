#!/usr/bin/env python3
"""Mutantes da cobranca do hook: cadeia valida PASS, elo quebrado
FAIL. Importa confere() direto (sem tempfile/subprocess): roda
igual na VM read-only e no CI; o CLI roda no ci-guardas na arvore
real. Mutante orfao = preflight sem check-ci-orfaos (orfao local
so apareceria pos-push) e hook apagado/sem +x sem o CI notar.
"""
import importlib.util
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "check_hook_pre_push", RAIZ / "scripts/ci/check-hook-pre-push.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

HOOK = """#!/bin/bash
set -uo pipefail
if [ "${PREFLIGHT_SKIP:-0}" = 1 ]; then
\techo "pre-push: PREFLIGHT_SKIP=1, pulado" >&2
\texit 0
fi
ROOT="$(git rev-parse --show-toplevel)" || exit 1
exec bash "$ROOT/scripts/ci/preflight.sh"
"""
PREFLIGHT = """#!/bin/bash
set -uo pipefail
out="$(timeout 120 python3 scripts/ci/check-ci-orfaos.py 2>&1)" \\
\t|| { echo "$out" | tail -5; fail "check-ci-orfaos.py"; }
"""
GUARDAS = """jobs:
  mini:
    steps:
      - name: guardas fail-closed
        run: |
          test -x .githooks/pre-push
          bash -n .githooks/pre-push
          python3 scripts/ci/check-ci-orfaos.py
          python3 scripts/ci/check-hook-pre-push.py
"""


def main():
    casos = [
        # (nome, hook, hook_x, preflight, guardas, erros_min)
        ("cadeia valida", HOOK, True, PREFLIGHT, GUARDAS, 0),
        ("hook ausente", None, False, PREFLIGHT, GUARDAS, 1),
        ("hook sem +x", HOOK, False, PREFLIGHT, GUARDAS, 1),
        ("hook so echo preflight",
         HOOK.replace('exec bash "$ROOT/scripts/ci/preflight.sh"',
                      'echo scripts/ci/preflight.sh'),
         True, PREFLIGHT, GUARDAS, 1),
        ("hook exit 0 antes",
         HOOK.replace('ROOT=', 'exit 0\nROOT='),
         True, PREFLIGHT, GUARDAS, 1),
        ("hook mascara preflight",
         HOOK.replace('exec bash "$ROOT/scripts/ci/preflight.sh"',
                      'bash "$ROOT/scripts/ci/preflight.sh" || true'),
         True, PREFLIGHT, GUARDAS, 1),
        ("bypass por default",
         HOOK.replace("PREFLIGHT_SKIP:-0", "PREFLIGHT_SKIP:-1"),
         True, PREFLIGHT, GUARDAS, 1),
        ("preflight ausente", HOOK, True, None, GUARDAS, 1),
        ("mutante orfao: preflight sem orfaos",
         HOOK, True, "#!/bin/bash\necho ok\n", GUARDAS, 1),
        ("preflight so echo orfaos",
         HOOK, True,
         PREFLIGHT.replace("timeout 120 python3", "echo python3"),
         GUARDAS, 1),
        ("orfaos em branch morta",
         HOOK, True,
         "#!/bin/bash\nif false; then\n"
         "python3 scripts/ci/check-ci-orfaos.py\nfi\n",
         GUARDAS, 1),
        ("guardas sem test -x hook",
         HOOK, True, PREFLIGHT,
         GUARDAS.replace("test -x .githooks/pre-push\n", ""), 1),
        ("guardas sem checker do hook",
         HOOK, True, PREFLIGHT,
         GUARDAS.replace(
             "python3 scripts/ci/check-hook-pre-push.py\n", ""), 1),
        ("guardas so echo checker",
         HOOK, True, PREFLIGHT,
         GUARDAS.replace("python3 scripts/ci/check-hook-pre-push.py",
                         "echo python3 scripts/ci/"
                         "check-hook-pre-push.py"), 1),
        ("guardas sem orfaos",
         HOOK, True, PREFLIGHT,
         GUARDAS.replace(
             "python3 scripts/ci/check-ci-orfaos.py\n", ""), 1),
    ]
    falhas = 0
    for nome, hook, hook_x, pre, gua, esperado in casos:
        erros = mod.confere(hook, hook_x, pre, gua)
        ok = (len(erros) >= esperado) if esperado else (not erros)
        print(f"{'PASS' if ok else 'FAIL'}: {nome} -> {erros}")
        falhas += 0 if ok else 1
    if falhas:
        print(f"FAIL: {falhas} mutante(s) vivo(s)")
        return 1
    print(f"OK: {len(casos)} casos, mutantes mortos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
