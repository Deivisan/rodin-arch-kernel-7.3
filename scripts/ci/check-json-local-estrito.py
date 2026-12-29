#!/usr/bin/env python3
"""Validacao LOCAL estrita de JSON de entrada (NAO-FLASHABLE, HW=0).

Contexto (metodologia anti-erro 7.3): 26 runs morreram por JSON
ilegivel ("unreadable") e o erro aparecia longe da causa. O
json.loads do Python e PERMISSIVO alem do JSON estrito (RFC 8259):
aceita NaN/Infinity/-Infinity e surrogate solto \\ud800, que
parser estrito (jq, serde_json, encoding/json) rejeita -- o arquivo
"valido local" quebrava no consumidor. Medido: esses 4 mutantes
passavam verdes num checker so-com-json.loads. Esta guarda roda
local/cedo e reprova nomeando arquivo:linha:

  1. ilegivel de verdade: ausente, diretorio sem .json, zero alvo,
     vazio, BOM UTF-8/16/32, byte NUL, UTF-8 invalido (linha+col);
  2. constante nao-JSON: NaN, Infinity, -Infinity fora de string
     (parse_constant do loads, nao regex solta: "NaN" como valor
     string continua valido);
  3. surrogate solto \\uD800-\\uDFFF sem par (loads mantem o
     codepoint orfao na str; par valido vira 1 char astral);
  4. sintaxe invalida e chave duplicada (object_pairs_hook).

Complementar ao check-json-entrada (campos obrigatorios de
baseline): na integracao, fundir os dois num checker so e apagar
o outro -- dois checkers de JSON permanentes e drift. Escopo sem
args: *.json sob data/ e scripts/ (lab/ fora: fixture de mutante
intencionalmente invalida). Com args: arquivos/diretorios dados.
So stdlib.

Uso: python3 scripts/ci/check-json-local-estrito.py [PATH...]
"""
import json
import pathlib
import re
import sys

ESCOPO = ("data", "scripts")
BOMS = ((b"\xef\xbb\xbf", "UTF-8"), (b"\xff\xfe\x00\x00", "UTF-32LE"),
        (b"\x00\x00\xfe\xff", "UTF-32BE"), (b"\xff\xfe", "UTF-16LE"),
        (b"\xfe\xff", "UTF-16BE"))


def _linha_de(texto, pos):
    return texto.count("\n", 0, pos) + 1


def _linha_token(texto, token):
    """Linha da 1a ocorrencia de `token` fora de string (1 se nao achar)."""
    sem_strings = re.sub(r'"(?:\\.|[^"\\])*"',
                         lambda m: " " * len(m.group()), texto)
    i = sem_strings.find(token)
    return _linha_de(texto, i) if i >= 0 else 1


def _surrogates(dado):
    """Codepoints orfaos D800-DFFF em chaves/valores ja parseados."""
    achados = []
    pilha = [dado]
    while pilha:
        item = pilha.pop()
        if isinstance(item, str):
            achados += [c for c in item if "\ud800" <= c <= "\udfff"]
        elif isinstance(item, dict):
            pilha += list(item) + list(item.values())
        elif isinstance(item, list):
            pilha += item
    return achados


def confere_bytes(nome, raw):
    """Erros de um JSON em bytes ('arquivo:linha: motivo'); [] = ok."""
    if not raw.strip():
        return [f"{nome}:1: JSON vazio/ilegivel (sem conteudo)"]
    for bom, cod in BOMS:
        if raw.startswith(bom):
            return [f"{nome}:1: BOM {cod} -- JSON de entrada e "
                    f"UTF-8 sem BOM (parser estrito rejeita)"]
    if b"\x00" in raw:
        return [f"{nome}:{_linha_de(raw.decode('utf-8', 'replace'), raw.index(0))}: "
                f"byte NUL (UTF-16/32 ou binario disfarcado de .json)"]
    try:
        texto = raw.decode("utf-8")
    except UnicodeDecodeError as e:
        antes = raw[:e.start].decode("utf-8", "replace")
        return [f"{nome}:{_linha_de(antes, len(antes))}: UTF-8 invalido "
                f"no byte {e.start} ({e.reason})"]
    duplicadas = []

    def pares(itens):
        vistas = set()
        for chave, _ in itens:
            if chave in vistas:
                duplicadas.append(chave)
            vistas.add(chave)
        return dict(itens)

    def constante(c):
        raise ValueError(c)

    try:
        dado = json.loads(texto, object_pairs_hook=pares,
                          parse_constant=constante)
    except ValueError as e:  # constante nao-JSON ou JSONDecodeError
        if isinstance(e, json.JSONDecodeError):
            return [f"{nome}:{e.lineno}:{e.colno}: JSON invalido: {e.msg}"]
        return [f"{nome}:{_linha_token(texto, str(e))}: constante "
                f"nao-JSON {e} (json.loads aceita, parser estrito nao)"]
    erros = []
    for chave in duplicadas:
        linha = _linha_token(texto, json.dumps(chave))
        erros.append(f"{nome}:{linha}: chave duplicada {chave!r} "
                     f"(loads ficaria com a ultima, escondendo a 1a)")
    for c in _surrogates(dado):
        erros.append(f"{nome}:1: surrogate solto U+{ord(c):04X} sem par "
                     f"(parser estrito rejeita)")
    return erros


def _arquivos(args, raiz):
    """(caminhos, erros) -- sem args: escopo data/ + scripts/."""
    if args:
        caminhos, erros = [], []
        for a in args:
            p = pathlib.Path(a)
            if p.is_dir():
                achados = sorted(p.rglob("*.json"))
                if not achados:
                    erros.append(f"{a}:1: diretorio sem nenhum .json")
                caminhos += achados
            elif p.is_file():
                caminhos.append(p)
            else:
                erros.append(f"{a}:1: arquivo ausente/ilegivel")
        return caminhos, erros
    caminhos = []
    for sub in ESCOPO:
        caminhos += sorted((raiz / sub).rglob("*.json"))
    return caminhos, []


def main(argv):
    raiz = pathlib.Path(__file__).resolve().parents[2]
    caminhos, erros = _arquivos(argv[1:], raiz)
    if not caminhos and not erros:
        erros.append("check-json-local-estrito:1: nenhum JSON no "
                     "escopo (data/ + scripts/) -- guarda sem alvo")
    for p in caminhos:
        try:
            raw = p.read_bytes()
        except OSError as e:
            erros.append(f"{p}:1: ilegivel: {e}")
            continue
        try:
            nome = str(p.resolve().relative_to(raiz))
        except ValueError:
            nome = str(p)
        erros += confere_bytes(nome, raw)
    for e in erros:
        print(f"FAIL: {e}", file=sys.stderr)
    if erros:
        return 1
    print(f"OK: {len(caminhos)} JSON(s) estritos validos (sem BOM/NUL/"
          f"NaN/Infinity/surrogate solto/duplicada)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
