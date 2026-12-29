#!/usr/bin/env python3
"""Fixture do check-rodin-base-stale (metodologia2 lane5).

Roda o checker de verdade via subprocess, tudo inline
(--fixture-json/--patch-texto, sem arquivo temporario): cadeia
linear c0..c40 (main=c40), agora fixo. Mutantes stale TEM que
reprovar nomeando o numero; fronteira 30 commits/48h passa.
NAO-FLASHABLE, HW=0.
"""
import json
import subprocess
import sys
from pathlib import Path

CHECKER = Path(__file__).with_name("check-rodin-base-stale.py")
AGORA = "2026-12-29T12:00:00Z"


def sha(i):
    # prefixo unico: sha curto (caso 13) resolve sem ambiguidade
    return f"{i:04x}" + "0" * 36


def grafo(datas=None):
    """c0..c40 linear; datas[i] sobrescreve a data de ci.
    Padrao: ci em 2026-12-29T10:00Z (idade 2h no agora fixo)."""
    datas = datas or {}
    commits = [{"sha": "f" * 40, "data": "2026-12-29T10:00:00Z",
                "pais": []}]  # divergente: fora da cadeia da main
    for i in range(41):
        commits.append({
            "sha": sha(i),
            "data": datas.get(i, "2026-12-29T10:00:00Z"),
            "pais": [sha(i - 1)] if i else [],
        })
    return json.dumps({"main": sha(40), "commits": commits})


def patch(base):
    return (f"Subject: [PATCH] exemplo\n\nRodin-Base: {base}\n"
            "---\ndiff --git a/x b/x\n--- a/x\n+++ b/x\n"
            "@@ -1 +1 @@\n-a\n+b\n")


def rodar(textos, fixture=None):
    cmd = [sys.executable, str(CHECKER), "--agora", AGORA,
           "--fixture-json", fixture or grafo()]
    for t in textos:
        cmd += ["--patch-texto", t]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


# (nome, textos, fixture, rc esperado, trecho esperado)
CASOS = [
    ("1 fresco atraso=5 idade=2h PASS",
     [patch(sha(35))], None, 0, "PASS 1/1"),
    ("2 fronteira atraso=30 idade=48h PASS",
     [patch(sha(10))],
     grafo({10: "2026-12-27T12:00:00Z"}), 0, "atraso=30/30"),
    ("3 MUTANTE stale atraso=31 FAIL nomeia numero",
     [patch(sha(9))], None, 1, "STALE atraso=31"),
    ("4 MUTANTE stale idade=49h FAIL nomeia numero",
     [patch(sha(39))],
     grafo({39: "2026-12-27T11:00:00Z"}), 1, "STALE idade=49.0h"),
    ("5 sem trailer FAIL",
     ["Subject: x\n---\ndiff --git a/x b/x\n"], None, 1,
     "sem trailer Rodin-Base"),
    ("6 trailer malformado FAIL",
     [patch("main")], None, 1, "trailer malformado"),
    ("7 trailer so dentro do diff nao conta FAIL",
     ["Subject: x\n---\ndiff --git a/x b/x\n+++ b/x\n"
      f"+Rodin-Base: {sha(40)}\n"], None, 1, "sem trailer"),
    ("8 base divergente nao-ancestral FAIL",
     [patch("f" * 40)], None, 1, "nao e ancestral"),
    ("9 sequencial regressao de base FAIL",
     [patch(sha(35)), patch(sha(30))], None, 1,
     "ordem sequencial"),
    ("10 sequencial avancando c30->c35 PASS",
     [patch(sha(30)), patch(sha(35))], None, 0, "RESULT PASS 2/2"),
    ("11 trailer duplicado conflitante FAIL",
     [f"Subject: x\n\nRodin-Base: {sha(35)}\n"
      f"Rodin-Base: {sha(36)}\n---\ndiff --git a/x b/x\n"],
     None, 1, "2 trailers Rodin-Base"),
    ("12 base inexistente FAIL",
     [patch("e" * 40)], None, 1, "nao resolve"),
    ("13 sha curto resolve PASS",
     [patch(sha(35)[:12])], None, 0, "PASS 1/1"),
]


def main():
    falhas = 0
    for nome, textos, fixture, rc_esperado, trecho in CASOS:
        rc, saida = rodar(textos, fixture)
        ok = rc == rc_esperado and trecho in saida
        print(f"{'ok  ' if ok else 'FAIL'} {nome} "
              f"(rc={rc}, esperado {rc_esperado})")
        if not ok:
            falhas += 1
            print(f"     saida: {saida.strip()}")
    if falhas:
        print(f"FAIL: {falhas}/{len(CASOS)} cenarios")
        return 1
    print(f"PASS: {len(CASOS)}/{len(CASOS)} cenarios "
          "(mutantes stale 31 commits e 49h reprovados)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
