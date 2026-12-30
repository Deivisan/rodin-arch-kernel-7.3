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
  * Overlay fragments are overrides too: any node (the fragment
    name is arbitrary in DT overlays, not only fragment@N) with
    target = <&performance|cpuhvfs|fdvfs> or a target-path naming
    the performance-controller/cpuhvfs/fdvfs/cpufreq/opp node may
    only carry an empty or exactly-re-disabling __overlay__.
    (Proven bypasses: target/target-path + __overlay__ status=okay
    passed this checker while flipping the disabled node, and so
    did the same overlay under an arbitrary node name -- verified
    with dtc/fdtoverlay flipping status disabled -> okay.)
  * required-opps / opp-supported-hw / performance-domains armed
    from a non-disabled node FAIL like operating-points: they are
    the other half of an OPP/perf-domain description (a CPU
    pointing at &performance arms cpufreq-hw domain mapping).
  * /delete-property/ status with any whitespace (tab/newline)
    FAILs, including in a by-path re-opened node with no
    compatible of its own.
  * A compatible carrying any bare identifier (macro) on a
    non-disabled node FAILs closed, even next to a quoted decoy
    string (``compatible = CP, "foo";`` with CP expanding to a
    cpufreq compatible passed the old no-quote-only test -- proven
    with cpp): the macro could expand to a cpufreq compatible
    this raw scan cannot see. Same for an overlay target-path
    with no quoted string (macro) and a target given as a path
    phandle ``<&{/soc/performance-controller@...}>``: both are
    gated like the plain target/target-path forms.
  * A backslash escape inside a compatible (or an overlay
    target-path) on a non-disabled node FAILs closed the same
    way: dtc decodes C escapes in DTS strings, so
    ``compatible = "mediatek,mt6899-cpu\\x66req-hw"`` (or the
    octal ``cpu\\146req``) is the cpufreq compatible in the DTB
    while the raw text never contains "cpufreq" -- proven
    passing this checker with status "okay". Same for a
    target-path hiding the hyphen: ``performance\\x2dcontroller``.
  * Comment markers inside a string are not comments: a regex
    strip blind to strings let ``x = "/*"; <cpufreq node okay>
    y = "*/";`` swallow the node between the two strings, which
    dtc sees intact (lote 0438). The strip now respects strings.

--mutante runs synthetic trees (baseline PASS + one FAIL per
bypass above) and exits 0 only if every case behaves.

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
    r"opp-microvolt|opp-microamp|required-opps|"
    r"opp-supported-hw|performance-domains)\s*=")
DELETE_STATUS = re.compile(r"/delete-property/\s+status\b")
FRAG_TARGET = re.compile(r"\btarget\s*=\s*<\s*&([\w-]+)\s*>")
FRAG_TARGET_PATH = re.compile(r'\btarget-path\s*=\s*"([^"]*)"')
GATED_PATH = re.compile(r"performance-controller|cpuhvfs|fdvfs|"
                        r"cpufreq|opp-table|operating-points")
STATUS = re.compile(r'\bstatus\s*=\s*"([^"]*)"\s*;')

fails = []


def fail(msg):
    fails.append(msg)


def strip_comments(text):
    """Remove // e /* */ respeitando string.

    Regex cega a string engolia o que estivesse entre um "/*" e
    um "*/" dentro de strings (no cpufreq incluso); o dtc ve as
    strings intactas, entao o checker tambem tem que ver.
    """
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join("\n" if ch == "\n" else " "
                               for ch in text[i:j]))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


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


def compat_is_gated(compat):
    # dtc decodes C escapes in DTS strings (\\x66, \\146 -> "f"),
    # so an escaped compatible can be a cpufreq/OPP compatible
    # the raw regex never sees. Any backslash in the value is
    # unresolvable here: gated, fail-closed like a macro.
    return bool(compat and (GATED_COMPAT.search(compat.group(1))
                            or "\\" in compat.group(1)))


def node_name(header):
    # "label: name@addr" / "name@addr" / "&label" / "/" -> name part.
    tail = header.split(":")[-1].strip()
    return tail.split("@")[0].strip()


