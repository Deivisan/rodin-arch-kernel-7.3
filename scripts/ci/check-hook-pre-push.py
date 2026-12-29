#!/usr/bin/env python3
"""Cobra a cadeia hook local -> preflight -> orfaos (rodin 7.3).

O .githooks/pre-push ja executa scripts/ci/preflight.sh, que ja
executa scripts/ci/check-ci-orfaos.py local antes do push; mas
nenhum workflow cobrava o hook: apagar .githooks/pre-push, tirar
o +x, trocar a execucao por echo ou remover o passo de orfaos do
preflight passava verde no CI e o orfao so aparecia pos-push.
Este checker roda no ci-guardas e reprova qualquer elo quebrado:

1. hook existe, e executavel, shebang bash, executa preflight.sh
   em posicao de comando (echo/comentario nao conta), sem
   mascara (pipe-true / exit 0 incondicional antes) e bypass so
   explicito (PREFLIGHT_SKIP=1, default 0);
2. preflight.sh existe e executa check-ci-orfaos.py em posicao
   de comando, fora de branch morta, sem pipe-true;
3. ci-guardas.yml cobra o hook (test -x .githooks/pre-push),
   executa check-ci-orfaos.py e executa este checker (remover o
   passo do workflow reprova aqui e no ratchet de orfaos).

confere() e pura (textos + bit executavel) p/ teste mutante sem
tempfile; o CLI le a arvore real. NAO-FLASHABLE, HW=0.
"""
import argparse
import os
import re
import stat
import subprocess
import sys

HOOK = ".githooks/pre-push"
PREFLIGHT = "scripts/ci/preflight.sh"
ORFAOS = "scripts/ci/check-ci-orfaos.py"
GUARDAS = ".github/workflows/ci-guardas.yml"
SELF = "scripts/ci/check-hook-pre-push.py"


def vivo(texto):
    """Linhas vivas: sem comentario, sem branch morta if false."""
    texto = re.sub(r"\bif\s+(?:false|0)\s*;?\s*then\b.*?\bfi\b", "",
                   texto, flags=re.S)
    return [ln for ln in texto.splitlines()
            if ln.strip() and not ln.strip().startswith("#")]


def executa(linhas, alvo):
    """Alvo em posicao de comando (nao echo/printf/name:/test)."""
    pat = re.compile(
        r"^\s*(?:-\s+)?(?:run:\s*)?(?:exec\s+)?"
        r"(?:[A-Za-z_][A-Za-z0-9_]*=\"?\$\()?\"?"
        r"(?:timeout\s+\d+\s+)?(?:python3?|bash|sh)\s+"
        r"[\"']?(?:\$\{?[A-Za-z_]+\}?/)?" + re.escape(alvo) + r"\b")
    direto = re.compile(
        r"^\s*(?:exec\s+)?[\"']?(?:\$\{?[A-Za-z_]+\}?/)?"
        + re.escape(alvo) + r"[\"']?(?:\s|$)")
    for ln in linhas:
        if re.match(r"\s*(?:echo|printf|:|-?\s*name:)\b", ln):
            continue
        if pat.search(ln) or direto.search(ln):
            return ln
    return None


def confere(hook, hook_x, preflight, guardas):
    erros = []
    if hook is None:
        erros.append(f"{HOOK} ausente (hook local nao cobrado)")
    else:
        if not hook_x:
            erros.append(f"{HOOK} sem bit executavel (git ignora)")
        if not re.match(r"#!\s*(?:/bin/bash|/usr/bin/env bash)\b",
                        hook):
            erros.append(f"{HOOK} sem shebang bash")
        linhas = vivo(hook)
        ln = executa(linhas, PREFLIGHT)
        if ln is None:
            erros.append(f"{HOOK} nao executa {PREFLIGHT} "
                         "(mencao/echo nao conta)")
        else:
            if re.search(r"\|\|\s*(?:true|exit\s+0)\b", ln):
                erros.append(f"{HOOK} mascara falha do preflight: "
                             f"{ln.strip()}")
            antes = linhas[:linhas.index(ln)]
            no_skip = False
            for a in antes:
                if "PREFLIGHT_SKIP" in a and a.strip().startswith("if"):
                    no_skip = True
                elif a.strip() == "fi":
                    no_skip = False
                elif re.match(r"\s*exit\s+0\b", a) and not no_skip:
                    erros.append(f"{HOOK} exit 0 incondicional "
                                 "antes do preflight")
        for m in re.finditer(r"PREFLIGHT_SKIP:-(\d+)", hook):
            if m.group(1) != "0":
                erros.append(f"{HOOK} bypass por default "
                             f"(PREFLIGHT_SKIP:-{m.group(1)})")
    if preflight is None:
        erros.append(f"{PREFLIGHT} ausente")
    else:
        ln = executa(vivo(preflight), ORFAOS)
        if ln is None:
            erros.append(f"{PREFLIGHT} nao executa {ORFAOS} local "
                         "(orfao so apareceria pos-push)")
        elif re.search(r"\|\|\s*(?:true|exit\s+0)\b", ln):
            erros.append(f"{PREFLIGHT} mascara falha de orfaos: "
                         f"{ln.strip()}")
    if guardas is None:
        erros.append(f"{GUARDAS} ausente")
    else:
        linhas = vivo(guardas)
        if not any(re.search(r"\btest\s+-x\s+" + re.escape(HOOK)
                             + r"\b", ln) for ln in linhas):
            erros.append(f"{GUARDAS} nao cobra hook "
                         f"(sem test -x {HOOK})")
        if executa(linhas, ORFAOS) is None:
            erros.append(f"{GUARDAS} nao executa {ORFAOS}")
        if executa(linhas, SELF) is None:
            erros.append(f"{GUARDAS} nao executa {SELF} "
                         "(hook sem cobranca no CI)")
    return erros


def le(root, rel):
    p = os.path.join(root, rel)
    if not os.path.isfile(p):
        return None
    with open(p, encoding="utf-8", errors="strict") as f:
        return f.read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = ap.parse_args().root
    hook = le(root, HOOK)
    hook_x = bool(hook is not None and os.stat(
        os.path.join(root, HOOK)).st_mode & stat.S_IXUSR)
    try:
        erros = confere(hook, hook_x, le(root, PREFLIGHT),
                        le(root, GUARDAS))
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL hook-pre-push ilegivel (fail-closed): {exc}")
        return 1
    for rel in (HOOK, PREFLIGHT):
        p = os.path.join(root, rel)
        if os.path.isfile(p):
            rc = subprocess.run(["bash", "-n", p]).returncode
            if rc != 0:
                erros.append(f"bash -n falhou: {rel} rc={rc}")
    for e in erros:
        print(f"FAIL hook-pre-push: {e}", file=sys.stderr)
    if erros:
        return 1
    print("OK hook-pre-push: hook(+x)->preflight->check-ci-orfaos "
          "local e ci-guardas cobra hook+orfaos+checker")
    return 0


if __name__ == "__main__":
    sys.exit(main())
