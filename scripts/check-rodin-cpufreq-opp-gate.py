#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Enablement gate for MT6899 CPU OPP / cpufreq nodes, rodin 7.3.

NAO-FLASHABLE, HW=0. Source consistency only; no hardware claim.

Why this exists next to check-rodin-cpufreq-cooling.py: that checker
pins the known fragment (mt6899-opp-cpufreq.dtsi, 7/7 disabled),
the guarded-label re-disable set in the board DTS and zero invented
OPP properties. It does not gate a *new* node: a fresh
``performance-controller@... { compatible = "mediatek,mt6899-cpufreq-hw";
status = "okay"; };`` (or one with no status at all, which DT treats
as enabled) under any other label/name, in any mediatek DTS/DTSI/DTSO,
passes it while ARM_MEDIATEK_CPUFREQ_HW=m would probe with zero OPP,
zero cooler and zero HW measurement. The vendor ships no CPU
operating-points table (frequency/voltage belong to the cpufreq-hw
firmware), so no OPP/cpufreq enablement has proof today.

Contract (fail-closed; flip only with HW measurement + explicit
Deivison OK, updating this checker in the same change):
  * Expected files must exist: mt6899.dtsi, mt6899-rodin.dts and
    mt6899-opp-cpufreq.dtsi under arch/arm64/boot/dts/mediatek/.
    Missing file, missing DTS dir or zero scanned files: FAIL.
  * Every node (any label/name, any scanned file, recursively)
    whose direct compatible matches cpufreq / operating-points-v2 /
    mediatek,fdvfs, or whose node name is opp-table*/operating-points*,
    must carry exactly one direct ``status = "disabled";``.
    status "okay"/"ok", absent status (DT default = enabled),
    duplicate status and /delete-property/ status all FAIL.
  * operating-points(-v2) / opp-table referenced from a node that
    is not itself explicitly disabled FAILs: a CPU node pointing at
    an OPP table arms cpufreq-dt style scaling with invented or
    unproven Hz/uV pairs. opp-hz/opp-microvolt/opp-microamp outside
    a disabled node FAIL the same way.
  * Overrides of the known cpufreq labels (&performance, &cpuhvfs,
    &fdvfs) must be exactly the redundant re-disable; a path-phandle
    override carrying status is unresolvable here and FAILs closed.

