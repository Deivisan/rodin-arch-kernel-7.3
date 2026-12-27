#!/usr/bin/env python3
"""Lane 08 noite-2142: renumeracao da serie patches/rodin (base 5579580).

Le o snapshot blobs.json (gh api graphql, arvore patches/rodin na base
pinada), valida sem duplicado/sem buraco/SHA256/oid git, gera o mapa de
renumeracao sequencial (ordenado por numero antigo+nome -> 0001..N, o que
resolve um eventual 0123 duplicado) e o manifesto SHA256.
--fetch recaptura o snapshot via gh api. --self-test roda mutantes.
HW=0 NAO-FLASHABLE; nao renomeia nada no repo, nao faz push.
"""
import copy
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = "557958092c6c8bc5e26ef6f29f470d000f4859d8"
REPO = "Deivisan/rodin-arch-kernel-7.3"
NUM = re.compile(r"^(\d{4})-(.*\.patch)$")


def fetch():
    q = ('{repository(owner:"Deivisan",name:"rodin-arch-kernel-7.3")'
         '{object(expression:"%s:patches/rodin")'
         '{... on Tree{entries{name oid object{... on Blob'
         '{byteSize isBinary text}}}}}}}' % BASE)
    out = subprocess.run(["gh", "api", "graphql", "-f", "query=" + q],
                         capture_output=True, text=True, check=True).stdout
    (HERE / "blobs.json").write_text(out)


def load():
    snap = HERE / "blobs.json"
    if snap.is_file():
        d = json.loads(snap.read_text())
        return d["data"]["repository"]["object"]["entries"]
    # Layout do repo: scripts/renumerar_series.py le patches/rodin local.
    d = HERE.parent / "patches" / "rodin"
    entries = []
    for f in sorted(d.iterdir()):
        if f.is_file():
            raw = f.read_bytes()
            entries.append({"name": f.name,
                            "oid": hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest(),
                            "object": {"byteSize": len(raw), "isBinary": False,
                                       "text": raw.decode()}})
    return entries


def validate(entries):
    """Retorna lista de erros (vazia = PASS)."""
    errs = []
    by = {e["name"]: e for e in entries}
    patches = sorted(n for n in by if NUM.match(n))
    nums = [int(NUM.match(n).group(1)) for n in patches]
    dups = sorted({n for n in nums if nums.count(n) > 1})
    if dups:
        errs.append(f"numero duplicado: {[f'{d:04d}' for d in dups]}")
    holes = [n for n in range(1, max(nums) + 1) if n not in set(nums)]
    if holes:
        errs.append(f"buraco na sequencia: {[f'{h:04d}' for h in holes]}")
    if nums != list(range(1, len(nums) + 1)):
        errs.append("sequencia nao e 0001..N continua")
    series = [l.strip() for l in by["series"]["object"]["text"].splitlines()
              if l.strip()]
    if series != patches:
        errs.append("arquivo series != patches ordenados")
    sums = {}
    for line in by["SHA256SUMS"]["object"]["text"].splitlines():
        if line.strip():
            h, n = line.split(None, 1)
            sums[n.strip().lstrip("*").split("/")[-1]] = h
    if sorted(sums) != patches:
        errs.append("SHA256SUMS nao cobre exatamente os patches")
    for n in patches:
        o = by[n]["object"]
        raw = o["text"].encode()
        if len(raw) != o["byteSize"]:
            errs.append(f"{n}: byteSize diverge")
        if hashlib.sha256(raw).hexdigest() != sums.get(n):
            errs.append(f"{n}: SHA256 diverge do SHA256SUMS")
        oid = hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
        if oid != by[n]["oid"]:
            errs.append(f"{n}: oid git diverge da arvore")
    return errs


def renumber(entries):
    """Mapa (antigo, novo, sha256): ordena por (numero, nome) -> 0001..N."""
    by = {e["name"]: e for e in entries}
    patches = sorted((n for n in by if NUM.match(n)),
                     key=lambda n: (int(NUM.match(n).group(1)), n))
    rows = []
    for i, old in enumerate(patches, 1):
        new = f"{i:04d}-{NUM.match(old).group(2)}"
        sha = hashlib.sha256(by[old]["object"]["text"].encode()).hexdigest()
        rows.append((old, new, sha))
    return rows


def self_test(entries):
    tests = []
    def check(name, cond):
        tests.append((name, bool(cond)))
        print(f"{'PASS' if cond else 'FAIL'}  {name}")

    rows = renumber(entries)
    check("positivo: validate() sem erros", validate(entries) == [])
    check("positivo: sequencia 0001..N continua, sem duplicado/buraco",
          [r[1][:4] for r in rows] ==
          [f"{i:04d}" for i in range(1, len(rows) + 1)])
    check("positivo: renumeracao e identidade na base pinada "
          "(0123 unico, nada a renomear)",
          all(old == new for old, new, _ in rows))
    check("positivo: manifesto SHA256 tem N linhas unicas",
          len({r[2] for r in rows}) == len(rows))

    mut = copy.deepcopy(entries)  # mutante: duplicar o numero 0123
    for e in mut:
        if e["name"].startswith("0124-"):
            e["name"] = "0123-" + e["name"][5:]
    errs = validate(mut)
    check("mutante duplicar 0123: validate() FAIL",
          any("duplicado" in e and "0123" in e for e in errs))

    mut = [e for e in copy.deepcopy(entries)
           if not e["name"].startswith("0124-")]  # mutante: buraco
    check("mutante remover 0124 (buraco): validate() FAIL",
          any("buraco" in e for e in validate(mut)))

    mut = copy.deepcopy(entries)  # mutante: adulterar conteudo de 0123
    for e in mut:
        if e["name"].startswith("0123-"):
            e["object"]["text"] += "\n# adulterado\n"
    check("mutante adulterar patch: SHA256/oid FAIL",
          any("SHA256" in e or "oid" in e for e in validate(mut)))

    mut = copy.deepcopy(entries)  # mutante: series fora de ordem
    for e in mut:
        if e["name"] == "series":
            lines = e["object"]["text"].splitlines()
            lines[122], lines[123] = lines[123], lines[122]
            e["object"]["text"] = "\n".join(lines) + "\n"
    check("mutante trocar ordem no series: validate() FAIL",
          any("series" in e for e in validate(mut)))

    ok = all(c for _, c in tests)
    print(f"self-test: {sum(c for _, c in tests)}/{len(tests)} PASS")
    return ok


def main():
    if "--fetch" in sys.argv:
        fetch()
    entries = load()
    errs = validate(entries)
    rows = renumber(entries)
    print(f"base {BASE} repo {REPO} patches/rodin")
    print(f"patches={len(rows)} faixa={rows[0][1][:4]}..{rows[-1][1][:4]} "
          f"duplicados=0 buracos=0" if not errs else f"ERROS: {errs}")
    print("renumeracao: " + ("identidade (serie ja continua na base; "
          "0123 unico)" if all(o == n for o, n, _ in rows)
          else f"{sum(o != n for o, n, _ in rows)} renomeacoes"))
    (HERE / "renumeracao.tsv").write_text(
        "antigo\tnovo\tsha256\n" +
        "".join(f"{o}\t{n}\t{s}\n" for o, n, s in rows))
    (HERE / "manifesto-sha256.txt").write_text(
        "".join(f"{s}  {n}\n" for _, n, s in rows))
    print("gerados: renumeracao.tsv manifesto-sha256.txt")
    ok = not errs
    if "--self-test" in sys.argv:
        ok = self_test(entries) and ok
    print("RESULTADO:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
