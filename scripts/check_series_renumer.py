#!/usr/bin/env python3
"""Series renumer/duplicado checker (lane reposicao-1342/02, read-only).

Base (ja coberta por scripts/check-patch-series.py no repo, repetida
aqui p/ validacao standalone): prefixo duplicado, buraco/ordem na
`series` (contigua 0001..N na ordem listada), listado sem arquivo,
orfaos no disco fora da series (QUARANTINE.txt isenta).

Regra DISTINTA desta lane (renumeracao): copia renumerada que ficou
para tras sob outro numero passa no checker base (prefixo unico,
contiguo, listado). Aqui reprova identidade duplicada sob numeros
diferentes, por qualquer um de:
  - conteudo byte-identico (sha256 do arquivo);
  - Subject normalizado identico (sem [PATCH n/m], unfold, casefold)
    -- pega re-export com Date/From novos;
  - hash `From <40hex>` nao-zero identico -- pega mesmo commit
    re-exportado com Subject editado.
Mais: patch listado vazio (0 bytes) e [PATCH n/m] com m < n.
NAO exige m == len(series): denominadores historicos variam por
bloco de acrecao (86..127 na serie real) e normalizar geraria churn
de SHA256SUMS sem ganho. NAO le SERIES.md (lane 1312/07).
Uso: check_series_renumer.py <patchdir>   (exit 0=OK, 1=FAIL)
"""
import hashlib
import re
import sys
from pathlib import Path

PATCH_RE = re.compile(r"^(\d{4})-.+\.patch$")
SUBJECT_RE = re.compile(r"^Subject:[ \t]*(?:\[PATCH(?: (\d+)/(\d+))?\][ \t]*)?(.*)$", re.M)


def read_list(path):
    out = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(line)
    return out


def subject_of(head):
    m = SUBJECT_RE.search(head)
    if not m:
        return None, None
    # unfold: linhas de continuacao comecam com espaco/tab
    rest = head[m.end():].splitlines()
    parts = [m.group(3)]
    for line in rest:
        if line[:1] in (" ", "\t") and line.strip():
            parts.append(line.strip())
        else:
            break
    norm = re.sub(r"\s+", " ", " ".join(parts)).strip().casefold()
    den = (int(m.group(1)), int(m.group(2))) if m.group(1) else None
    return norm or None, den


def check(patchdir):
    patchdir = Path(patchdir)
    if not patchdir.is_dir():
        return [f"diretorio inexistente: {patchdir}"]
    if not (patchdir / "series").is_file():
        return ["arquivo series ausente"]
    files = {p.name: p.read_bytes() for p in patchdir.glob("*.patch")}
    quarantine = (read_list(patchdir / "QUARANTINE.txt")
                  if (patchdir / "QUARANTINE.txt").is_file() else [])
    return check_data(files, read_list(patchdir / "series"), quarantine)


def check_data(files, series, quarantine=()):
    """files: {nome: bytes}; series/quarantine: listas de nomes."""
    errors = []
    on_disk = sorted(files)
    by_num = {}
    for name in on_disk:
        m = PATCH_RE.match(name)
        if not m:
            errors.append(f"nome fora do padrao NNNN-*.patch: {name}")
            continue
        by_num.setdefault(int(m.group(1)), []).append(name)
    for num, names in sorted(by_num.items()):
        if len(names) > 1:
            errors.append(f"numero duplicado {num:04d}: {names}")
    if len(series) != len(set(series)):
        errors.append("series com entrada duplicada")
    nums = []
    for name in series:
        m = PATCH_RE.match(name)
        if not m:
            errors.append(f"series: nome invalido {name}")
            continue
        nums.append(int(m.group(1)))
        if name not in on_disk:
            errors.append(f"series sem arquivo no disco: {name}")
    if nums != list(range(1, len(nums) + 1)):
        errors.append(f"series com buraco/fora de ordem: esperado 0001..{len(nums):04d} "
                      f"na ordem, obtido {nums[:3]}...{nums[-3:] if nums else []}")
    for name in sorted(set(on_disk) - set(series) - set(quarantine)):
        errors.append(f"patch orfao nao listado (fora series/quarentena): {name}")
    # --- regra distinta: identidade duplicada sob numeros diferentes
    seen = {"conteudo": {}, "subject": {}, "from-hash": {}}
    for name in series:
        if name not in files:
            continue
        data = files[name]
        if not data:
            errors.append(f"patch listado vazio (0 bytes): {name}")
            continue
        head = data[:8192].decode("utf-8", "replace")
        subj, den = subject_of(head)
        if den and den[1] < den[0]:
            errors.append(f"{name}: [PATCH {den[0]}/{den[1]}] denominador < numerador")
        fm = re.match(r"From ([0-9a-f]{40}) ", head)
        keys = {
            "conteudo": hashlib.sha256(data).hexdigest(),
            "subject": subj,
            "from-hash": fm.group(1) if fm and set(fm.group(1)) != {"0"} else None,
        }
        for kind, key in keys.items():
            if key is None:
                continue
            if key in seen[kind] and seen[kind][key] != name:
                errors.append(f"identidade duplicada ({kind}) sob numeros "
                              f"diferentes: {seen[kind][key]} == {name}")
            else:
                seen[kind][key] = name
    return errors


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    errors = check(argv[0])
    for e in errors:
        print(f"FAIL: {e}", file=sys.stderr)
    if errors:
        return 1
    print(f"OK: series sem duplicado/buraco/orfao/identidade-renumerada em {argv[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
