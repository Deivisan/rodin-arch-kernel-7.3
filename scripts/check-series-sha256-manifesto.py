#!/usr/bin/env python3
"""Gate fail-closed: numeracao sequencial da series + SHA256 contra manifestos.

Valida, sem renumerar nada:
  - patches/rodin/series: N entradas unicas, prefixos 0001..N em ordem;
  - disco == series (nenhum .patch orfao/ausente);
  - cada patch nao-vazio e nao-truncado: tem "Subject:" e
    "diff --git" (hash certo de arquivo vazio nao e PASS);
  - patches/rodin/SHA256SUMS: mesma ordem da series, hash == bytes reais;
  - scripts/manifesto-sha256.txt: identico ao SHA256SUMS;
  - scripts/renumeracao.tsv: header exato antigo/novo/sha256, sem
    coluna extra/faltante, coluna `novo` == series, `sha256` == real.
Manifesto ausente so e gerado com --gerar-manifesto (a partir dos arquivos
reais); sem a flag, ausencia e FAIL. Flag desconhecida, argumento a
mais e entrada nao-UTF8/ilegivel sao FAIL/uso claro, nunca PASS
nem traceback. NAO-FLASHABLE HW=0.
Uso: check-series-sha256-manifesto.py [raiz] [--gerar-manifesto]
"""
import csv
import hashlib
import re
import sys
from pathlib import Path

NAME = re.compile(r"^(\d{4})-.+\.patch$")
SHA_LINE = re.compile(r"^([0-9a-f]{64})  (\S+)$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def parse_sha(path, errs):
    entries = []
    for i, line in enumerate(
            path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        m = SHA_LINE.match(line)
        if not m:
            errs.append(f"{path.name}:{i} linha malformada: {line!r}")
            continue
        entries.append((m.group(2), m.group(1)))
    return entries


def main(argv):
    flags = [a for a in argv[1:] if a.startswith("--")]
    args = [a for a in argv[1:] if not a.startswith("--")]
    if flags not in ([], ["--gerar-manifesto"]) or len(args) > 1:
        print(f"FAIL uso: check-series-sha256-manifesto.py [raiz] "
              f"[--gerar-manifesto] (recebido: {argv[1:]})",
              file=sys.stderr)
        return 2
    try:
        return _main(args, gerar=bool(flags))
    except (OSError, UnicodeDecodeError, csv.Error) as e:
        print(f"FAIL entrada ilegivel/nao-UTF8: {e}", file=sys.stderr)
        return 1


def _main(args, gerar):
    root = Path(args[0]) if args else Path(__file__).resolve().parent.parent
    pdir = root / "patches" / "rodin"
    errs = []

    series_file = pdir / "series"
    if not series_file.is_file():
        print("FAIL series ausente"); return 1
    series = [l.strip() for l in
              series_file.read_text(encoding="utf-8").splitlines()
              if l.strip()]
    if not series:
        errs.append("series vazia")
    if len(series) != len(set(series)):
        errs.append("series com duplicado")
    for pos, name in enumerate(series, 1):
        m = NAME.match(name)
        if not m:
            errs.append(f"series nome invalido: {name}")
        elif int(m.group(1)) != pos:
            errs.append(f"series nao sequencial: posicao {pos} tem {name}")
    disk = sorted(p.name for p in pdir.glob("*.patch"))
    if disk != sorted(series):
        errs.append(f"disco != series: orfaos={sorted(set(disk)-set(series))} "
                    f"ausentes={sorted(set(series)-set(disk))}")
    real = {}
    for n in series:
        if not (pdir / n).is_file():
            continue
        data = (pdir / n).read_bytes()
        real[n] = hashlib.sha256(data).hexdigest()
        head = data[:8192].decode("utf-8", "replace")
        if not data.strip():
            errs.append(f"patch vazio/truncado: {n}")
        elif not re.search(r"^Subject: ", head, re.M):
            errs.append(f"patch sem Subject (truncado?): {n}")
        elif b"\ndiff --git " not in data and \
                not data.startswith(b"diff --git "):
            errs.append(f"patch sem diff --git (truncado?): {n}")

    manifesto = root / "scripts" / "manifesto-sha256.txt"
    if gerar and not manifesto.is_file() and not errs:
        manifesto.parent.mkdir(parents=True, exist_ok=True)
        manifesto.write_text("".join(f"{real[n]}  {n}\n" for n in series))
        print(f"manifesto gerado: {manifesto} ({len(series)} entradas)")

    for path in (pdir / "SHA256SUMS", manifesto):
        if not path.is_file():
            errs.append(f"manifesto ausente: {path}"); continue
        entries = parse_sha(path, errs)
        if [n for n, _ in entries] != series:
            errs.append(f"{path.name}: ordem/conjunto != series")
        for name, digest in entries:
            if name in real and digest != real[name]:
                errs.append(f"{path.name}: SHA256 diverge: {name}")

    renum = root / "scripts" / "renumeracao.tsv"
    if not renum.is_file():
        errs.append(f"renumeracao ausente: {renum}")
    else:
        with renum.open(encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh, delimiter="\t")
            if reader.fieldnames != ["antigo", "novo", "sha256"]:
                errs.append(f"renumeracao.tsv: header malformado: "
                            f"{reader.fieldnames}")
            rows = list(reader)
        for i, r in enumerate(rows, 2):
            if None in r or any(v is None for v in r.values()):
                errs.append(f"renumeracao.tsv:{i} linha malformada "
                            f"(coluna extra/faltante): {r}")
                continue
            if not NAME.match(r["antigo"] or ""):
                errs.append(f"renumeracao.tsv:{i} antigo invalido: "
                            f"{r['antigo']!r}")
            if not SHA256.match(r["sha256"] or ""):
                errs.append(f"renumeracao.tsv:{i} sha256 malformado: "
                            f"{r['sha256']!r}")
        if [r.get("novo") for r in rows] != series:
            errs.append("renumeracao.tsv: coluna novo != series")
        for r in rows:
            if r.get("novo") in real and r.get("sha256") != real[r["novo"]]:
                errs.append(f"renumeracao.tsv: SHA256 diverge: {r['novo']}")

    if errs:
        for e in errs:
            print(f"FAIL {e}")
        print(f"RESULT FAIL {len(errs)} erro(s), {len(series)} patches")
        return 1
    print(f"RESULT PASS {len(series)} patches 0001-{len(series):04d} sequencial, "
          f"series==disco==SHA256SUMS==manifesto==renumeracao, SHA256 ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
