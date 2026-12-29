#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Manifesto unico de pins do defconfig rodin 7.3. HW=0, NAO-FLASHABLE.

Contexto (metodologia anti-erro 29/12): pin de defconfig espalhado
(contagem/sha repetidos em checker, header e docs) foi ~12% das
falhas de CI -- cada regen quebrava N gates em N workflows, longe da
causa, e o conserto era cacar pin por pin. Este gate concentra o pin
num manifesto unico, data/rodin-defconfig-pins.json: 1 linha por
arquivo do universo (rodin_defconfig + seed-off.config +
rodin-73-*.config) com sha256 + contagens (simbolos/y/m/n/outros).

  --check (padrao): fail-closed. Manifesto ausente/ilegivel/schema
    errado, arquivo do universo ausente, arquivo novo fora do
    manifesto, sha256 ou qualquer contagem divergente = FAIL
    nomeando arquivo e campo, com a dica do --update. Flip que
    mantem TODAS as contagens (trocar y<->n entre 2 simbolos) so o
    sha256 pega -- por isso sha e contagem andam juntos: contagem
    explica o tamanho da mudanca, sha prova que nao houve troca
    silenciosa de mesmo tamanho.
  --update: regenera o manifesto do universo atual, deterministico
    (ordenado, 1 linha/arquivo, diff de review = 1 linha por arquivo
    mudado). Recusa universo vazio ou sem rodin_defconfig (nunca
    grava manifesto que apaga o pin). E o unico caminho de mudar
    pin: defconfig e manifesto no mesmo commit, diff visivel.

Nao substitui os gates semanticos (fonte-unica, baselines, censo):
eles provam coerencia entre espelhos; este prova que o conjunto
pinado e exatamente o revisado. Sem DEBT/allowlist.

Uso: check-rodin-defconfig-pins.py [--check|--update] [--root .]
     [--manifest data/rodin-defconfig-pins.json]