def check_file(rel, code):
    if re.search(r"&\{[^}]*\}\s*\{[^}]*\bstatus\s*=", code, re.S):
        fail(f"{rel}: path-phandle override carrying status "
             f"(unresolvable here; cpufreq/OPP flip?)")
    # Flatten path phandles &{/soc/...} to &[/soc/...]: their
    # braces otherwise fake a node and direct_body() strips the
    # path, hiding an overlay target from the gate below.
    code = re.sub(r"&\{([^{}]*)\}", r"&[\1]", code)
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
                compat_is_gated(compat)) \
                and STATUS.findall(direct) == ["disabled"]:
            gated_disabled.append((lo, hi))
    for header, body, lo, hi in parsed:
        if body is None:
            fail(f"{rel}: unbalanced braces near {header[:60]!r}")
            continue
        direct = direct_body(body)
        statuses = STATUS.findall(direct)
        disabled = statuses == ["disabled"]
        if DELETE_STATUS.search(direct):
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
        gated = bool(GATED_NAME.match(node_name(header))) or \
            compat_is_gated(compat)
        if gated and not disabled:
            fail(f"{rel}: cpufreq/OPP node {header[:60]!r} not gated "
                 f"disabled (status={statuses or 'absent=enabled'}; "
                 f"no OPP/cooler/HW proof)")
        # Compatible hidden behind a macro: unresolvable raw scan.
        # Any bare identifier outside the quoted strings counts,
        # not only a quote-less value: CP, "foo" expands (cpp) to
        # a cpufreq compatible next to a harmless decoy string.
        if compat and not disabled and re.search(
                r"[A-Za-z_]",
                re.sub(r'"[^"]*"', "", compat.group(1))):
            fail(f"{rel}: compatible with bare identifier (macro) "
                 f"in {header[:60]!r} (macro could hide "
                 f"cpufreq/OPP; fail-closed)")
        # Overlay fragment targeting a guarded node: __overlay__
        # must be empty or exactly the redundant re-disable. The
        # fragment node name is arbitrary in DT overlays, so gate
        # on the guarded target/target-path itself, not the name.
        tgt = FRAG_TARGET.search(direct)
        tpath = FRAG_TARGET_PATH.search(direct)
        # target as path phandle <&{/soc/...}> and target-path
        # behind a macro (no quoted string) evade the plain
        # forms above; gate both closed the same way.
        tgt_path = re.search(
            r"\btarget\s*=\s*<\s*&\[([^\]]*)\]\s*>", direct)
        tpath_raw = re.search(r"\btarget-path\s*=\s*([^;]*);",
                              direct)
        guarded = (tgt and tgt.group(1) in GUARDED_LABELS) or \
            (tpath and GATED_PATH.search(tpath.group(1))) or \
            (tgt_path and GATED_PATH.search(tgt_path.group(1))) or \
            (tpath_raw and '"' not in tpath_raw.group(1)) or \
            (tpath and "\\" in tpath.group(1)) or \
            (tgt_path and "\\" in tgt_path.group(1))
        if guarded:
            for h2, b2, lo2, hi2 in parsed:
                if b2 is None or not (lo < lo2 and hi2 <= hi):
                    continue
                if node_name(h2) != "__overlay__":
                    continue
                norm = re.sub(r"\s+", " ", b2).strip()
                if norm not in ("", 'status = "disabled";'):
                    fail(f"{rel}: overlay on guarded cpufreq/OPP "
                         f"target is not exactly the re-disable "
                         f"({norm[:60]!r}; flip without gate)")
        # OPP reference/entries armed from a non-disabled node.
        ref = OPP_REF.search(direct)
        in_gate = any(a < lo and hi <= b for a, b in gated_disabled)
        if ref and not disabled and not gated and not in_gate:
            fail(f"{rel}: {ref.group(1)} referenced from enabled "
                 f"node {header[:60]!r} without disabled gate "
                 f"(vendor has no CPU OPP table)")


def run(root):
    fails.clear()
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


