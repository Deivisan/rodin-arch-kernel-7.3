#!/usr/bin/env python3
"""Regenera vfs16_matriz.json + fixtures/ deterministicamente.

``--check`` confere sem escrever: matriz/fixtures em disco devem ser
exatamente o que a politica gera (sem arquivo extra nem faltante).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vfs16_policy import build_fixtures, build_matriz  # noqa: E402


def _dump(doc):
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def main(argv):
    aqui = Path(__file__).resolve().parent
    fixtures_dir = aqui / "fixtures"
    esperado = {"vfs16_matriz.json": _dump(build_matriz())}
    fixtures = build_fixtures()
    for nome, doc in sorted(fixtures.items()):
        esperado["fixtures/%s.json" % nome] = _dump(doc)
    if "--check" in argv[1:]:
        erros = []
        for rel, texto in sorted(esperado.items()):
            alvo = aqui / rel
            if not alvo.is_file():
                erros.append("faltando: %s" % rel)
            elif alvo.read_text(encoding="utf-8") != texto:
                erros.append("diverge: %s" % rel)
        if fixtures_dir.is_dir():
            for alvo in sorted(fixtures_dir.glob("*.json")):
                if "fixtures/%s" % alvo.name not in esperado:
                    erros.append("extra: fixtures/%s" % alvo.name)
        for e in erros:
            print("FAIL %s" % e)
        print("check %s: matriz + %d fixtures"
              % ("FAIL" if erros else "PASS", len(fixtures)))
        return 1 if erros else 0
    fixtures_dir.mkdir(exist_ok=True)
    for rel, texto in sorted(esperado.items()):
        (aqui / rel).write_text(texto, encoding="utf-8")
    print("matriz + %d fixtures regeneradas" % len(fixtures))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
