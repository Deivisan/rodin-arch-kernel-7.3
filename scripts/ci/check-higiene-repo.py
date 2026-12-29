#!/usr/bin/env python3
"""Higiene do repo 7.3 (NAO-FLASHABLE, HW=0) -- fail-closed.

Fecha os buracos que a guarda antiga (so *.pyc/__pycache__ no
ci-guardas) nao cobria, medidos na main 094fde9 (12340 blobs):
  - .gitignore tinha 5 linhas/40 bytes: sem .kernel-out/ (saida real
    do ci-build), sem *.o/*.ko/*.img/*.dtbo/*.cpio.gz, sem .env/*.pem/
    *.key (repo publico), sem *.rej/*.orig/*~/.DS_Store.
  - binario novo entrava sem revisao: so os assets de
    docs/assets/ listados em ALLOW_BINARIO sao legitimos;
    qualquer outro binario = FAIL, e allowlist
    obsoleta (arquivo sumiu) = FAIL (ratchet, nao cresce em silencio).
  - manifesto duplicado identico em 2 lugares (patches/rodin/
    SHA256SUMS == scripts/manifesto-sha256.txt, 16527 B): se um
    mudar sem o outro = FAIL (drift), se um sumir = FAIL.
  - lista vazia, caminho duplicado ou colisao de caixa = FAIL
    (zero arquivo conferido nunca e PASS).

Uso:  python3 scripts/ci/check-higiene-repo.py [--raiz .]
      python3 scripts/ci/check-higiene-repo.py --lista F --gitignore F
"""
import argparse
import pathlib
import re
import subprocess
import sys

PROIBIDO = [
    (r"(^|/)__pycache__/", "bytecode"),
    (r"\.py[co]$", "bytecode"),
    (r"(^|/)\.kernel-out/", "saida de build ci-build"),
    (r"(^|/)out/", "saida de build"),
    (r"\.(o|ko|a|so|elf|img|dtbo|cpio\.gz)$", "artefato de build"),
    (r"(^|/)(vmlinux|Image|bzImage|System\.map|\.config)$", "artefato de build"),
    (r"(^|/)[^/]*\.env(\..*)?$", "segredo em repo publico"),
    (r"\.(pem|key|p12)$", "segredo em repo publico"),
    (r"\.(rej|orig|swp)$|~$", "resto de patch/editor"),
    (r"(^|/)\.DS_Store$", "resto de SO"),
    (r"(^|/)\.pytest_cache/", "cache de teste"),
]
BINARIO = re.compile(r"\.(webp|png|jpe?g|gif|zip|tar|tgz|gz|xz|zst|7z|bin|fw)$", re.I)
ALLOW_BINARIO = {
    "docs/assets/banner-rodin-73.png",
    "docs/assets/bringup-mt6899.png",
    "docs/assets/status-port-20261229/conceito-energia.jpg",
    "docs/assets/status-port-20261229/conceito-rodin.jpg",
    "docs/assets/status-port-20261229/rodin-real-20261226.png",
    "docs/assets/status-port-20261229/rodin-real-20261229.png",
}
GITIGNORE_OBRIGATORIO = [
    ".kernel-out/", "out/", "*.dtb", "*.dtbo", "*.pre.dts",
    "__pycache__/", "*.pyc", "*.o", "*.ko", "*.img", "*.cpio.gz",
    ".env", "*.pem", "*.key", "*.rej", "*.orig", ".DS_Store",
]
MANIFESTOS = ["patches/rodin/SHA256SUMS", "scripts/manifesto-sha256.txt"]


def confere(caminhos, gitignore_texto, raiz=None):
    erros = []
    if not caminhos:
        erros.append("lista vazia: zero arquivo conferido")
    vistos, caixa = set(), {}
    for c in caminhos:
        if c in vistos:
            erros.append(f"caminho duplicado na lista: {c}")
        vistos.add(c)
        if c.lower() in caixa and caixa[c.lower()] != c:
            erros.append(f"colisao de caixa: {caixa[c.lower()]} vs {c}")
        caixa[c.lower()] = c
        for padrao, motivo in PROIBIDO:
            if re.search(padrao, c, re.IGNORECASE):
                erros.append(f"trackeado indevido ({motivo}): {c}")
        if BINARIO.search(c) and c not in ALLOW_BINARIO:
            erros.append(f"binario fora da allowlist: {c}")
    for ok in sorted(ALLOW_BINARIO):
        if ok not in vistos:
            erros.append(f"allowlist obsoleta (sumiu, remover da lista): {ok}")
    linhas = {ln.strip() for ln in gitignore_texto.splitlines()}
    for padrao in GITIGNORE_OBRIGATORIO:
        if padrao not in linhas:
            erros.append(f".gitignore sem padrao obrigatorio: {padrao}")
    if raiz is not None:
        conteudos = []
        for m in MANIFESTOS:
            p = pathlib.Path(raiz) / m
            if not p.is_file():
                erros.append(f"manifesto duplicado sumiu: {m}")
            else:
                conteudos.append(p.read_bytes())
        if len(conteudos) == 2 and conteudos[0] != conteudos[1]:
            erros.append("manifesto duplicado divergiu: "
                         + " != ".join(MANIFESTOS))
    return erros


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raiz", default=".")
    ap.add_argument("--lista", help="arquivo com 1 caminho/linha (teste)")
    ap.add_argument("--gitignore", help="arquivo .gitignore (teste)")
    a = ap.parse_args()
    if a.lista:
        texto = sys.stdin.read() if a.lista == "-" else \
            pathlib.Path(a.lista).read_text()
        caminhos = [ln.strip() for ln in texto.splitlines() if ln.strip()]
        gi = pathlib.Path(a.gitignore).read_text() if a.gitignore else ""
        erros = confere(caminhos, gi, raiz=None)
    else:
        r = subprocess.run(["git", "-C", a.raiz, "ls-files", "-z"],
                           capture_output=True)
        if r.returncode != 0:
            print("FAIL: git ls-files rc != 0", file=sys.stderr)
            return 1
        caminhos = [c for c in r.stdout.decode().split("\0") if c]
        gi_p = pathlib.Path(a.raiz) / ".gitignore"
        if not gi_p.is_file():
            print("FAIL: .gitignore ausente", file=sys.stderr)
            return 1
        erros = confere(caminhos, gi_p.read_text(), raiz=a.raiz)
    if erros:
        for e in erros:
            print(f"FAIL higiene: {e}", file=sys.stderr)
        return 1
    print(f"higiene OK: {len(caminhos)} arquivos trackeados conferidos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