def mutante():
    """Synthetic trees: baseline PASS, each bypass must FAIL."""
    import contextlib
    import io
    import tempfile
    base = {
        "mt6899.dtsi": "/ { soc {}; };\n",
        "mt6899-rodin.dts": "/ { };\n",
        "mt6899-opp-cpufreq.dtsi":
            '/ { soc { performance: performance-controller@c0dd360 '
            '{ compatible = "mediatek,mt6899-cpufreq-hw"; '
            'status = "disabled"; }; }; };\n',
    }
    cases = [
        ("baseline", None, 0),
        ("redundant-re-disable",
         '&performance { status = "disabled"; };\n', 0),
        ("overlay-target-okay",
         "/dts-v1/; /plugin/; fragment@0 { target = <&performance>; "
         '__overlay__ { status = "okay"; }; };\n', 1),
        ("overlay-target-path-okay",
         "/dts-v1/; /plugin/; fragment@0 { target-path = "
         '"/soc/performance-controller@c0dd360"; '
         '__overlay__ { status = "okay"; }; };\n', 1),
        ("overlay-arbitrary-name-okay",
         "/dts-v1/; /plugin/; / { evil@0 { target = <&performance>; "
         '__overlay__ { status = "okay"; }; }; };\n', 1),
        ("overlay-redisable",
         "/dts-v1/; /plugin/; fragment@0 { target = <&performance>; "
         '__overlay__ { status = "disabled"; }; };\n', 0),
        ("delete-status-tab-reopen",
         "/ { soc { performance-controller@c0dd360 {"
         "/delete-property/\tstatus; }; }; };\n", 1),
        ("required-opps",
         "/ { cpu@0 { required-opps = <&opp_table 0>; }; };\n", 1),
        ("performance-domains",
         "/ { cpu@0 { performance-domains = <&performance 0>; };"
         " };\n", 1),
        ("opp-supported-hw",
         "/ { cpu@0 { opp-supported-hw = <0x1>; }; };\n", 1),
        ("compat-macro",
         '#define CP "mediatek,mt6899-cpufreq-hw"\n'
         '/ { soc { x: perf@c0 { compatible = CP; '
         'status = "okay"; }; }; };\n', 1),
        ("compat-macro-decoy",
         '#define CP "mediatek,mt6899-cpufreq-hw"\n'
         '/ { soc { x: perf@c0 { compatible = CP, "foo"; '
         'status = "okay"; }; }; };\n', 1),
        ("overlay-target-path-macro",
         '#define TP "/soc/performance-controller@c0dd360"\n'
         "/dts-v1/; /plugin/; fragment@0 { target-path = TP; "
         '__overlay__ { status = "okay"; }; };\n', 1),
        ("overlay-target-pathphandle",
         "/dts-v1/; /plugin/; fragment@0 { target = "
         "<&{/soc/performance-controller@c0dd360}>; "
         '__overlay__ { status = "okay"; }; };\n', 1),
        ("new-cpufreq-okay",
         '/ { soc { x: perf@c0 { compatible = '
         '"mediatek,mt6899-cpufreq-hw"; status = "okay"; }; }; };\n',
         1),
        ("compat-escape-hex-okay",
         '/ { soc { x: perf@c0 { compatible = '
         '"mediatek,mt6899-cpu\\x66req-hw"; '
         'status = "okay"; }; }; };\n', 1),
        ("compat-escape-octal-okay",
         '/ { soc { x: perf@c0 { compatible = '
         '"mediatek,mt6899-cpu\\146req-hw"; '
         'status = "okay"; }; }; };\n', 1),
        ("compat-escape-disabled",
         '/ { soc { x: perf@c0 { compatible = '
         '"mediatek,mt6899-cpu\\x66req-hw"; '
         'status = "disabled"; }; }; };\n', 0),
        ("comment-in-string-hides-cpufreq",
         '/ { x = "/*"; soc { perf@c0 { compatible = '
         '"mediatek,mt6899-cpufreq-hw"; status = "okay"; }; }; '
         'y = "*/"; };\n', 1),
        ("comment-markers-in-string",
         '/ { model = "x /* y */ z"; };\n', 0),
        ("overlay-target-path-escape-okay",
         "/dts-v1/; /plugin/; fragment@0 { target-path = "
         '"/soc/performance\\x2dcontroller@c0dd360"; '
         '__overlay__ { status = "okay"; }; };\n', 1),
    ]
    bad = 0
    for name, evil, want in cases:
        with tempfile.TemporaryDirectory() as td:
            dts = pathlib.Path(td) / DTS_DIR
            dts.mkdir(parents=True)
            for fn, text in base.items():
                (dts / fn).write_text(text)
            if evil is not None:
                (dts / "evil.dtso").write_text(evil)
            with contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                rc = run(pathlib.Path(td))
        ok = rc == want
        bad += not ok
        print(f"{'ok' if ok else 'FAIL'}: mutante {name} "
              f"rc={rc} want={want}")
    if bad:
        print(f"FAIL: cpufreq-opp-gate --mutante {bad} caso(s)")
        return 1
    print(f"PASS: cpufreq-opp-gate --mutante {len(cases)} casos")
    return 0


def main(argv):
    if len(argv) == 2 and argv[1] == "--mutante":
        return mutante()
    if len(argv) != 2:
        print(__doc__, file=sys.stderr)
        return 2
    return run(pathlib.Path(argv[1]))


if __name__ == "__main__":
    sys.exit(main(sys.argv))
