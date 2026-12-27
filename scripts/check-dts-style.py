#!/usr/bin/env python3
"""Gate leve de estilo DTS rodin (substituto focado: repo nao tem scripts/checkpatch.pl).

Regras (convencao upstream dts-coding-style, recorte verificavel offline):
  R1 sem trailing whitespace, sem CR, newline final
  R2 indentacao de codigo com tabs (espaco puro no inicio = erro;
     espacos apos tabs p/ alinhamento de continuacao sao ok;
     linhas de comentario de bloco sao isentas)
  R3 status sempre entre aspas, valor em {okay,disabled,reserved,fail*}
  R4 compatible e a 1a propriedade do no, exceto model/device_type/#*-cells antes
  R5 status e a ultima propriedade do no (no filho depois e ok)
  R6 sem status duplicado no mesmo no
Uso: check-dts-style.py arquivo.dts[i] [...]  -> exit 0 limpo, 1 violacao
NAO-FLASHABLE: so estilo, nao prova HW, nao flipa status.
"""
import re
import sys
from pathlib import Path

ALLOWED_BEFORE_COMPATIBLE = {"model", "device_type"}
STATUS_OK = re.compile(r'^status\s*=\s*"(okay|disabled|reserved|fail[^"]*)"\s*;')


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/",
                  lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def check(path: Path) -> list[str]:
    raw = path.read_bytes()
    errs: list[str] = []
    if b"\r" in raw:
        errs.append("R1 CR encontrado")
    if raw and not raw.endswith(b"\n"):
        errs.append("R1 sem newline final")
    text = raw.decode(errors="replace")
    orig_lines = text.splitlines()
    for i, line in enumerate(orig_lines, 1):
        if line != line.rstrip():
            errs.append(f"{i}: R1 trailing whitespace")

    code_lines = strip_comments(text).splitlines()
    stack: list[list[str]] = []  # propriedades vistas por no
    for i, line in enumerate(code_lines, 1):
        stripped = line.strip()
        if not stripped:
            continue
        # R2: indentacao
        lead = line[: len(line) - len(line.lstrip())]
        if lead.startswith(" "):
            errs.append(f"{i}: R2 indentacao com espacos (usar tabs)")
        elif " \t" in lead:
            errs.append(f"{i}: R2 espaco antes de tab na indentacao")
        # abertura de no (linha com '{' e sem '=' antes dele)
        if "{" in stripped and "=" not in stripped.split("{")[0]:
            stack.append([])
            continue
        if stripped.startswith("}"):
            if stack:
                stack.pop()
            continue
        m = re.match(r"^([A-Za-z#][\w#,\-]*)\s*(=|;)", stripped)
        if not m or not stack:
            continue
        prop = m.group(1)
        props = stack[-1]
        if prop == "status":
            if not STATUS_OK.match(stripped):
                errs.append(f'{i}: R3 status sem aspas/valor invalido: {stripped}')
            if "status" in props:
                errs.append(f"{i}: R6 status duplicado no no")
        if prop == "compatible":
            before = [p for p in props
                      if p not in ALLOWED_BEFORE_COMPATIBLE
                      and not (p.startswith("#") and p.endswith("-cells"))]
            if before:
                errs.append(f"{i}: R4 compatible nao e 1a propriedade (antes: {before})")
        if props and "status" in props and prop != "status":
            errs.append(f"{i}: R5 propriedade apos status ({prop}); status deve ser a ultima")
        if prop not in props:
            props.append(prop)
    return errs


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    bad = 0
    for name in argv:
        errs = check(Path(name))
        if errs:
            bad += 1
            print(f"FAIL {name}")
            for e in errs:
                print(f"  {e}")
        else:
            print(f"PASS {name}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
