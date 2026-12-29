#!/usr/bin/env python3
"""Mutantes da sanitizacao de patches: limpo PASS, cada sujeira FAIL.

Valores falsos montados por concatenacao p/ nenhum scanner externo
confundir este teste com segredo/IP real. O erro nunca pode conter
o valor casado (log de CI publico).
"""
import importlib.util
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "check_patches_sanitizados",
    RAIZ / "scripts/ci/check-patches-sanitizados.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

IP = ".".join(["192", "168", "7", "42"])
IP_TAIL = ".".join(["100", "99", "1", "2"])
TOKEN = "ghp_" + "A" * 36
LIMPO = ("From: Autor <autor@example.org>\n"
         "Signed-off-by: Autor <autor@example.org>\n"
         "+/* bind em 0.0.0.0, versao 7.3.11.999 nao e IP */\n"
         "+password = <redacted>\n")


def main():
    casos = [
        ("limpo", LIMPO, 0),
        ("ipv4 lan", f"+host {IP}\n", 1),
        ("ipv4 tailnet", f"+ssh user@{IP_TAIL}\n", 1),
        ("token github", f"+# {TOKEN}\n", 1),
        ("chave privada", "-----BEGIN " + "RSA PRIVATE KEY-----\n", 1),
        ("bearer", "+Authorization: Bearer " + "b" * 24 + "\n", 1),
        ("credencial url", "+https://user:" + "s3nha" + "@example.org/x\n", 1),
        ("home local", "+/home/" + "fulano" + "/projeto/x.c\n", 1),
        ("kv segredo", "+api_key = " + "z" * 20 + "\n", 1),
        ("ipv6 completo", "+" + ":".join(["fd7a"] + ["1"] * 7) + "\n", 1),
    ]
    falhas = 0
    for nome, texto, esperado in casos:
        erros = mod.confere_texto("patches/x.patch", texto)
        ok = (not erros) == (esperado == 0)
        vazou = any(v in e for e in erros for v in (IP, IP_TAIL, TOKEN))
        if vazou:
            ok = False
        print(f"{'PASS' if ok else 'FAIL'} mutante {nome}: "
              f"erros={len(erros)} vazou_valor={vazou}")
        if not ok:
            falhas += 1
    if falhas:
        print(f"FAIL: {falhas} mutante(s) escaparam", file=sys.stderr)
        return 1
    print(f"patches sanitizados mutantes OK: {len(casos)} casos")
    return 0


if __name__ == "__main__":
    sys.exit(main())
