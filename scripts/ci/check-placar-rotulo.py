#!/usr/bin/env python3
"""Guarda de rotulo de placar (NAO-FLASHABLE, HW=0) -- fail-closed.

Contexto (reauditoria 0650): tres placares vivos conviviam na main --
pin e estrito como constantes, um numero imposto sem rotulo de
refutado e outro so como refutado. Numero de placar sem rotulo
honesto vira "% oficial" por leitura; esta guarda reprova isso.

Varre os arquivos de texto dados (args; diretorio = recursivo nas
extensoes de texto abaixo) e reprova toda ocorrencia de placar sem
rotulo honesto no contexto (linha anterior + linha + linha seguinte,
rotulo a ate 80 caracteres da ocorrencia, valendo so para a
ocorrencia mais proxima -- um rotulo nao cobre dois numeros):

  placar  = N/190 (0<=N<=190) | percentual decimal (NN,NN% / NN.NN%)
            | percentual inteiro em linha com palavra de placar
              (placar|offline|auditad|provad|celula)
  rotulo  = refutado/a | stale | nao ratificado (169/88,95: teto
            defensavel e 166/87,37) | nao-oficial (com/sem acento, com
            hifen ou espaco) | @<sha 7-40 hex> | pin | estrito |
            HW=0 | a propria ocorrencia 0/190 (hardware)

Allowlist explicita e minima: vazia por padrao. --allow ARQUIVO com
linhas "<caminho>\\t<substring exata da linha>"; entrada malformada,
duplicada ou nao usada (ratchet) = FAIL. Sem fail-open: zero
arquivos, arquivo ausente/ilegivel, decode utf-8 invalido, diretorio
vazio ou sem texto = FAIL (exit 1). So stdlib.

Uso: python3 scripts/ci/check-placar-rotulo.py [--allow F] PATH...
"""
import argparse
import pathlib
import re
import sys

EXT_TEXTO = {".md", ".py", ".txt", ".yml", ".yaml", ".sh", ".toml",
             ".json", ".csv", ".rst", ".cfg", ".dts", ".dtsi", ".tsv"}
JANELA = 80  # caracteres maximos entre rotulo e ocorrencia

RE_FRACAO = re.compile(r"\b(\d{1,3})\s*/\s*190\b")
RE_PCT_DEC = re.compile(r"\b\d{1,3}[.,]\d{1,2}\s*%")
RE_PCT_INT = re.compile(r"\b\d{1,3}\s*%")
RE_PALAVRA_PLACAR = re.compile(
    r"placar|offline|auditad|provad|c[ée]lula", re.I)
RE_ROTULO = re.compile(
    r"refutad[oa]|\bstale\b|n[ãa]o\s+(?:foi\s+)?ratificad[oa]"
    r"|n[ãa]o[-\s]oficial|@[0-9a-f]{7,40}\b"
    r"|\bpin(?:ned)?\b|\bestrito\b|HW\s*=\s*0\b", re.I)


def ocorrencias(linha):
    """(inicio, fim, texto, auto_rotulado) de placar numa linha."""
    achados = []
    for m in RE_FRACAO.finditer(linha):
        if int(m.group(1)) <= 190:
            achados.append((m.start(), m.end(), m.group(0),
                            int(m.group(1)) == 0))
    for m in RE_PCT_DEC.finditer(linha):
        achados.append((m.start(), m.end(), m.group(0), False))
    if RE_PALAVRA_PLACAR.search(linha) and not RE_PCT_DEC.search(linha):
        for m in RE_PCT_INT.finditer(linha):
            achados.append((m.start(), m.end(), m.group(0), False))
    return sorted(achados)


