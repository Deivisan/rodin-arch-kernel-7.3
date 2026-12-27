#!/usr/bin/env python3
"""Regua unica de toque do placar offline (fail-closed, stdlib).

Reprova celula 'provada' cujo artefato OU cobertura
(DTB/defconfig/workflow/CI) foi tocado no delta sem prova verde no HEAD.
Duvida (campo/estado desconhecido, CSV malformado) tambem reprova.
Ver docs/regua-toque-unica.md. NAO-FLASHABLE, HW=0/190.
"""
import csv
import sys

COLUNAS = ["id", "artefato_tocado", "dtb_defconfig_workflow_tocado",
           "prova_verde_head", "estado"]
VERDADEIRO = {"sim", "s", "true", "1", "yes", "y"}
FALSO = {"nao", "não", "n", "false", "0", "no"}
ESTADOS = {"provada", "parcial", "suspensa", "nao", "não"}


def booleano(valor, campo, linha, erros):
    v = (valor or "").strip().lower()
    if v in VERDADEIRO:
        return True
    if v in FALSO:
        return False
    erros.append(f"linha {linha}: {campo} desconhecido {valor!r} (duvida=suspensa)")
    return None


def main(argv):
    if len(argv) != 2:
        print("uso: check_regua_toque.py <celulas.csv>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], newline="", encoding="utf-8") as fh:
            leitor = csv.DictReader(fh)
            if leitor.fieldnames is None or [c.strip() for c in leitor.fieldnames] != COLUNAS:
                print(f"FAIL: cabecalho deve ser {','.join(COLUNAS)}", file=sys.stderr)
                return 1
            linhas = list(leitor)
    except OSError as exc:
        print(f"FAIL: nao leu {argv[1]}: {exc}", file=sys.stderr)
        return 2
    erros, vistos = [], set()
    for i, linha in enumerate(linhas, start=2):
        cid = (linha["id"] or "").strip()
        if not cid:
            erros.append(f"linha {i}: id vazio")
            continue
        if cid in vistos:
            erros.append(f"linha {i}: id duplicado {cid!r}")
        vistos.add(cid)
        artefato = booleano(linha["artefato_tocado"], "artefato_tocado", i, erros)
        cobertura = booleano(linha["dtb_defconfig_workflow_tocado"],
                             "dtb_defconfig_workflow_tocado", i, erros)
        prova = booleano(linha["prova_verde_head"], "prova_verde_head", i, erros)
        estado = (linha["estado"] or "").strip().lower()
        if estado not in ESTADOS:
            erros.append(f"linha {i} ({cid}): estado desconhecido {estado!r}")
            continue
        if estado == "provada" and (artefato or cobertura) and prova is not True:
            tocado = "artefato" if artefato else "dtb/defconfig/workflow"
            erros.append(f"{cid}: provada com {tocado} tocado sem prova verde "
                         f"no HEAD -> suspensa/parcial")
    if erros:
        for erro in erros:
            print(f"FAIL: {erro}", file=sys.stderr)
        return 1
    print(f"PASS: {len(linhas)} celulas conformes a regua unica de toque")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
