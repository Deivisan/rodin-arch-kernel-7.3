#!/usr/bin/env python3
"""Fail-closed checker for a rodin patch series directory.

Rules (any violation -> exit 1):
 1. patch filenames are NNNN-slug.patch, prefixes unique and contiguous 1..N
 2. `series` lists exactly the patch files on disk, in order
    (catches duplicates, orphans on disk, missing files, wrong order)
 3. `SHA256SUMS` lists exactly `series`, hashes match file bytes
 4. every patch has a format-patch header: `From <40hex> Mon Sep 17 ...`,
    `From:`, `Date:`, `Subject: [PATCH...]`, `Signed-off-by:`, `---`,
    and at least one `diff --git`
 5. no net-duplicate `.compatible = "X"` addition per target file
    (adds minus removes across the whole series must be <= 1)
 6. an added `#include "X.h"` whose basename names the SoC/board
    (mt6899/rodin) must be created by some patch in the series;
    upstream headers (clk-mtk.h etc.) are exempt by construction

Subject [PATCH n/m] numbers disagreeing with position/total are warnings
only: git am ignores them and renumbering filenames must not churn bytes.
"""
import hashlib
import pathlib
import re
import sys
from collections import Counter, defaultdict

NAME_RE = re.compile(r"^(\d{4})-.+\.patch$")
FROM_RE = re.compile(r"^From [0-9a-f]{40} Mon Sep 17 00:00:00 2001$")
SUBJECT_RE = re.compile(r"^Subject: \[PATCH(?: (\d+)/(\d+))?\]")
COMPAT_RE = re.compile(r'^([+-])\s*\{ \.compatible = "([^"]+)"')
INCLUDE_RE = re.compile(r'^\+\s*#include "([^"]+)"')
CREATE_RE = re.compile(r"^\s*create mode \d+ (.+)$")


