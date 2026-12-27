#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed audit of the mt6899 DTS include graph.

NAO-FLASHABLE, HW=0.  Starting from mt6899-rodin.dts, verify:
  * every quoted local #include resolves to a file in the dts dir;
  * no file is included more than once in the closure (a second
    include would duplicate every node/label it defines);
  * no .dtsi in the dir is orphaned (present but never included) --
    an orphan either is dead weight or, worse, a duplicate copy of
    nodes that already live in an included fragment (the former
    mt6899-apu-iommu-power.dtsi duplicated apu_iommu0/1 from
    mt6899-iommu-smi.dtsi; including it would not compile);
  * no label is defined twice across the closure;
  * apu_iommu0/apu_iommu1 are defined exactly once, disabled;
  * status = "okay" occurs exactly once in the closure (uart0 in
    mt6899-rodin.dts); everything else stays disabled;
  * include context matches fragment form: a ROOT fragment
    (/ { ... } or &label { ... }) is included only at brace
    depth 0, a BARE fragment (loose nodes) only at depth >= 1
    (inside / or /soc).  Moving a ROOT fragment inside soc{}
    would silently nest /soc/soc/... with every child still
    disabled and the okay census unchanged; a BARE fragment at
    the root would land outside the soc simple-bus/ranges.

Usage: check-mt6899-dtsi-includes.py [dts-dir]
Exit 0 = PASS, 1 = FAIL (any doubt fails closed).
"""
import re
import sys
from pathlib import Path

INCLUDE_RE = re.compile(r'^\s*#\s*include\s+"([^"]+)"', re.M)
LABEL_RE = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:\s*[A-Za-z0-9_@.,+\-]+\s*\{", re.M)
OKAY_RE = re.compile(r'status\s*=\s*"(?:okay|ok)"\s*;')
BLOCK_COMMENT_RE = re.compile(r"/\*.*?\*/", re.S)
LINE_COMMENT_RE = re.compile(r"//[^\n]*")


def strip_comments(text):
    return LINE_COMMENT_RE.sub("", BLOCK_COMMENT_RE.sub("", text))


def fragment_form(text):
    """ROOT if the fragment opens / { or &label {, else BARE."""
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            if stripped.startswith("/ {") or stripped.startswith("&"):
                return "ROOT"
            return "BARE"
    return None


def check_include_context(texts, errors):
    for name, text in sorted(texts.items()):
        depth = 0
        for lineno, line in enumerate(text.splitlines(), 1):
            match = INCLUDE_RE.match(line)
            if match and match.group(1) in texts:
                form = fragment_form(texts[match.group(1)])
                if form == "ROOT" and depth != 0:
                    errors.append(
                        f"include-context: {name}:{lineno} includes "
                        f"ROOT fragment {match.group(1)} at brace "
                        f"depth {depth}, want 0 (would nest nodes, "
                        f"e.g. /soc/soc/)")
                elif form == "BARE" and depth == 0:
                    errors.append(
                        f"include-context: {name}:{lineno} includes "
                        f"BARE fragment {match.group(1)} at brace "
                        f"depth 0, want >= 1 (inside / or /soc)")
                elif form is None:
                    errors.append(
                        f"include-context: {match.group(1)} has no "
                        f"node form (fail-closed)")
            bare = re.sub(r'"[^"]*"', '""', line)
            depth += bare.count("{") - bare.count("}")
        if depth != 0:
            errors.append(
                f"include-context: {name} ends at brace depth "
                f"{depth}, want 0 (unbalanced, fail-closed)")


def main(argv):
    if len(argv) > 2:
        print("FAIL: usage: check-mt6899-dtsi-includes.py [dts-dir]",
              file=sys.stderr)
        return 1
    if len(argv) == 2:
        dtsdir = Path(argv[1])
    else:
        dtsdir = (Path(__file__).resolve().parent.parent
                  / "arch/arm64/boot/dts/mediatek")
    entry = dtsdir / "mt6899-rodin.dts"
    if not entry.is_file():
        print(f"FAIL: entry DTS missing: {entry}", file=sys.stderr)
        return 1

    errors = []
    counts = {}          # filename -> times included (entry counts once)
    texts = {}           # filename -> comment-stripped text
    stack = [entry.name]
    counts[entry.name] = 1
    while stack:
        name = stack.pop()
        path = dtsdir / name
        if not path.is_file():
            errors.append(f"include does not resolve: {name}")
            continue
        if name in texts:
            continue
        text = strip_comments(path.read_text())
        if "/include/" in text:
            errors.append(f"{name}: /include/ bypass "
                          f"(fail-closed, unused today)")
        texts[name] = text
        for inc in INCLUDE_RE.findall(text):
            if "/" in inc:
                errors.append(f"{name}: non-local include {inc!r} "
                              "not audited, fail closed")
                continue
            counts[inc] = counts.get(inc, 0) + 1
            stack.append(inc)

    for name, n in sorted(counts.items()):
        if n > 1:
            errors.append(f"duplicate include: {name} included {n}x")

    on_disk = {p.name for p in dtsdir.glob("*.dtsi")}
    for name in sorted(p.name for p in dtsdir.glob("*.dtso")):
        errors.append(f"overlay .dtso not audited: {name} "
                      f"(fail-closed)")
    for name in sorted(on_disk - set(texts)):
        errors.append(f"orphan fragment never included: {name}")
    for name in sorted(set(texts) - on_disk - {entry.name}):
        if not name.endswith(".dtsi"):
            errors.append(f"included file is not a .dtsi: {name}")

    check_include_context(texts, errors)

    labels = {}
    for name, text in texts.items():
        for label in LABEL_RE.findall(text):
            labels.setdefault(label, []).append(name)
    for label, files in sorted(labels.items()):
        if len(files) > 1:
            errors.append(f"duplicate label {label}: {sorted(files)}")

    for label in ("apu_iommu0", "apu_iommu1"):
        files = labels.get(label, [])
        if len(files) != 1:
            errors.append(f"{label} defined {len(files)}x, want exactly 1")
            continue
        m = re.search(rf"\b{label}\s*:[^{{]*\{{(.*?)\}};",
                      texts[files[0]], re.S)
        if not m or 'status = "disabled";' not in m.group(1):
            errors.append(f"{label} in {files[0]} is not disabled")

    okay = [(name, len(OKAY_RE.findall(text)))
            for name, text in texts.items() if OKAY_RE.search(text)]
    if okay != [(entry.name, 1)]:
        errors.append(f'status="okay" occurrences {okay}, '
                      f"want exactly 1 in {entry.name} (uart0)")

    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1
    print(f"PASS: {len(texts)} files in include closure, "
          f"{len(on_disk)} .dtsi on disk, 0 orphans, 0 duplicate "
          f"includes, {len(labels)} labels unique, apu_iommu0/1 "
          'disabled once each, exactly 1 status="okay" (uart0)')
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
