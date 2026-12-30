#!/usr/bin/env python3
# Guardrail do placar (%): prova executada na D8 no mesmo SHA, nao CI
# hosted completo. Fail-closed: frase normativa antiga (7/7 hosted como
# trava do marco/placar) reprova; mencao historica de checkpoint nao.
# NAO-FLASHABLE, HW=0: nada aqui credita celula nem autoriza flash.
import pathlib
import sys
import unicodedata


def norm(text):
    # casefold + colapso de whitespace: regra contraditoria em
    # minuscula ("marco so fecha com 7/7...") ou quebrada em
    # linhas escapava da lista FORBIDDEN com caixa fixa.
    flat = "".join(c for c in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(c))
    return " ".join(flat.casefold().split())

FILES = ("AGENTS.md", "docs/CI-E-RELEASE.md", "docs/GATES-E-PLACAR.md")
REQUIRED = {
    "AGENTS.md": ("prova executada na D8", "mesmo SHA",
                  "CI hosted completo nao trava"),
    "docs/CI-E-RELEASE.md": ("prova executada na D8", "mesmo SHA",
                             "CI hosted completo nao trava",
                             "re-auditoria", "0/190"),
    "docs/GATES-E-PLACAR.md": ("prova executada na D8", "mesmo SHA",
                               "CI hosted completo nao trava", "0/190"),
}
FORBIDDEN = (
    "exige 7/7 no mesmo SHA sem exce",
    "continuam exigindo **7/7",
    "Marco só fecha com 7/7",
    "só está provado quando os",
    "exige re-auditoria e 7/7 verdes",
)


def check_texts(texts):
    errors = []
    for name in FILES:
        text = texts.get(name)
        if text is None:
            errors.append(f"{name}: ausente")
            continue
        flat = norm(text)
        for phrase in REQUIRED[name]:
            if norm(phrase) not in flat:
                errors.append(f"{name}: falta '{phrase}'")
        for phrase in FORBIDDEN:
            if norm(phrase) in flat:
                errors.append(f"{name}: trava hosted antiga '{phrase}'")
    return errors


def main(argv):
    root = pathlib.Path(argv[1] if len(argv) > 1 else ".")
    texts = {}
    for name in FILES:
        path = root / name
        texts[name] = path.read_text(encoding="utf-8") if path.is_file() else None
    errors = check_texts(texts)
    if errors:
        for error in errors:
            print(f"FAIL {error}")
        return 1
    print("PASS guardrail-d8: % avanca com prova D8 mesmo SHA; "
          "CI hosted completo nao trava; HW=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