Exit: 0 PASS, 1 FAIL, 2 uso/IO.
"""
import argparse
import hashlib
import json
import pathlib
import re
import sys

SCHEMA = "rodin-defconfig-pins/v1"
CFG_DIR = "arch/arm64/configs"
MANIFEST = "data/rodin-defconfig-pins.json"
DEFCONFIG = CFG_DIR + "/rodin_defconfig"
CAMPOS = ("sha256", "bytes", "simbolos", "y", "m", "n", "outros")
SET = re.compile(r"^(CONFIG_[A-Za-z0-9_]+)=(.*)$")
UNSET = re.compile(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$")


def no_universo(nome):
    return nome in ("rodin_defconfig", "seed-off.config") or (
        nome.startswith("rodin-73-") and nome.endswith(".config"))


def medir(dados):
    """bytes -> pin {sha256,bytes,simbolos,y,m,n,outros} (puro)."""
    pin = {"sha256": hashlib.sha256(dados).hexdigest(),
           "bytes": len(dados), "simbolos": 0, "y": 0, "m": 0,
           "n": 0, "outros": 0}
    for linha in dados.decode("utf-8", "replace").splitlines():
        s, u = SET.match(linha), UNSET.match(linha)
        if s:
            pin["simbolos"] += 1
            valor = s.group(2)
            pin[valor if valor in ("y", "m", "n") else "outros"] += 1
        elif u:
            pin["simbolos"] += 1
            pin["n"] += 1
    return pin


def montar(arquivos):
    """{relpath: bytes} -> manifesto dict (puro, deterministico)."""
    pins = {rel: medir(arquivos[rel]) for rel in sorted(arquivos)}
    totais = {"arquivos": len(pins)}
    for campo in ("simbolos", "y", "m", "n", "outros"):
        totais[campo] = sum(p[campo] for p in pins.values())
    return {"schema": SCHEMA, "universo": CFG_DIR,
            "totais": totais, "arquivos": pins}


def serializar(manifesto):
    """1 linha por arquivo: diff de pin = 1 linha por arquivo mudado."""
    linhas = ["{",
              '  "schema": %s,' % json.dumps(manifesto["schema"]),
              '  "universo": %s,' % json.dumps(manifesto["universo"]),
              '  "totais": %s,' % json.dumps(manifesto["totais"],
                                              sort_keys=True),
              '  "arquivos": {']
    itens = sorted(manifesto["arquivos"].items())
    for i, (rel, pin) in enumerate(itens):
        virgula = "," if i < len(itens) - 1 else ""
        linhas.append("    %s: %s%s" % (
            json.dumps(rel),
            json.dumps({c: pin[c] for c in CAMPOS}), virgula))
    linhas += ["  }", "}"]
    return "\n".join(linhas) + "\n"


def auditar(arquivos, manifesto):
    """({relpath: bytes}, manifesto dict) -> [findings] (puro)."""
    f = []
    if not isinstance(manifesto, dict) \
            or manifesto.get("schema") != SCHEMA:
        return ["FAIL: manifesto schema != %s (regenere com --update)"
                % SCHEMA]
    pins = manifesto.get("arquivos")
    if not isinstance(pins, dict) or DEFCONFIG not in pins:
        return ["FAIL: manifesto sem %s (regenere com --update)"
                % DEFCONFIG]
    if DEFCONFIG not in arquivos:
        f.append("FAIL: %s ausente da arvore" % DEFCONFIG)
    for rel in sorted(set(pins) - set(arquivos)):
        f.append("FAIL: %s pinado no manifesto mas ausente da arvore"
                 % rel)
    for rel in sorted(set(arquivos) - set(pins)):
        f.append("FAIL: %s no universo sem pin no manifesto "
                 "(rode --update no mesmo commit)" % rel)
    for rel in sorted(set(arquivos) & set(pins)):
        esperado, medido = pins[rel], medir(arquivos[rel])
        if not isinstance(esperado, dict):
            f.append("FAIL: %s pin nao e objeto no manifesto" % rel)
            continue
        for campo in CAMPOS:
            if esperado.get(campo) != medido[campo]:
                f.append("FAIL: %s %s pin=%r medido=%r (se a mudanca "
                         "foi intencional, rode --update no mesmo "
                         "commit)" % (rel, campo, esperado.get(campo),
                                      medido[campo]))
    totais = montar(arquivos)["totais"] if arquivos else {}
    if manifesto.get("totais") != totais:
        f.append("FAIL: totais pin=%r medido=%r (rode --update)"
                 % (manifesto.get("totais"), totais))
    return f


def ler_universo(root):
    cfg = root / CFG_DIR
    if not cfg.is_dir():
        return None
    return {CFG_DIR + "/" + p.name: p.read_bytes()
            for p in sorted(cfg.iterdir())
            if p.is_file() and no_universo(p.name)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    grupo = ap.add_mutually_exclusive_group()
    grupo.add_argument("--check", action="store_true",
                       help="confere manifesto x arvore (padrao)")
    grupo.add_argument("--update", action="store_true",
                       help="regenera o manifesto do universo atual")
    ap.add_argument("--root", default=".")
    ap.add_argument("--manifest", default=MANIFEST)
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root)
    destino = root / args.manifest
    arquivos = ler_universo(root)
    if not arquivos or DEFCONFIG not in arquivos:
        print("FAIL: universo vazio ou sem %s em %s"
              % (DEFCONFIG, root), file=sys.stderr)
        return 1
    if args.update:
        texto = serializar(montar(arquivos))
        try:
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_text(texto, encoding="utf-8")
        except OSError as e:
            print("ERRO: nao gravei %s: %s" % (destino, e),
                  file=sys.stderr)
            return 2
        print("OK update: %s (%d arquivos pinados)"
              % (args.manifest, len(arquivos)))
        return 0
    try:
        manifesto = json.loads(destino.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print("FAIL: manifesto %s ausente/ilegivel: %s "
              "(rode --update)" % (args.manifest, e), file=sys.stderr)
        return 1
    findings = auditar(arquivos, manifesto)
    for linha in findings:
        print(linha, file=sys.stderr)
    if findings:
        return 1
    print("PASS defconfig-pins: %d arquivos, %d simbolos "
          "(y=%d m=%d n=%d outros=%d) == %s"
          % (len(arquivos), manifesto["totais"]["simbolos"],
             manifesto["totais"]["y"], manifesto["totais"]["m"],
             manifesto["totais"]["n"], manifesto["totais"]["outros"],
             args.manifest))
    return 0


if __name__ == "__main__":
    sys.exit(main())
