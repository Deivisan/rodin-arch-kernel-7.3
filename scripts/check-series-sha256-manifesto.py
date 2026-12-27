#!/usr/bin/env python3
"""Gate fail-closed: numeracao sequencial da series + SHA256 contra manifestos.

Valida, sem renumerar nada:
  - patches/rodin/series: N entradas unicas, prefixos 0001..N em ordem;
  - disco == series (nenhum .patch orfao/ausente);
  - patches/rodin/SHA256SUMS: mesma ordem da series, hash == bytes reais;
  - scripts/manifesto-sha256.txt: identico ao SHA256SUMS;
  - scripts/renumeracao.tsv: coluna `novo` == series, `sha256` == hash real.
Manifesto ausente so e gerado com --gerar-manifesto (a partir dos arquivos
reais); sem a flag, ausencia e FAIL. NAO-FLASHABLE HW=0.
Uso: check-series-sha256-manifesto.py [raiz] [--gerar-manifesto]
"""
import csv
import hashlib
import re
import sys
from pathlib import Path

NAME = re.compile(r"^(\d{4})-.+\.patch$")
SHA_LINE = re.compile(r"^([0-9a-f]{64})  (\S+)$")


def parse_sha(path, errs):
    entries = []
    for i, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        m = SHA_LINE.match(line)
        if not m:
            errs.append(f"{path.name}:{i} linha malformada: {line!r}")
            continue
        entries.append((m.group(2), m.group(1)))
    return entries


def main(argv):
    gerar = "--gerar-manifesto" in argv
    args = [a for a in argv[1:] if not a.startswith("--")]
    root = Path(args[0]) if args else Path(__file__).resolve().parent.parent
    pdir = root / "patches" / "rodin"
    errs = []

    series_file = pdir / "series"
    if not series_file.is_file():
        print("FAIL series ausente"); return 1
    series = [l.strip() for l in series_file.read_text().splitlines() if l.strip()]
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
    real = {n: hashlib.sha256((pdir / n).read_bytes()).hexdigest()
            for n in series if (pdir / n).is_file()}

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
        rows = list(csv.DictReader(renum.open(), delimiter="\t"))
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