Usage: check-rodin-cpufreq-opp-gate.py <root>
Exit: 0 PASS, 1 FAIL, 2 usage/IO.
"""
import pathlib
import re
import sys

DTS_DIR = "arch/arm64/boot/dts/mediatek"
EXPECTED = [f"{DTS_DIR}/mt6899.dtsi",
            f"{DTS_DIR}/mt6899-rodin.dts",
            f"{DTS_DIR}/mt6899-opp-cpufreq.dtsi"]
GUARDED_LABELS = ("performance", "cpuhvfs", "fdvfs")
GATED_COMPAT = re.compile(
    r"cpufreq|operating-points-v2|mediatek,fdvfs", re.I)
GATED_NAME = re.compile(r"^(opp-table|operating-points)([-@].*)?$")
OPP_REF = re.compile(
    r"\b(operating-points(-v2)?|opp-table[\w-]*|opp-hz|"
    r"opp-microvolt|opp-microamp)\s*=")
STATUS = re.compile(r'\bstatus\s*=\s*"([^"]*)"\s*;')

fails = []


def fail(msg):
    fails.append(msg)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/",
                  lambda m: "\n" * m.group(0).count("\n"),
                  text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def direct_body(body):
    """Body with nested { ... } blocks removed (direct props only)."""
    out, depth = [], 0
    for ch in body:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 0:
            out.append(ch)
    return "".join(out)


def nodes(code):
    """Yield (header, full_body) for every brace block, brace-matched."""
    for m in re.finditer(r"\{", code):
        start = max(code.rfind(";", 0, m.start()),
                    code.rfind("{", 0, m.start()),
                    code.rfind("}", 0, m.start())) + 1
        header = code[start:m.start()].strip()
        depth, i = 1, m.end()
        while i < len(code) and depth:
            depth += {"{": 1, "}": -1}.get(code[i], 0)
            i += 1
        if depth:
            yield header, None, m.start(), i  # unbalanced: fail closed
        else:
            yield header, code[m.end():i - 1], m.start(), i


def node_name(header):
    # "label: name@addr" / "name@addr" / "&label" / "/" -> name part.
    tail = header.split(":")[-1].strip()
    return tail.split("@")[0].strip()


def check_file(rel, code):
    if re.search(r"&\{[^}]*\}\s*\{[^}]*\bstatus\s*=", code, re.S):
        fail(f"{rel}: path-phandle override carrying status "
             f"(unresolvable here; cpufreq/OPP flip?)")
    parsed = list(nodes(code))
    # Spans of gated nodes explicitly disabled: children (opp-*)
    # inside them inherit the gate.
    gated_disabled = []
    for header, body, lo, hi in parsed:
        if body is None:
            continue
        direct = direct_body(body)
        compat = re.search(r'\bcompatible\s*=\s*([^;]*);', direct)
        if (GATED_NAME.match(node_name(header)) or
                (compat and GATED_COMPAT.search(compat.group(1)))) \
                and STATUS.findall(direct) == ["disabled"]:
            gated_disabled.append((lo, hi))
    for header, body, lo, hi in parsed:
        if body is None:
            fail(f"{rel}: unbalanced braces near {header[:60]!r}")
            continue
        direct = direct_body(body)
        statuses = STATUS.findall(direct)
        disabled = statuses == ["disabled"]
        if "/delete-property/ status" in direct:
            fail(f"{rel}: /delete-property/ status in "
                 f"{header[:60]!r} (re-enables by removing disabled)")
        # Known cpufreq label override: exact re-disable only.
        m = re.fullmatch(r"&([\w-]+)", header)
        if m and m.group(1) in GUARDED_LABELS:
            if re.sub(r"\s+", " ", body).strip() != \
                    'status = "disabled";':
                fail(f"{rel}: &{m.group(1)} override is not exactly "
                     f"the re-disable (cpufreq flip without gate)")
            continue
        compat = re.search(r'\bcompatible\s*=\s*([^;]*);', direct)
        gated = bool(GATED_NAME.match(node_name(header))) or bool(
            compat and GATED_COMPAT.search(compat.group(1)))
        if gated and not disabled:
            fail(f"{rel}: cpufreq/OPP node {header[:60]!r} not gated "
                 f"disabled (status={statuses or 'absent=enabled'}; "
                 f"no OPP/cooler/HW proof)")
        # OPP reference/entries armed from a non-disabled node.
        ref = OPP_REF.search(direct)
        in_gate = any(a < lo and hi <= b for a, b in gated_disabled)
        if ref and not disabled and not gated and not in_gate:
            fail(f"{rel}: {ref.group(1)} referenced from enabled "
                 f"node {header[:60]!r} without disabled gate "
                 f"(vendor has no CPU OPP table)")


def main(argv):
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    root = pathlib.Path(argv[1])
    if not root.is_dir():
        print(f"FAIL: root not a directory: {root}", file=sys.stderr)
        return 1
    for rel in EXPECTED:
        if not (root / rel).is_file():
            fail(f"missing expected file: {rel}")
    dts_dir = root / DTS_DIR
    files = []
    if dts_dir.is_dir():
        for pat in ("*.dts", "*.dtsi", "*.dtso"):
            files += sorted(dts_dir.rglob(pat))
    if not files:
        fail(f"no DTS/DTSI/DTSO under {DTS_DIR} (fail-closed)")
    for path in files:
        rel = str(path.relative_to(root))
        try:
            code = strip_comments(path.read_text(errors="strict"))
        except (OSError, UnicodeDecodeError) as exc:
            fail(f"{rel}: unreadable ({exc})")
            continue
        check_file(rel, code)
    if fails:
        for msg in fails:
            print(f"FAIL: {msg}", file=sys.stderr)
        return 1
    print(f"PASS: cpufreq-opp-gate ({len(files)} DTS files, "
          f"0 cpufreq/OPP node enabled, expected 3/3 present)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
