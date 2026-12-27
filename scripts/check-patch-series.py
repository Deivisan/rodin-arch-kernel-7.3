#!/usr/bin/env python3
"""Checker da serie de patches rodin: fail-closed, sem aplicar nada.

Pega o defeito real de cce2bc1: dois 0123-*.patch no disco e
0123/0124/0125 fora do arquivo `series` (que para em 0122), sem
nenhum registro de que estao fora de proposito.

Regras:
  - todo *.patch casa ^NNNN-slug.patch e prefixo numerico e unico
    (duplicado falha mesmo em quarentena);
  - `series`: nao-vazia (tudo em quarentena nao e serie aplicada),
    entradas existem, sem duplicar, contiguas de 0001;
  - patch no disco fora da series SO se listado em QUARANTINE.txt
    (formato: "NNNN-slug.patch  # motivo"), sem duplicar, com
    numero > max(series) (quarentena nao intercala na serie);
  - entrada de quarentena/series sem arquivo no disco falha;
  - patch vazio/truncado (sem "Subject:") falha; Subject
    "[PATCH n/m]": n tem que ser o prefixo do arquivo;
  - --require-sha: SHA256SUMS cobre a series e hashes conferem;
    linha malformada/duplicada/fora-da-series falha (nunca ignorada);
  - series/QUARANTINE/SHA256SUMS nao-UTF8 ou ilegivel: FAIL claro,
    nunca traceback nem PASS.

Uso: check-patch-series.py patches/rodin [--require-sha]
"""
import argparse
import hashlib
import re
import sys
from pathlib import Path

PATCH_RE = re.compile(r"^(\d{4})-.+\.patch$")
SUBJECT_RE = re.compile(r"^Subject: \[PATCH (\d+)/(\d+)\]", re.M)
SHA_LINE_RE = re.compile(r"^([0-9a-f]{64})  \*?(\S+)$")
# Patch da serie NUNCA toca o proprio gate (self-modify): workflow,
# checker ou script de CI dentro do patch enfraqueceria a trava que
# deveria reprova-lo. Rename/copy/delete de gate cai aqui tambem
# (diff --git traz os dois lados; rename/copy idem).
GATE_RE = re.compile(
    r"^(?:diff --git [ab]/|rename (?:from|to) |copy (?:from|to) |"
    r"(?:---|\+\+\+) [ab]/)"
    r"(\.github/|scripts/(?:check[-_]|ci/|checkpatch\.pl$|"
    r"get_maintainer\.pl$)|tools/check)", re.M)
# So 100644: 100755 indevido, symlink 120000 e gitlink 160000 fora.
MODE_RE = re.compile(
    r"^(?:new file mode|deleted file mode|old mode|new mode|"
    r" create mode) (\d+)", re.M)


def read_list(path):
    names = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            names.append(line)
    return names


