#!/usr/bin/env python3
"""Guarda fail-closed contra artefato/binario trackeado (caca5 lane08).

Censo do HEAD b280ba1 (git/trees recursive): 12442 blobs, 0 symlink
(120000), 0 gitlink (160000), executaveis so .py/.sh, maior arquivo
547370 B, nenhum .dtb/.ko/.img/.bin nem nome de credencial. Ou seja:
hoje limpo, mas nada impedia o proximo commit de trackear um .dtb,
um .ko, um symlink p/ fora do repo, um binario executavel renomeado
ou um arquivo gigante / com nome de chave. O checker de higiene
(.pyc, caca1) nao cobre modo/tamanho/magic do indice.

Esta guarda olha SO metadado do indice (modo, path, tamanho) + os
primeiros 8 bytes (magic) + alvo de symlink. Nunca le nem imprime
conteudo de arquivo com nome de credencial: so o path aparece.

Fail-closed: erro de git, entrada ilegivel, arquivo ausente no
worktree, stage != 0 (conflito) ou modo desconhecido => exit 1.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from typing import NamedTuple

LIMITE_BYTES = 1_048_576  # 1 MiB; maior arquivo atual: 547370 B (.webp)

# path exato -> teto de bytes. Vazio no HEAD b280ba1. Allowlist so
# relaxa TAMANHO; nunca extensao, magic, modo ou nome de credencial.
ALLOWLIST_TAMANHO: dict[str, int] = {}

EXT_PROIBIDAS = {
    ".dtb", ".dtbo", ".ko", ".img", ".bin", ".elf", ".o", ".a",
    ".so", ".dylib", ".dll", ".exe", ".fw", ".mbn", ".apk", ".iso",
    ".gz", ".xz", ".zst", ".zip", ".tar", ".7z",
}
BASENAME_PROIBIDOS = {"vmlinux", "image", "bzimage", "zimage"}
EXT_EXEC_OK = {".sh", ".py", ".pl", ".rb", ".bash", ".zsh"}

# Executavel sem extensao so nestes paths exatos E com shebang:
# hook do git exige nome exato (pre-push, sem .sh) p/ o
# core.hooksPath=.githooks funcionar. Allowlist relaxa so a
# extensao; magic/tamanho/credencial seguem valendo, e sem
# shebang reprova (binario renomeado nao passa por aqui).
EXEC_SEM_EXT_OK = {".githooks/pre-push"}

# Magic de binario mesmo renomeado p/ .txt/.sh (primeiros bytes).
MAGICS = (
    (b"\x7fELF", "ELF"),
    (b"\xd0\x0d\xfe\xed", "DTB"),
    (b"\x1f\x8b", "gzip"),
    (b"PK\x03\x04", "zip"),
    (b"\xfd7zXZ\x00", "xz"),
    (b"\x28\xb5\x2f\xfd", "zstd"),
)

# Nome de credencial: padrao estreito de basename (substring solta
# daria falso positivo nas fixtures *token*/*secret* existentes).
RE_CREDENCIAL = re.compile(
    r"(?i)^(?:"
    r"\.env(?:\.(?!example$|sample$|template$)[^.]+)?"
    r"|\.netrc"
    r"|id_(?:rsa|dsa|ecdsa|ed25519)(?!\.pub$)"
    r"|credentials?(?:\..*)?"
    r"|secrets?(?:\..*)?"
    r"|.*\.(?:pem|key|p12|pfx|keystore|jks|kdbx)"
    r")$"
)


class Entrada(NamedTuple):
    modo: str            # 100644 / 100755 / 120000 / 160000 / outro
    path: str            # relativo a raiz do repo
    tamanho: int = 0
    head: bytes = b""    # primeiros bytes (arquivo regular)
    alvo_symlink: str | None = None


def violacoes(entradas: list[Entrada]) -> list[str]:
    erros: list[str] = []
    for e in entradas:
        p = e.path
        base = os.path.basename(p)
        ext = os.path.splitext(base)[1].lower()

        if os.path.isabs(p) or p.split("/")[0] == "..":
            erros.append(f"{p}: path fora da raiz do repo")
            continue
        if RE_CREDENCIAL.match(base):
            erros.append(f"{p}: nome de credencial trackeado (conteudo nao lido)")
        if ext in EXT_PROIBIDAS or base.lower() in BASENAME_PROIBIDOS:
            erros.append(f"{p}: artefato binario trackeado ({ext or base})")

        if e.modo == "120000":
            alvo = e.alvo_symlink
            if not alvo:
                erros.append(f"{p}: symlink sem alvo legivel (fail-closed)")
            elif os.path.isabs(alvo):
                erros.append(f"{p}: symlink absoluto p/ fora do repo")
            else:
                resolvido = os.path.normpath(
                    os.path.join(os.path.dirname(p), alvo))
                if resolvido == ".." or resolvido.startswith("../"):
                    erros.append(f"{p}: symlink escapa da raiz do repo")
        elif e.modo in ("100644", "100755"):
            if e.modo == "100755" and ext not in EXT_EXEC_OK:
                if p not in EXEC_SEM_EXT_OK:
                    erros.append(f"{p}: executavel trackeado nao-script ({ext or 'sem ext'})")
                elif not e.head.startswith(b"#!"):
                    erros.append(f"{p}: hook executavel sem shebang (fail-closed)")
            for magic, nome in MAGICS:
                if e.head.startswith(magic):
                    erros.append(f"{p}: conteudo binario {nome} trackeado")
                    break
            teto = ALLOWLIST_TAMANHO.get(p, LIMITE_BYTES)
            if e.tamanho > teto:
                erros.append(f"{p}: {e.tamanho} B acima do limite {teto} B")
        else:
            # 160000 gitlink/submodulo ou qualquer modo inesperado.
            erros.append(f"{p}: modo trackeado nao permitido {e.modo}")
    return erros


def coletar(raiz: str) -> list[Entrada]:
    out = subprocess.run(
        ["git", "-C", raiz, "ls-files", "--stage", "-z"],
        capture_output=True, check=True).stdout
    entradas: list[Entrada] = []
    for item in out.split(b"\0"):
        if not item:
            continue
        meta, _, path_b = item.partition(b"\t")
        modo, _sha, stage = meta.decode().split()
        path = path_b.decode()
        if stage != "0":
            raise RuntimeError(f"{path}: stage {stage} (conflito) - fail-closed")
        full = os.path.join(raiz, path)
        st = os.lstat(full)  # ausente => excecao => fail-closed no main
        if modo == "120000":
            entradas.append(Entrada(modo, path, alvo_symlink=os.readlink(full)))
        elif modo in ("100644", "100755"):
            with open(full, "rb") as fh:
                head = fh.read(8)
            entradas.append(Entrada(modo, path, tamanho=st.st_size, head=head))
        else:
            entradas.append(Entrada(modo, path, tamanho=st.st_size))
    return entradas


def main() -> int:
    try:
        raiz = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, check=True).stdout.strip()
        if not raiz:
            raise RuntimeError("raiz do repo vazia")
        entradas = coletar(raiz)
    except Exception as exc:  # fail-closed: sem censo, sem PASS
        print(f"FAIL artefatos-trackeados: coleta impossivel: {exc}")
        return 1
    if not entradas:
        print("FAIL artefatos-trackeados: indice vazio (fail-closed)")
        return 1
    erros = violacoes(entradas)
    for erro in erros:
        print(f"FAIL {erro}")
    if erros:
        print(f"FAIL artefatos-trackeados: {len(erros)} violacao(oes) "
              f"em {len(entradas)} entradas")
        return 1
    print(f"PASS artefatos-trackeados: {len(entradas)} entradas, "
          f"limite {LIMITE_BYTES} B")
    return 0


if __name__ == "__main__":
    sys.exit(main())
