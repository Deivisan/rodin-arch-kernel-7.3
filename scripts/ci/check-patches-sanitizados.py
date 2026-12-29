#!/usr/bin/env python3
"""Sanitizacao de conteudo dos patches (NAO-FLASHABLE, HW=0).

A guarda de higiene (check-higiene-repo.py) confere NOMES trackeados
(.env/*.pem/binario), mas nao o CONTEUDO: um patch gerado de uma
worktree local pode carregar IP da tailnet/LAN, caminho /home/<user>,
token colado num comentario ou credencial em URL e entrar na main
publica sem nenhum gate apitar. Medido na main dfaa67b: 143 arquivos
em patches/, zero IP/segredo (so e-mails de Signed-off-by, legitimos).

Fail-closed: zero arquivo conferido = FAIL; arquivo nao-UTF8 em
patches/ = FAIL (patch e texto); o relatorio imprime so
arquivo:linha:tipo, NUNCA o valor casado (o log do CI e publico,
imprimir o segredo vazaria o que a guarda veio barrar).

Uso: python3 scripts/ci/check-patches-sanitizados.py [--raiz .]
"""
import argparse
import pathlib
import re
import subprocess
import sys

# (tipo, regex) -- valores nunca impressos, so o tipo.
PADROES = [
    ("token-github", re.compile(
        r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}\b"
        r"|\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("token-aws", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("token-google", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    ("token-slack", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("token-api-generico", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{20,}\b")),
    ("chave-privada", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("bearer", re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._-]{16,}")),
    ("credencial-em-url", re.compile(r"https?://[^\s/@:]+:[^\s/@]+@")),
    ("caminho-home-local", re.compile(
        r"/(?:home|Users)/[A-Za-z0-9_.-]+/|[A-Za-z]:\\Users\\")),
    ("ipv6-completo", re.compile(
        r"\b(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}\b")),
]
# chave=valor com nome sensivel; placeholder obvio nao conta.
KV = re.compile(
    r"(?i)\b(?:password|passwd|secret|api[_-]?key|access[_-]?token"
    r"|auth[_-]?token|private[_-]?key)\b\s*[:=]\s*['\"]?([^\s'\"]+)")
PLACEHOLDER = re.compile(
    r"(?i)^(?:x+|\*+|<[^>]*>|\$\{[^}]*\}|\{\{[^}]*\}\}|none|null"
    r"|changeme|example|placeholder|redacted|todo)$")
IPV4 = re.compile(r"(?<![\d.])(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})"
                  r"(?![\d.])")
IPV4_OK = {"0.0.0.0"}  # wildcard em codigo, nao e endereco de host


def confere_texto(nome, texto):
    """Retorna lista de 'nome:linha:tipo' (sem o valor casado)."""
    erros = []
    for n, linha in enumerate(texto.splitlines(), 1):
        for tipo, rx in PADROES:
            if rx.search(linha):
                erros.append(f"{nome}:{n}:{tipo}")
        for m in IPV4.finditer(linha):
            if all(int(o) <= 255 for o in m.groups()) \
                    and m.group(0) not in IPV4_OK:
                erros.append(f"{nome}:{n}:ipv4")
                break
        m = KV.search(linha)
        if m and not PLACEHOLDER.match(m.group(1)):
            erros.append(f"{nome}:{n}:segredo-chave-valor")
    return erros


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raiz", default=".")
    a = ap.parse_args()
    r = subprocess.run(["git", "-C", a.raiz, "ls-files", "-z", "--",
                        "patches/"], capture_output=True)
    if r.returncode != 0:
        print("FAIL: git ls-files patches/ rc != 0", file=sys.stderr)
        return 1
    caminhos = [c for c in r.stdout.decode().split("\0") if c]
    if not caminhos:
        print("FAIL: zero arquivo em patches/ conferido", file=sys.stderr)
        return 1
    erros = []
    for c in caminhos:
        p = pathlib.Path(a.raiz) / c
        try:
            texto = p.read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            erros.append(f"{c}:0:nao-utf8-ou-ilegivel")
            continue
        erros.extend(confere_texto(c, texto))
    if erros:
        for e in erros:
            print(f"FAIL patch nao sanitizado: {e}", file=sys.stderr)
        return 1
    print(f"patches sanitizados OK: {len(caminhos)} arquivos, "
          "sem segredo/IP/caminho local")
    return 0


if __name__ == "__main__":
    sys.exit(main())
