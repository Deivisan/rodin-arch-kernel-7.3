#!/usr/bin/env python3
"""Teste executado do gate: integro PASSA; mutantes em copia temp FALHAM."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECK = ROOT / "scripts" / "check-series-sha256-manifesto.py"


def copia(tmp):
    dst = Path(tmp)
    shutil.copytree(ROOT / "patches" / "rodin", dst / "patches" / "rodin")
    (dst / "scripts").mkdir()
    for n in ("manifesto-sha256.txt", "renumeracao.tsv"):
        shutil.copy(ROOT / "scripts" / n, dst / "scripts" / n)
    return dst


def roda(root, *extra):
    r = subprocess.run([sys.executable, str(CHECK), str(root), *extra],
                       capture_output=True, text=True)
    return r.returncode, (r.stdout + r.stderr).strip()


def main():
    falhas = []
    with tempfile.TemporaryDirectory() as tmp:
        rc, out = roda(copia(tmp)); print(f"[integro] rc={rc} {out}")
        if rc != 0: falhas.append("integro deveria PASSAR")
    with tempfile.TemporaryDirectory() as tmp:
        d = copia(tmp)
        alvo = sorted((d / "patches" / "rodin").glob("*.patch"))[0]
        alvo.write_bytes(alvo.read_bytes() + b"\n# adulterado\n")
        rc, out = roda(d); print(f"[mutante-adulterado] rc={rc} {out.splitlines()[0]}")
        if rc == 0: falhas.append("adulterado deveria FALHAR")
    with tempfile.TemporaryDirectory() as tmp:
        d = copia(tmp)
        s = d / "patches" / "rodin" / "series"
        linhas = s.read_text().splitlines()
        linhas[0], linhas[1] = linhas[1], linhas[0]  # renumeracao quebrada
        s.write_text("\n".join(linhas) + "\n")
        rc, out = roda(d); print(f"[mutante-renumerado] rc={rc} {out.splitlines()[0]}")
        if rc == 0: falhas.append("renumerado deveria FALHAR")
    with tempfile.TemporaryDirectory() as tmp:
        d = copia(tmp)
        (d / "scripts" / "manifesto-sha256.txt").unlink()
        rc, out = roda(d); print(f"[sem-manifesto] rc={rc} {out.splitlines()[-1]}")
        if rc == 0: falhas.append("sem manifesto deveria FALHAR")
        rc, out = roda(d, "--gerar-manifesto")
        print(f"[gerar-manifesto] rc={rc} {out.splitlines()[-1]}")
        if rc != 0: falhas.append("gerar manifesto deveria PASSAR")
    print("RESULT " + ("FAIL " + "; ".join(falhas) if falhas else "PASS integro+3 mutantes"))
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
