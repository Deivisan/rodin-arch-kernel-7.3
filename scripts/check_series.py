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
 7. quarantine integrity: every QUARANTINE.txt entry exists on disk,
    is well-named, unique, absent from series/SHA256SUMS, and its
    prefix does not collide with a series patch (a stale/typo entry
    must not silently un-quarantine or shadow a real patch)
 8. empty series and diff paths escaping the tree (`../`, absolute)
    are errors; malformed/duplicate SHA256SUMS lines are errors

Subject [PATCH n/m] numbers disagreeing with position/total are warnings
only: git am ignores them and renumbering filenames must not churn bytes.
A diffstat summary disagreeing with the actual hunk +/- counts is also
a warning (hand-edited patch smell; git am ignores the diffstat).
"""
import hashlib
import pathlib
import re
import sys
from collections import Counter, defaultdict

NAME_RE = re.compile(r"^(\d{4})-.+\.patch$")
FROM_RE = re.compile(r"^From [0-9a-f]{40} Mon Sep 17 00:00:00 2001$")
SUBJECT_RE = re.compile(r"^Subject: \[PATCH(?: (\d+)/(\d+))?\]")
COMPAT_RE = re.compile(r'^([+-])\s*(?:\{\s*)?\.compatible\s*=\s*"([^"]+)"')
INCLUDE_RE = re.compile(r'^\+\s*#include "([^"]+)"')
CREATE_RE = re.compile(r"^\s*create mode \d+ (.+)$")
HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
GATE_RE = re.compile(
    r"^(?:diff --git [ab]/|rename (?:from|to) |copy (?:from|to) |"
    r"(?:---|\+\+\+) [ab]/)"
    r"(\.github/|scripts/(?:check[-_]|ci/|checkpatch\.pl$|"
    r"get_maintainer\.pl$)|tools/check)", re.M)
MODE_RE = re.compile(
    r"^(?:new file mode|deleted file mode|old mode|new mode|"
    r" create mode) (\d+)", re.M)
DIFFSTAT_RE = re.compile(
    r"^\s*(\d+) files? changed(?:, (\d+) insertions?\(\+\))?"
    r"(?:, (\d+) deletions?\(-\))?\s*$")


def validate(entries, series, sha_entries, quarantine=frozenset()):
    # Quarantined patches (QUARANTINE.txt): on disk, never in series;
    # excluded from contiguity/header/compat/include checks, but a
    # quarantined name in series/SHA is an error.
    """entries: list[(name, bytes)] on disk. series: list[str].
    sha_entries: dict name->hexdigest from SHA256SUMS.
    Returns (errors, warnings) as lists of strings."""
    errors, warnings = [], []
    quarantine = list(quarantine)
    qset = set(quarantine)
    on_disk = [n for n, _ in entries]
    if len(on_disk) != len(set(on_disk)):
        errors.append("DUP-FILE duplicate patch filename on disk")
    for n, c in sorted(Counter(quarantine).items()):
        if c > 1:
            errors.append(f"QUARANTINE-DUP {n} listed {c}x")
    for n in sorted(qset):
        if not NAME_RE.match(n):
            errors.append(f"QUARANTINE-BADNAME {n}")
        if n not in on_disk:
            errors.append(f"QUARANTINE-MISSING {n} listed, not on disk")
        if n in sha_entries:
            errors.append(f"QUARANTINE-IN-SHA {n}")
    names = [n for n, _ in entries if n not in qset]
    entries = [(n, b) for n, b in entries if n not in qset]
    for n in sorted(set(series) & qset):
        errors.append(f"QUARANTINE-IN-SERIES {n}")
    if not names:
        errors.append("EMPTY-SERIES no patches in series")
    series_prefixes = {int(m.group(1)) for n in names
                       if (m := NAME_RE.match(n))}
    for n in sorted(qset):
        m = NAME_RE.match(n)
        if m and int(m.group(1)) in series_prefixes:
            errors.append(
                f"QUARANTINE-PREFIX-COLLISION {n} prefix "
                f"{m.group(1)} already in series")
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
        elif lines[0].split()[1] == "0" * 40:
            warnings.append(f"PLACEHOLDER-FROM {n}: all-zero From sha")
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
        diff_at = next((i for i, l in enumerate(lines)
                        if l.startswith("diff --git ")), None)
        sep_at = lines.index("---") if "---" in lines else None
        if sep_at is None or (diff_at is not None and sep_at > diff_at):
            errors.append(f"HEADER {n}: no '---' separator before diff")
            sep_at = diff_at if diff_at is not None else len(lines)
        if not any(l.startswith("Signed-off-by: ")
                   for l in lines[:sep_at]):
            errors.append(f"HEADER {n}: no Signed-off-by before '---'")
        if diff_at is None:
            errors.append(f"HEADER {n}: no diff")
        elif not any(l.startswith("@@ ") for l in lines):
            errors.append(f"EMPTY-DIFF {n}: diff sem hunk")
        if GATE_RE.search(texts[n]):
            errors.append(f"GATE-SELF-MODIFY {n}: patch toca "
                          ".github/scripts-check/ci/tools-check")
        for mode in sorted(set(MODE_RE.findall(texts[n]))):
            if mode != "100644":
                errors.append(f"BAD-MODE {n}: mode {mode} (so 100644)")
        for l in lines:
            if l.startswith("diff --git "):
                for tok in l.split()[2:]:
                    path = tok[2:] if tok[:2] in ("a/", "b/") else tok
                    if path.startswith("/") or ".." in path.split("/"):
                        errors.append(f"BAD-PATH {n}: {tok}")

    # 4b. diffstat vs actual hunk counts (warning only)
    for n in sorted(names):
        ins = dele = 0
        rem_old = rem_new = 0
        stat = None
        for l in texts[n].splitlines():
            m = DIFFSTAT_RE.match(l)
            if m and stat is None:
                stat = (int(m.group(2) or 0), int(m.group(3) or 0))
            hm = HUNK_RE.match(l)
            if hm:
                rem_old = int(hm.group(2) or 1)
                rem_new = int(hm.group(4) or 1)
                continue
            if (rem_old or rem_new) and l[:1] in ("+", "-", " "):
                if l.startswith("+"):
                    ins += 1
                    rem_new -= 1
                elif l.startswith("-"):
                    dele += 1
                    rem_old -= 1
                else:
                    rem_old -= 1
                    rem_new -= 1
        if stat is None:
            warnings.append(f"NO-DIFFSTAT {n}")
        elif stat != (ins, dele):
            warnings.append(
                f"DIFFSTAT-MISMATCH {n}: says {stat[0]}/{stat[1]}, "
                f"hunks are {ins}/{dele} (hand-edited?)")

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
                parts = l.split(None, 1)
                if len(parts) != 2 or not re.fullmatch(
                        r"[0-9a-f]{64}", parts[0]):
                    raise ValueError(f"malformed SHA256SUMS line: {l!r}")
                n = parts[1].strip().lstrip("*")
                if n in sha:
                    raise ValueError(f"duplicate SHA256SUMS entry: {n}")
                sha[n] = parts[0]
    quarantine = []
    q_file = d / "QUARANTINE.txt"
    if q_file.exists():
        for l in q_file.read_text().splitlines():
            tok = l.split("#", 1)[0].strip().split()
            if tok and tok[0].endswith(".patch"):
                quarantine.append(tok[0])
    return entries, series, sha, quarantine


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    quiet = "--quiet-warnings" in argv
    try:
        entries, series, sha, quarantine = load_dir(
            [a for a in argv[1:] if not a.startswith("--")][0])
    except (OSError, ValueError) as exc:
        print(f"FAIL LOAD {exc}")
        return 1
    errors, warnings = validate(entries, series, sha, quarantine)
    if not quiet:
        for w in warnings:
            print(f"WARN {w}")
    for e in errors:
        print(f"FAIL {e}")
    print(f"{'FAIL' if errors else 'PASS'}: "
          f"{len(entries) - len(set(quarantine) & {n for n, _ in entries})} "
          f"patches, series={len(series)}, sha={len(sha)}, "
          f"quarantine={len(quarantine)}, "
          f"errors={len(errors)}, warnings={len(warnings)}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