def confere_texto(caminho, texto, allow):
    """Erros de um arquivo; marca entradas de allow usadas."""
    erros = []
    linhas = texto.splitlines()
    for i, linha in enumerate(linhas):
        occ = ocorrencias(linha)
        if not occ:
            continue
        # Contexto: linha anterior + atual + seguinte, com offsets
        # da linha atual dentro do contexto concatenado.
        antes = linhas[i - 1] + "\n" if i > 0 else ""
        depois = "\n" + linhas[i + 1] if i + 1 < len(linhas) else ""
        contexto = antes + linha + depois
        base = len(antes)
        rotulos = [(m.start(), m.end()) for m in RE_ROTULO.finditer(contexto)]
        # Cada rotulo cobre so a ocorrencia mais proxima (<=JANELA).
        cobertas = set()
        for r_ini, r_fim in rotulos:
            melhor, melhor_dist = None, JANELA + 1
            for j, (o_ini, o_fim, _t, _a) in enumerate(occ):
                o_ini, o_fim = o_ini + base, o_fim + base
                dist = max(r_ini - o_fim, o_ini - r_fim, 0)
                if dist < melhor_dist:
                    melhor, melhor_dist = j, dist
            if melhor is not None and melhor_dist <= JANELA:
                cobertas.add(melhor)
        for j, (_ini, _fim, trecho, auto) in enumerate(occ):
            if auto or j in cobertas:
                continue
            chave = (caminho, linha.strip())
            if chave in allow:
                allow[chave] = True
                continue
            erros.append(
                f"{caminho}:{i + 1}: placar sem rotulo honesto: "
                f"{trecho!r} em {linha.strip()!r}")
    return erros


def expande(paths):
    """Paths -> lista de arquivos; qualquer problema = erro."""
    arquivos, erros = [], []
    for bruto in paths:
        p = pathlib.Path(bruto)
        if p.is_dir():
            achados = sorted(
                str(f) for f in p.rglob("*")
                if f.is_file() and f.suffix.lower() in EXT_TEXTO)
            if not achados:
                erros.append(f"diretorio sem arquivo de texto: {bruto}")
            arquivos.extend(achados)
        elif p.is_file():
            arquivos.append(bruto)
        else:
            erros.append(f"arquivo ausente ou nao-regular: {bruto}")
    if not arquivos and not erros:
        erros.append("zero arquivos dados: nada conferido")
    if len(arquivos) != len(set(arquivos)):
        erros.append("caminho duplicado nos args")
    return arquivos, erros


def le_allow(caminho):
    """Allowlist -> {(caminho, linha): usada}; erro = ValueError."""
    allow = {}
    if caminho is None:
        return allow
    texto = pathlib.Path(caminho).read_text(encoding="utf-8")  # pode falhar
    for n, linha in enumerate(texto.splitlines(), 1):
        if not linha.strip() or linha.lstrip().startswith("#"):
            continue
        partes = linha.split("\t")
        if len(partes) != 2 or not all(p.strip() for p in partes):
            raise ValueError(f"allowlist:{n}: formato '<caminho>\\t<linha>'")
        chave = (partes[0].strip(), partes[1].strip())
        if chave in allow:
            raise ValueError(f"allowlist:{n}: entrada duplicada {chave}")
        allow[chave] = False
    if not allow:
        raise ValueError("allowlist dada mas vazia")
    return allow


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--allow", metavar="F", help="allowlist minima (TSV)")
    ap.add_argument("paths", nargs="*", help="arquivos/diretorios de texto")
    args = ap.parse_args(argv)

    try:
        allow = le_allow(args.allow)
    except (OSError, UnicodeDecodeError, ValueError) as e:
        print(f"FAIL allowlist ilegivel/invalida: {e}")
        return 1

    arquivos, erros = expande(args.paths)
    for caminho in arquivos:
        try:
            texto = pathlib.Path(caminho).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as e:
            erros.append(f"arquivo ilegivel (fail-closed): {caminho}: {e}")
            continue
        erros.extend(confere_texto(caminho, texto, allow))
    for (caminho, linha), usada in sorted(allow.items()):
        if not usada:
            erros.append(f"allowlist obsoleta (remover): {caminho}\t{linha}")

    if erros:
        for e in erros:
            print(f"FAIL {e}")
        return 1
    print(f"OK placar-rotulo: {len(arquivos)} arquivo(s), "
          f"{len(allow)} allowlist usada(s), HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
