#!/usr/bin/env python3
"""Mutantes da guarda de higiene: limpo PASS, cada sujeira FAIL.

Importa confere() direto (sem tempfile/subprocess): roda igual na
VM read-only e no CI. O CLI e exercitado no ci-guardas na arvore real.
"""
import importlib.util
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "check_higiene_repo", RAIZ / "scripts/ci/check-higiene-repo.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

LIMPO = [
    ".gitignore", "README.md", "AGENTS.md",
    "docs/assets/banner-rodin-73.png",
    "docs/assets/bringup-mt6899.png",
    "docs/assets/status-port-20261229/conceito-energia.jpg",
    "docs/assets/status-port-20261229/conceito-rodin.jpg",
    "docs/assets/status-port-20261229/rodin-real-20261226.png",
    "docs/assets/status-port-20261229/rodin-real-20261229.png",
    "arch/arm64/configs/rodin_defconfig",
    "lab/swarm/w1-73-qemu/fixtures/good.log",
    "patches/rodin/SHA256SUMS", "scripts/manifesto-sha256.txt",
]
GITIGNORE = "\n".join([
    ".kernel-out/", "out/", "*.dtb", "*.dtbo", "*.pre.dts",
    "__pycache__/", "*.pyc", "*.o", "*.ko", "*.img", "*.cpio.gz",
    ".env", "*.pem", "*.key", "*.rej", "*.orig", ".DS_Store", "",
])
VELHO = "out/\n*.dtb\n*.pre.dts\n__pycache__/\n*.pyc\n"


def main():
    casos = [
        ("limpo", LIMPO, GITIGNORE, 0),
        ("pyc trackeado", LIMPO + ["tests/__pycache__/x.pyc"], GITIGNORE, 1),
        ("kernel-out Image", LIMPO + [".kernel-out/arch/arm64/boot/Image"], GITIGNORE, 1),
        ("objeto .o", LIMPO + ["drivers/x.o"], GITIGNORE, 1),
        ("modulo .ko", LIMPO + ["drivers/x.ko"], GITIGNORE, 1),
        ("initramfs", LIMPO + ["initramfs-min.cpio.gz"], GITIGNORE, 1),
        ("env publico", LIMPO + [".env"], GITIGNORE, 1),
        ("chave pem", LIMPO + ["chave.pem"], GITIGNORE, 1),
        ("rej de patch", LIMPO + ["drivers/x.c.rej"], GITIGNORE, 1),
        ("binario novo", LIMPO + ["docs/assets/novo.png"], GITIGNORE, 1),
        ("allowlist obsoleta", [c for c in LIMPO if "bringup" not in c], GITIGNORE, 1),
        ("gitignore sem .kernel-out", LIMPO, GITIGNORE.replace(".kernel-out/\n", ""), 1),
        ("gitignore antigo 5 linhas", LIMPO, VELHO, 1),
        ("lista vazia", [], GITIGNORE, 1),
        ("duplicado", LIMPO + ["README.md"], GITIGNORE, 1),
        ("colisao caixa", LIMPO + ["readme.md"], GITIGNORE, 1),
    ]
    falhas = 0
    for nome, caminhos, gi, esperado in casos:
        erros = mod.confere(caminhos, gi, raiz=None)
        ok = (not erros) == (esperado == 0)
        print(f"{'PASS' if ok else 'FAIL'} mutante {nome}: "
              f"erros={len(erros)} esperado={'0' if esperado == 0 else '>0'}")
        if not ok:
            falhas += 1
            print(erros, file=sys.stderr)
    if falhas:
        print(f"FAIL: {falhas} mutante(s) escaparam", file=sys.stderr)
        return 1
    print(f"higiene mutantes OK: {len(casos)} casos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
