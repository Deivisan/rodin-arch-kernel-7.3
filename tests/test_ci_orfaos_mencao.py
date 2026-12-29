#!/usr/bin/env python3
"""Teste do ratchet de orfaos: mencao nao e execucao (NAO-FLASHABLE).

Mutantes (noite-0650 lane03, furo F4): checker que sempre falha
mascarado por (a) so `test -s`, (b) `echo`, (c) branch morta
`if false`, (d) basename em string morta de teste executado, e
teste que so aparece em comentario do workflow -- o ratchet tem
que reprovar todos como orfaos novos. Controle positivo: checker
executado de verdade e teste executado de verdade passam.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RATCHET = ROOT / "scripts/ci/check-ci-orfaos.py"
FALHA = "import sys; sys.exit(1)\n"


def monta(base, workflow):
    (base / ".github/workflows").mkdir(parents=True)
    (base / "scripts/ci").mkdir(parents=True)
    (base / "tests").mkdir(parents=True)
    (base / ".github/workflows/ci-x.yml").write_text(workflow)
    (base / "scripts/ci/ci-orfaos-baseline.txt").write_text("# vazia\n")
    for nome in ("tests", "echo", "branch", "string", "ok",
                 "print", "const"):
        (base / f"scripts/check-mutante-{nome}.py").write_text(FALHA)
    (base / "tests/test_mutante_vivo.py").write_text(
        'import subprocess\n'
        'MORTO = "check-mutante-string.py"\n'
        'CONST = "check-mutante-const.py"\n'
        'subprocess.run(["true"])\n'
        'print("check-mutante-print.py")\n'
        'print(CONST)\n')
    (base / "tests/test_mutante_comentario.py").write_text(
        'print("nunca roda")\n')


def roda(base):
    return subprocess.run(
        [sys.executable, str(RATCHET), "--root", str(base)],
        capture_output=True, text=True)


def main():
    workflow_morto = (
        "name: mutante\non: [push]\njobs:\n  x:\n"
        "    runs-on: ubuntu-latest\n    steps:\n      - run: |\n"
        "          test -s scripts/check-mutante-tests.py\n"
        "          echo scripts/check-mutante-echo.py\n"
        "          if false; then python3 "
        "scripts/check-mutante-branch.py; fi\n"
        "          # python3 tests/test_mutante_comentario.py\n"
        "          python3 tests/test_mutante_vivo.py\n"
        "          test -s scripts/check-mutante-ok.py && "
        "python3 scripts/check-mutante-ok.py\n")
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        monta(base, workflow_morto)
        r = roda(base)
        assert r.returncode == 1, \
            f"mutante mascarado passou: rc={r.returncode} {r.stdout}"
        for nome in ("tests", "echo", "branch", "string",
                     "print", "const"):
            assert f"checker scripts/check-mutante-{nome}.py" in r.stderr, \
                f"{nome} nao reprovado como orfao: {r.stderr}"
        assert "test tests/test_mutante_comentario.py" in r.stderr, \
            f"teste-comentario nao reprovado: {r.stderr}"
        assert "check-mutante-ok" not in r.stderr, \
            f"controle executado virou orfao: {r.stderr}"
    # caca-1035 lane07: interpretador fora de posicao de comando
    # (echo/printf/heredoc/name:) e string morta com cara de
    # execucao -- checker e teste mascarados assim sao orfaos.
    for rotulo, morto in (
            ("echo-python3",
             "          echo python3 scripts/check-mutante-echo.py\n"
             "          echo python3 tests/test_mutante_comentario.py\n"),
            ("printf-string",
             "          printf '%s\\n' "
             "'python3 scripts/check-mutante-echo.py' "
             "'python3 tests/test_mutante_comentario.py'\n"),
            ("heredoc",
             "          cat <<'EOF'\n"
             "          python3 scripts/check-mutante-echo.py\n"
             "          python3 tests/test_mutante_comentario.py\n"
             "          EOF\n")):
        wf = ("name: mutante\non: [push]\njobs:\n  x:\n"
              "    runs-on: ubuntu-latest\n    steps:\n      - run: |\n"
              + morto
              + "          python3 tests/test_mutante_vivo.py\n"
              "          test -s scripts/check-mutante-ok.py && "
              "python3 scripts/check-mutante-ok.py\n")
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            monta(base, wf)
            r = roda(base)
            assert r.returncode == 1, \
                f"{rotulo}: mascarado passou rc={r.returncode} {r.stdout}"
            assert "checker scripts/check-mutante-echo.py" in r.stderr, \
                f"{rotulo}: checker nao reprovado: {r.stderr}"
            assert "test tests/test_mutante_comentario.py" in r.stderr, \
                f"{rotulo}: teste nao reprovado: {r.stderr}"
            assert "check-mutante-ok" not in r.stderr, \
                f"{rotulo}: controle virou orfao: {r.stderr}"
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        monta(base,
              "name: mutante\non: [push]\njobs:\n  x:\n"
              "    runs-on: ubuntu-latest\n    steps:\n"
              "      - name: python3 scripts/check-mutante-echo.py\n"
              "        run: python3 tests/test_mutante_vivo.py\n")
        r = roda(base)
        assert r.returncode == 1, \
            f"name-step: mascarado passou rc={r.returncode} {r.stdout}"
        assert "checker scripts/check-mutante-echo.py" in r.stderr, \
            f"name-step: checker nao reprovado: {r.stderr}"
    # coord4-1109 lane07: if False Python, string com EXEC_API,
    # chamada no-op, step if:false, while false, funcao morta e
    # host via echo sao string morta -- orfao reprova.
    for rotulo, wf_extra, teste_extra in (
            ("if-false-py", "",
             'import subprocess\nif False:\n'
             '    subprocess.run(["python3",'
             ' "scripts/check-mutante-echo.py"], check=True)\n'),
            ("string-execapi", "",
             'import subprocess\n'
             'MORTO = "subprocess.run('
             "['scripts/check-mutante-echo.py'])\"\n"
             'subprocess.run(["true"])\n'),
            ("noop-call", "",
             'import subprocess\ndef registra(x):\n    pass\n'
             'registra("check-mutante-echo.py")\n'
             'subprocess.run(["true"])\n'),
            ("while-false", "          while false; do python3 "
             "scripts/check-mutante-echo.py; done\n", None),
            ("funcao-morta", "          morto() { python3 "
             "scripts/check-mutante-echo.py; }\n", None)):
        wf = ("name: mutante\non: [push]\njobs:\n  x:\n"
              "    runs-on: ubuntu-latest\n    steps:\n      - run: |\n"
              + wf_extra
              + "          python3 tests/test_mutante_vivo.py\n")
        with tempfile.TemporaryDirectory() as td:
            base = Path(td)
            monta(base, wf)
            if teste_extra is not None:
                (base / "tests/test_mutante_vivo.py").write_text(
                    teste_extra)
            r = roda(base)
            assert r.returncode == 1, \
                f"{rotulo}: mascarado passou rc={r.returncode}"
            assert "checker scripts/check-mutante-echo.py" \
                in r.stderr, f"{rotulo}: nao reprovado: {r.stderr}"
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        monta(base,
              "name: mutante\non: [push]\njobs:\n  x:\n"
              "    runs-on: ubuntu-latest\n    steps:\n"
              "      - run: |\n"
              "          echo host_test_mutante.c\n"
              "          python3 tests/test_mutante_vivo.py\n"
              "          python3 scripts/check-mutante-echo.py\n")
        (base / "tests/host_test_mutante.c").write_text(
            "int main(void) { return 1; }\n")
        r = roda(base)
        assert r.returncode == 1, \
            f"host-echo: mascarado passou rc={r.returncode}"
        assert "host tests/host_test_mutante.c" in r.stderr, \
            f"host-echo: nao reprovado: {r.stderr}"
    workflow_vivo = (
        "name: vivo\non: [push]\njobs:\n  x:\n"
        "    runs-on: ubuntu-latest\n    steps:\n      - run: |\n"
        "          python3 scripts/check-mutante-tests.py\n"
        "          python3 scripts/check-mutante-echo.py\n"
        "          python3 scripts/check-mutante-branch.py\n"
        "          python3 scripts/check-mutante-string.py\n"
        "          python3 scripts/check-mutante-ok.py\n"
        "          python3 scripts/check-mutante-print.py\n"
        "          python3 scripts/check-mutante-const.py\n"
        "          python3 tests/test_mutante_vivo.py\n"
        "          python3 tests/test_mutante_comentario.py\n")
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        monta(base, workflow_vivo)
        r = roda(base)
        assert r.returncode == 0, \
            f"controle positivo reprovou: rc={r.returncode} {r.stderr}"
    # vigia-0405 lane5: checker em subdir de scripts/ ou com
    # maiuscula era invisivel ao ratchet (walk so fora de
    # scripts/, glob minusculo) -- orfao novo assim reprova.
    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        monta(base, workflow_vivo)
        (base / "scripts/tests").mkdir(parents=True)
        (base / "scripts/tests/check-mutante-subdir.py").write_text(
            FALHA)
        (base / "scripts/Check-mutante-capital.py").write_text(FALHA)
        r = roda(base)
        assert r.returncode == 1, \
            f"subdir/capital: orfao escapou rc={r.returncode}"
        assert "checker scripts/tests/check-mutante-subdir.py" \
            in r.stderr, f"subdir nao reprovado: {r.stderr}"
        assert "checker scripts/Check-mutante-capital.py" \
            in r.stderr, f"capital nao reprovado: {r.stderr}"
    print("OK test_ci_orfaos_mencao: mencao/test-s/echo/branch-morta/"
          "string-morta/comentario nao contam; execucao real conta")
    return 0


if __name__ == "__main__":
    sys.exit(main())