def validate(entries, series, sha_entries, quarantine=frozenset()):
    # Quarantined patches (QUARANTINE.txt): on disk, never in series;
    # excluded from contiguity/header/compat/include checks, but a
    # quarantined name in series/SHA is an error.
    """entries: list[(name, bytes)] on disk. series: list[str].
    sha_entries: dict name->hexdigest from SHA256SUMS.
    Returns (errors, warnings) as lists of strings."""
    errors, warnings = [], []
    names = [n for n, _ in entries if n not in quarantine]
    entries = [(n, b) for n, b in entries if n not in quarantine]
    for n in sorted(set(series) & set(quarantine)):
        errors.append(f"QUARANTINE-IN-SERIES {n}")
    texts = {n: b.decode("utf-8", "replace") for n, b in entries}

    # 1. naming / uniqueness / contiguity
    prefixes = {}
    for n in names:
        m = NAME_RE.match(n)
        if not m:
            errors.append(f"BADNAME {n}")
            continue
        prefixes.setdefault(int(m.group(1)), []).append(n)
    for num, group in sorted(prefixes.items()):
        if len(group) > 1:
            errors.append(f"DUP-PREFIX {num:04d}: {', '.join(sorted(group))}")
    if prefixes:
        expected = set(range(1, max(prefixes) + 1))
        for num in sorted(expected - set(prefixes)):
            errors.append(f"GAP {num:04d} missing")
        if max(prefixes) != len(names):
            errors.append(
                f"COUNT max-prefix={max(prefixes)} files={len(names)}")

    # 2. series vs disk
    if len(series) != len(set(series)):
        dup = [s for s, c in Counter(series).items() if c > 1]
        errors.append(f"SERIES-DUP {dup}")
    for n in sorted(set(names) - set(series)):
        errors.append(f"ORPHAN {n} on disk, not in series")
    for n in sorted(set(series) - set(names)):
        errors.append(f"MISSING {n} in series, not on disk")
    if set(series) == set(names) and series != sorted(names):
        errors.append("SERIES-ORDER series != sorted filenames")

    # 3. SHA256SUMS
    if set(sha_entries) != set(series):
        errors.append(
            f"SHA-SET sha={len(sha_entries)} series={len(series)} "
            f"only-sha={sorted(set(sha_entries)-set(series))} "
            f"only-series={sorted(set(series)-set(sha_entries))}")
    for n, data in entries:
        want = sha_entries.get(n)
        if want is not None and hashlib.sha256(data).hexdigest() != want:
            errors.append(f"SHA-MISMATCH {n}")

    # 4. headers (+ subject-number warnings)
    total = len(names)
    for pos, n in enumerate(sorted(names), 1):
        lines = texts[n].splitlines()
        head = lines[:10]
        if not lines or not FROM_RE.match(lines[0]):
            errors.append(f"HEADER {n}: no format-patch 'From <sha> Mon Sep 17' line")
        if not any(l.startswith("From: ") for l in head):
            errors.append(f"HEADER {n}: no From:")
        if not any(l.startswith("Date: ") for l in head):
            errors.append(f"HEADER {n}: no Date:")
        subj = next((l for l in head if l.startswith("Subject: ")), None)
        if subj is None or not SUBJECT_RE.match(subj):
            errors.append(f"HEADER {n}: no 'Subject: [PATCH...]'")
        else:
            m = SUBJECT_RE.match(subj)
            if m.group(1) and (int(m.group(1)) != pos or int(m.group(2)) != total):
                warnings.append(
                    f"SUBJECT-NUM {n}: says {m.group(1)}/{m.group(2)}, "
                    f"position {pos}/{total} (git am ignores this)")
        body = lines[:lines.index("---")] if "---" in lines else lines
        if not any(l.startswith("Signed-off-by: ") for l in body):
            errors.append(f"HEADER {n}: no Signed-off-by before '---'")
        if "---" not in lines[:60]:
            errors.append(f"HEADER {n}: no '---' separator")
        if not any(l.startswith("diff --git ") for l in lines):
            errors.append(f"HEADER {n}: no diff")

    # 5. net-duplicate compatible per file
    net = Counter()
    where = defaultdict(list)
    for n in sorted(names):
        cur = "?"
        for l in texts[n].splitlines():
            if l.startswith("diff --git "):
                cur = l.split()[-1].removeprefix("b/")
            m = COMPAT_RE.match(l)
            if m:
                delta = 1 if m.group(1) == "+" else -1
                net[(cur, m.group(2))] += delta
                if delta > 0:
                    where[(cur, m.group(2))].append(n)
    for (f, compat), count in sorted(net.items()):
        if count > 1:
            errors.append(
                f"DUP-COMPATIBLE {compat} in {f}: net {count} adds "
                f"({', '.join(where[(f, compat)])})")

    # 6. SoC/board header included but never created
    created = set()
    for n in names:
        for l in texts[n].splitlines():
            m = CREATE_RE.match(l)
            if m:
                created.add(pathlib.PurePosixPath(m.group(1).strip()).name)
    for n in sorted(names):
        for l in texts[n].splitlines():
            m = INCLUDE_RE.match(l)
            if m:
                base = pathlib.PurePosixPath(m.group(1)).name
                if ("mt6899" in base or "rodin" in base) and base not in created:
                    errors.append(
                        f"MISSING-HEADER {n}: includes \"{m.group(1)}\" "
                        f"but no patch in the series creates it")
    return errors, warnings


def load_dir(d):
    d = pathlib.Path(d)
    entries = [(p.name, p.read_bytes()) for p in sorted(d.glob("*.patch"))]
    series_file = d / "series"
    series = ([l.strip() for l in series_file.read_text().splitlines() if l.strip()]
              if series_file.exists() else [])
    sha = {}
    sha_file = d / "SHA256SUMS"
    if sha_file.exists():
        for l in sha_file.read_text().splitlines():
            if l.strip():
                h, n = l.split(None, 1)
                sha[n.strip().lstrip("*")] = h
    quarantine = set()
    q_file = d / "QUARANTINE.txt"
    if q_file.exists():
        for l in q_file.read_text().splitlines():
            tok = l.split("#", 1)[0].strip().split()
            if tok and tok[0].endswith(".patch"):
                quarantine.add(tok[0])
    return entries, series, sha, quarantine


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    quiet = "--quiet-warnings" in argv
    entries, series, sha, quarantine = load_dir([a for a in argv[1:] if not a.startswith("--")][0])
    errors, warnings = validate(entries, series, sha, quarantine)
    if not quiet:
        for w in warnings:
            print(f"WARN {w}")
    for e in errors:
        print(f"FAIL {e}")
    print(f"{'FAIL' if errors else 'PASS'}: {len(entries)} patches, "
          f"series={len(series)}, sha={len(sha)}, "
          f"errors={len(errors)}, warnings={len(warnings)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
