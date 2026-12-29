#!/usr/bin/env python3
# test_check_matrix_21.py -- mutantes do checker da matrix-21:
# remover/duplicar celula, fail-fast true, max-parallel menor,
# strategy em outro workflow e matrix citada TEM que reprovar.
# NAO-FLASHABLE, HW=0. Sem rede; copia workflows p/ tmp.
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts" / "ci" / "check-matrix-21.py"


def roda(root):
    r = subprocess.run([sys.executable, str(CHECKER), "--root", str(root)],
                       capture_output=True, text=True, timeout=60)
    return r.returncode, r.stdout + r.stderr


def main():
    assert CHECKER.is_file() and CHECKER.stat().st_size > 0, CHECKER
    rc, out = roda(ROOT)
    assert rc == 0, f"positivo rc={rc}: {out}"
    mutantes = [
        ("sem-celula", "ci-apply-check.yml",
         "          - fingerprint\n", ""),
        ("celula-duplicada", "ci-apply-check.yml",
         "          - nfc\n", "          - nfc\n          - nfc\n"),
        ("fail-fast-true", "ci-apply-check.yml",
         "      fail-fast: false", "      fail-fast: true"),
        ("max-parallel-1", "ci-apply-check.yml",
         "      max-parallel: 21", "      max-parallel: 1"),
        ("strategy-outro-wf", "ci-build.yml",
         "    runs-on:", "    strategy:\n      matrix:\n"
         "        x: [1]\n    runs-on:"),
        ("matrix-citada", "ci-apply-check.yml",
         "      matrix:", "      \"matrix\":"),
    ]
    for nome, arq, velho, novo in mutantes:
        with tempfile.TemporaryDirectory() as td:
            destino = pathlib.Path(td) / ".github" / "workflows"
            shutil.copytree(ROOT / ".github" / "workflows", destino)
            alvo = destino / arq
            texto = alvo.read_text(encoding="utf-8")
            assert velho in texto, f"{nome}: ancora ausente em {arq}"
            alvo.write_text(texto.replace(velho, novo, 1),
                            encoding="utf-8")
            rc, out = roda(pathlib.Path(td))
            assert rc == 1, f"mutante {nome} passou verde: {out}"
            print(f"PASS mutante {nome} reprovou")
    print("test_check_matrix_21 OK: positivo + 6 mutantes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