def check(patchdir, require_sha=False):
    errors, patchdir = [], Path(patchdir)
    if not patchdir.is_dir():
        return [f"diretorio inexistente: {patchdir}"]
    on_disk = sorted(p.name for p in patchdir.glob("*.patch"))
    if not on_disk:
        return [f"nenhum .patch em {patchdir}"]
    by_num = {}
    for name in on_disk:
        m = PATCH_RE.match(name)
        if not m:
            errors.append(f"nome fora do padrao NNNN-*.patch: {name}")
            continue
        by_num.setdefault(int(m.group(1)), []).append(name)
    for num, names in sorted(by_num.items()):
        if len(names) > 1:
            errors.append(f"prefixo duplicado {num:04d}: {names}")
    series_file = patchdir / "series"
    if not series_file.is_file():
        return errors + ["arquivo series ausente"]
    try:
        series = read_list(series_file)
    except (OSError, UnicodeDecodeError) as e:
        return errors + [f"series ilegivel/nao-UTF8: {e}"]
    if not series:
        errors.append("series vazia (tudo em quarentena nao e "
                      "serie aplicada)")
    if len(series) != len(set(series)):
        errors.append("series com entrada duplicada")
    nums = []
    for name in series:
        m = PATCH_RE.match(name)
        if not m:
            errors.append(f"series: nome invalido {name}"); continue
        nums.append(int(m.group(1)))
        if name not in on_disk:
            errors.append(f"series sem arquivo no disco: {name}")
    if nums != list(range(1, len(nums) + 1)):
        errors.append(f"series nao contigua de 0001: {nums[:3]}...{nums[-3:] if nums else []}")
    quarantine = []
    qfile = patchdir / "QUARANTINE.txt"
    if qfile.is_file():
        try:
            quarantine = read_list(qfile)
        except (OSError, UnicodeDecodeError) as e:
            errors.append(f"QUARANTINE.txt ilegivel/nao-UTF8: {e}")
    if len(quarantine) != len(set(quarantine)):
        errors.append("quarentena com entrada duplicada")
    if set(series) & set(quarantine):
        errors.append(f"patch na series E na quarentena: {sorted(set(series) & set(quarantine))}")
    max_series = max(nums) if nums else 0
    for name in quarantine:
        m = PATCH_RE.match(name)
        if not m:
            errors.append(f"quarentena: nome invalido {name}"); continue
        if name not in on_disk:
            errors.append(f"quarentena sem arquivo no disco: {name}")
        if int(m.group(1)) <= max_series:
            errors.append(f"quarentena intercalada na serie (<= {max_series:04d}): {name}")
    orphans = sorted(set(on_disk) - set(series) - set(quarantine))
    for name in orphans:
        errors.append(f"patch fora da series e sem quarentena: {name}")
    for name in on_disk:
        m = PATCH_RE.match(name)
        if not m:
            continue
        try:
            data = (patchdir / name).read_bytes()
        except OSError as e:
            errors.append(f"{name}: ilegivel: {e}"); continue
        if not data.strip():
            errors.append(f"{name}: patch vazio/truncado")
            continue
        head = data[:4096].decode("utf-8", "replace")
        if not re.search(r"^Subject: ", head, re.M):
            errors.append(f"{name}: sem Subject (patch truncado?)")
            continue
        text = data.decode("utf-8", "replace")
        if GATE_RE.search(text):
            errors.append(f"{name}: patch toca gate "
                          "(.github/scripts-check/ci/tools-check)")
        for mode in sorted(set(MODE_RE.findall(text))):
            if mode != "100644":
                errors.append(f"{name}: mode indevido {mode} "
                              "(so 100644)")
        if "^diff --git " not in text and \
                not re.search(r"^diff --git ", text, re.M):
            errors.append(f"{name}: sem diff (patch vazio)")
        elif not re.search(r"^@@ ", text, re.M):
            errors.append(f"{name}: diff sem hunk (patch vazio)")
        sm = SUBJECT_RE.search(head)
        if sm and int(sm.group(1)) != int(m.group(1)):
            errors.append(f"{name}: Subject [PATCH {sm.group(1)}/{sm.group(2)}] "
                          f"!= prefixo {m.group(1)}")
    if require_sha:
        sums_file = patchdir / "SHA256SUMS"
        if not sums_file.is_file():
            errors.append("--require-sha mas SHA256SUMS ausente")
        else:
            sums = {}
            try:
                sum_lines = sums_file.read_text(
                    encoding="utf-8").splitlines()
            except (OSError, UnicodeDecodeError) as e:
                sum_lines = []
                errors.append(f"SHA256SUMS ilegivel/nao-UTF8: {e}")
            for i, line in enumerate(sum_lines, 1):
                if not line.strip():
                    continue
                sm = SHA_LINE_RE.match(line)
                if not sm:
                    errors.append(f"SHA256SUMS:{i} linha malformada: "
                                  f"{line!r}")
                    continue
                digest, name = sm.groups()
                if name in sums:
                    errors.append(f"SHA256SUMS: entrada duplicada: "
                                  f"{name}")
                if name not in series:
                    errors.append(f"SHA256SUMS: entrada fora da "
                                  f"series: {name}")
                sums[name] = digest
            for name in series:
                if name not in sums:
                    errors.append(f"SHA256SUMS sem entrada da series: {name}")
                elif (patchdir / name).is_file():
                    digest = hashlib.sha256((patchdir / name).read_bytes()).hexdigest()
                    if digest != sums[name]:
                        errors.append(f"SHA256 diverge: {name}")
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("patchdir")
    ap.add_argument("--require-sha", action="store_true")
    args = ap.parse_args(argv)
    errors = check(args.patchdir, args.require_sha)
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print(f"verify OK: serie contigua, sem duplicado/orfao em {args.patchdir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
