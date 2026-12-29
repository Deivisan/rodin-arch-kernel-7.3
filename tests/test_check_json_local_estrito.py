#!/usr/bin/env python3
"""Mutantes da guarda estrita de JSON local: limpo PASS, sujeira FAIL.

Importa confere_bytes() direto (bytes em memoria, sem tempfile):
roda igual na VM e no CI. Foco nos mutantes que json.loads puro
ACEITA (NaN/Infinity/surrogate solto) -- eram o buraco medido.
"""
import importlib.util
import pathlib

RAIZ = pathlib.Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location(
    "check_json_local_estrito",
    RAIZ / "scripts/ci/check-json-local-estrito.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def main():
    casos = [
        # (nome, bytes, erros_esperados_minimo)
        ("valido", b'{"a": 1, "b": [1, 2]}', 0),
        ("NaN em string e valido", b'{"a": "NaN Infinity"}', 0),
        ("par surrogate valido", b'{"a": "\\ud83d\\ude00"}', 0),
        ("escape literal nao e surrogate", b'{"a": "\\\\ud800"}', 0),
        ("NaN", b'{"a": NaN}', 1),
        ("Infinity", b'{"a": Infinity}', 1),
        ("-Infinity", b'{"a": -Infinity}', 1),
        ("surrogate solto alto", b'{"a": "\\ud800"}', 1),
        ("surrogate solto baixo", b'{"a": "\\udc00"}', 1),
        ("surrogate solto em chave", b'{"\\ud800": 1}', 1),
        ("BOM utf-8", b'\xef\xbb\xbf{"a": 1}', 1),
        ("BOM utf-16le", b'\xff\xfe{\x00}\x00', 1),
        ("NUL no meio", b'{"a": 1}\x00', 1),
        ("utf-8 invalido", b'{"a": "\xff"}', 1),
        ("vazio", b'  \n', 1),
        ("sintaxe", b'{"a": }', 1),
        ("virgula final", b'{"a": 1,}', 1),
        ("duplicada", b'{"a": 1, "a": 2}', 1),
        ("duplicada escape equivalente", b'{"a": 1, "\\u0061": 2}', 1),
        ("duplicada aninhada", b'{"x": {"k": 1, "k": 2}}', 1),
        ("mesma chave objetos distintos ok",
         b'{"a": {"k": 1}, "b": {"k": 2}}', 0),
    ]
    falhas = 0
    for nome, raw, esperado in casos:
        erros = mod.confere_bytes("x.json", raw)
        ok = (len(erros) >= esperado) if esperado else (not erros)
        ok = ok and all(e.startswith("x.json:") for e in erros)
        print(f"{'PASS' if ok else 'FAIL'}: {nome} -> {erros}")
        falhas += 0 if ok else 1
    # linha do NaN e a da ocorrencia (linha 3), nao a 1
    erros = mod.confere_bytes("x.json", b'{\n"a": "NaN",\n"b": NaN\n}')
    ok = len(erros) == 1 and erros[0].startswith("x.json:3:")
    print(f"{'PASS' if ok else 'FAIL'}: linha do NaN -> {erros}")
    falhas += 0 if ok else 1
    # ausente/ilegivel e diretorio sem json: FAIL, nunca verde vazio
    _, erros = mod._arquivos(["/nao/existe.json"], RAIZ)
    ok = len(erros) == 1
    print(f"{'PASS' if ok else 'FAIL'}: ausente -> {erros}")
    falhas += 0 if ok else 1
    if falhas:
        print(f"FAIL: {falhas} mutante(s) vivo(s)")
        return 1
    print(f"OK: {len(casos) + 2} casos, mutantes mortos")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
