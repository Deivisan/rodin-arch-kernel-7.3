#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: MT6368 rail consumers (rodin/MT6899, 7.3).

NAO-FLASHABLE, HW=0.  Rules, all must hold or exit 1 with FAIL:
 1. Exactly the 23 known mt6368_* regulator labels are defined, once
    each, in the series DTS under arch/arm64/boot/dts/mediatek/
    (*.dts(i)/.dtso, every file, not only mt6899*); regulator-name,
    when present, equals the label and the merged
    regulator-min/max-microvolt values (definition + every &rail
    override; include order is not modelled, so every min must be
    <= every max -- a per-block check let a split override invert
    the range, and a decimal-only regex let hex/expression values
    skip the check entirely) satisfy min <= max, each a single
    decimal/hex cell <= 20 V, no duplicate prop in one block and
    no /delete-property/ of name/min/max.  Standalone *-shape.dts
    staging files
    (separate dtc translation units: not #included by any scanned
    file and not named in Makefile/Makefile.rodin) may carry stub
    definitions of known rails so their phandles resolve standalone;
    a stub of an unknown rail, or the same rail stubbed twice in one
    shape, fails.  A *-shape.dts that is included or built is series
    DTS again, duplicates included -- renaming cannot mask a rail.
 2. No dangling reference: every &mt6368_* phandle (comments stripped)
    resolves to a defined label in the same translation unit (series
    refs to series definitions or &mt6368 itself; shape refs to a
    stub in that same shape file).
 3. Every regulator-always-on / regulator-boot-on occurrence must sit
    directly in a &mt6368_<rail> override or rail definition block
    (brace-matched; a stray one anywhere else fails, even if another
    rail in the same file is attributed) and is rejected unless
    docs/power/mt6368-rail-consumers.md carries a proof line
    `always-on-proof: <rail> <evidence, >=3 words>` for that rail AND
    the rail has a real -supply consumer in a node that is not
    status="disabled" (a disabled consumer never probes, so it does
    not stop the regulator core from disabling the rail).  Vendor
    always-on (VUSB/VANT18, SX9373/VRF18_AIF) is not proof.  A
    consumer that only exists in a *-shape.dts never counts (it does
    not ship in the series DTB), and always/boot-on inside a shape
    stub is rejected outright, proof or not: promoting the shape
    must not smuggle an always-on rail into the series.
 4. Every rail without such an enabled consumer must have exactly one
    registered decision row in the map doc:
        | mt6368_<rail> | ... | decision: <token> | ... |
    token in {keep-disabled-no-consumer, future-consumer:<name>,
              board-constraint-only, vendor-always-on-dropped},
    <name> non-empty.  Duplicate rows and rows for unknown rails
    fail.  A board override (&rail { regulator-min/max }) is a
    constraint, NOT a consumer, and does not satisfy this rule.
 5. &spmi and &mt6368 stay status = "disabled": every status
    assignment to those nodes in every scanned file must be
    "disabled" (a later status="okay" override wins in DTS, so one
    disabled block does not excuse another), /delete-property/
    status on them fails, and mt6899-rodin.dts must carry the
    explicit disabled override for both.  While no regulator driver
    is ported/measured, a flip risks regulator_init_complete()
    disabling every consumer-less rail the bootloader left on.

Usage: check-rodin-mt6368-rail-consumers.py [repo-root]
"""
import re
import sys
from pathlib import Path

EXPECTED = {
    "mt6368_vbuck1", "mt6368_vbuck2", "mt6368_vbuck3", "mt6368_vbuck4",
    "mt6368_vbuck5", "mt6368_vbuck6", "mt6368_vusb", "mt6368_vaux18",
    "mt6368_vrf13_aif", "mt6368_vrf18_aif", "mt6368_vant18",
    "mt6368_vibr", "mt6368_vio28", "mt6368_vfp", "mt6368_vtp",
    "mt6368_vmch", "mt6368_vmc", "mt6368_vaud18", "mt6368_vcn33_1",
    "mt6368_vcn33_2", "mt6368_vefuse", "mt6368_vmch_eint_high",
    "mt6368_vmch_eint_low",
}
DECISIONS = ("keep-disabled-no-consumer", "board-constraint-only",
             "vendor-always-on-dropped")


def strip_comments(text):
    """Remove /* */ and // comments, respecting double-quoted strings."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


class Frame:
    __slots__ = ("header", "file", "parent", "props")

    def __init__(self, header, file, parent):
        self.header = " ".join(header.split())
        self.file = file
        self.parent = parent
        self.props = []

    def label(self):
        m = re.match(r"([a-z0-9_]+)\s*:", self.header)
        return m.group(1) if m else None

    def ref(self):
        m = re.match(r"&([a-z0-9_]+)$", self.header)
        return m.group(1) if m else None

    def status(self):
        for p in self.props:
            m = re.match(r'status\s*=\s*"([^"]*)"$', p)
            if m:
                return m.group(1)
        return None

    def chain_disabled(self):
        f = self
        while f is not None:
            if f.status() == "disabled":
                return True
            f = f.parent
        return False


def parse_frames(text, fname):
    """Brace-matched block parse; returns (frames, unbalanced_bool)."""
    frames, stack, buf, i, n = [], [], [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            buf.append(text[i:j + 1])
            i = j + 1
            continue
        if c == "{":
            frame = Frame("".join(buf), fname, stack[-1] if stack else None)
            frames.append(frame)
            stack.append(frame)
            buf = []
        elif c == "}":
            if not stack:
                return frames, True
            stack.pop()
            buf = []
        elif c == ";":
            stmt = " ".join("".join(buf).split())
            if stack and stmt:
                stack[-1].props.append(stmt)
            buf = []
        else:
            buf.append(c)
        i += 1
    return frames, bool(stack)


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    mediatek = root / "arch/arm64/boot/dts/mediatek"
    doc_path = root / "docs/power/mt6368-rail-consumers.md"
    fails = []

    files = sorted(p for pat in ("*.dts", "*.dtsi", "*.dtso")
                   for p in mediatek.glob(pat))
    if not files:
        print(f"FAIL: no DTS under {mediatek}")
        return 1
    clean = {f.name: strip_comments(f.read_text(encoding="utf-8", errors="strict"))
             for f in files}
    # Standalone shape staging = its own dtc translation unit.  It only
    # counts as shape while nothing builds or includes it; otherwise
    # it is series DTS and every series rule applies to it.
    makefiles = "".join(
        (mediatek / name).read_text(encoding="utf-8", errors="strict")
        for name in ("Makefile", "Makefile.rodin")
        if (mediatek / name).is_file())
    shapes = set()
    for name in clean:
        if not name.endswith("-shape.dts") or name in makefiles:
            continue
        if any(other != name and re.search(
                r'#include\s*"' + re.escape(name) + r'"', text)
               for other, text in clean.items()):
            continue
        shapes.add(name)
    frames = []
    for name, text in clean.items():
        parsed, unbalanced = parse_frames(text, name)
        if unbalanced:
            fails.append(f"{name}: unbalanced braces")
        frames += parsed

    defined, shape_defined = {}, {}
    rail_mins, rail_maxs = {}, {}
    for fr in frames:
        lab = fr.label()
        if lab and lab.startswith("mt6368_"):
            if fr.file in shapes:
                shape_defined.setdefault(fr.file, {}).setdefault(
                    lab, []).append(fr)
            else:
                defined.setdefault(lab, []).append(fr)
        if (lab in EXPECTED) or (fr.ref() in EXPECTED):
            lab = lab or fr.ref()
            # Shape stubs are their own TU: merge only within it.
            bucket = fr.file if fr.file in shapes else ""
            seen = {}
            for p in fr.props:
                dm = re.match(
                    r"/delete-property/\s*(regulator-(?:name|min-microvolt"
                    r"|max-microvolt))$", p)
                if dm:
                    fails.append(f"{lab} ({fr.file}): /delete-property/ "
                                 f"{dm.group(1)}")
                    continue
                nm = re.match(r'regulator-name\s*=\s*"([^"]*)"$', p)
                vm = re.match(
                    r"regulator-(min|max)-microvolt\s*=\s*"
                    r"<\s*(0[xX][0-9a-fA-F]+|[0-9]+)\s*>$", p)
                if nm:
                    key, val = "name", nm.group(1)
                elif vm:
                    key, val = vm.group(1), int(vm.group(2), 0)
                elif re.match(r"regulator-(name|min-microvolt|"
                              r"max-microvolt)\b", p):
                    fails.append(f"{lab} ({fr.file}): unparseable {p!r} "
                                 f"(want one decimal/hex cell)")
                    continue
                else:
                    continue
                if key in seen:
                    fails.append(f"{lab} ({fr.file}): duplicate "
                                 f"regulator-{key} in one block")
                seen[key] = val
                if key == "name" and val != lab:
                    fails.append(f"{lab} ({fr.file}): regulator-name "
                                 f"{val!r} != label")
                if key in ("min", "max"):
                    if val > 20_000_000:
                        fails.append(f"{lab} ({fr.file}): {key} {val} uV "
                                     f"> 20 V sanity cap")
                    (rail_mins if key == "min" else rail_maxs).setdefault(
                        (lab, bucket), []).append(val)
    for (lab, bucket), los in sorted(rail_mins.items()):
        his = rail_maxs.get((lab, bucket))
        if his and max(los) > min(his):
            fails.append(
                f"{lab}{' (' + bucket + ')' if bucket else ''}: merged "
                f"min {sorted(los)} > max {sorted(his)} uV "
                f"(definition + overrides)")
    for lab, defs in sorted(defined.items()):
        if len(defs) > 1:
            fails.append(f"{lab}: defined {len(defs)}x "
                         f"({[d.file for d in defs]})")
    if set(defined) != EXPECTED:
        fails.append(f"rail set mismatch missing={sorted(EXPECTED-set(defined))} "
                     f"extra={sorted(set(defined)-EXPECTED)}")
    for fname, stubs in sorted(shape_defined.items()):
        for lab, defs in sorted(stubs.items()):
            if lab not in EXPECTED:
                fails.append(f"{lab} ({fname}): stub of unknown rail "
                             f"in shape file")
            if len(defs) > 1:
                fails.append(f"{lab}: defined {len(defs)}x in shape "
                             f"{fname}")

    consumers, disabled_consumers, always_on = {}, {}, {}
    shape_consumers, shape_disabled = {}, {}
    for fr in frames:
        rail_of_frame = fr.ref() or fr.label()
        in_shape = fr.file in shapes
        for p in fr.props:
            for prop, rail in re.findall(
                    r"([a-z0-9_-]*-supply)\s*=\s*<&([a-z0-9_]+)", p):
                if rail.startswith("mt6368_"):
                    # Shape consumers do not ship: report only, they
                    # never satisfy always-on or a decision row.
                    if in_shape:
                        bucket = (shape_disabled if fr.chain_disabled()
                                  else shape_consumers)
                    else:
                        bucket = (disabled_consumers
                                  if fr.chain_disabled() else consumers)
                    bucket.setdefault(rail, []).append((fr.file, prop))
            if re.match(r"regulator-(always|boot)-on$", p):
                if in_shape:
                    fails.append(f"{fr.file}: {p} in shape stub "
                                 f"(in {fr.header!r}); always/boot-on "
                                 f"never rides in via a shape file")
                elif rail_of_frame in EXPECTED:
                    always_on.setdefault(rail_of_frame, []).append(fr.file)
                else:
                    fails.append(f"{fr.file}: {p} outside a rail block "
                                 f"(in {fr.header!r})")

    refs = set()
    for name, text in clean.items():
        file_refs = {r for r in re.findall(r"&([a-z0-9_]+)", text)
                     if r.startswith("mt6368")}
        if name in shapes:
            # Standalone TU: refs must resolve to stubs in this file.
            local = {fr.label() for fr in frames
                     if fr.file == name and fr.label()}
            dangling = file_refs - local
            if dangling:
                fails.append(f"{name}: dangling &mt6368_* reference(s) "
                             f"in shape file: {sorted(dangling)}")
        else:
            refs |= file_refs
    dangling = refs - set(defined) - {"mt6368"}
    if dangling:
        fails.append(f"dangling &mt6368_* reference(s): {sorted(dangling)}")

    if not doc_path.is_file():
        fails.append(f"decision map missing: {doc_path}")
        doc = ""
    else:
        doc = doc_path.read_text(encoding="utf-8", errors="strict")

    for rail, fnames in sorted(always_on.items()):
        proof = re.search(rf"always-on-proof:\s*{rail}\s+(.+)", doc)
        words = len(proof.group(1).split()) if proof else 0
        if words < 3 or rail not in consumers:
            fails.append(f"{rail} ({fnames}): regulator-always/boot-on "
                         f"without proof line (>=3 words) + enabled "
                         f"consumer")

    decided = {}
    for rail, token in re.findall(
            r"\|\s*(mt6368_[a-z0-9_]+)\s*\|[^|]*\|\s*decision:\s*([a-z0-9_:-]*)",
            doc):
        if rail in decided:
            fails.append(f"{rail}: duplicate decision rows")
        if rail not in EXPECTED:
            fails.append(f"{rail}: decision row for unknown rail")
        decided[rail] = token
    for rail in sorted(EXPECTED):
        if rail in consumers:
            continue
        token = decided.get(rail)
        ok = token in DECISIONS or bool(
            token and re.fullmatch(r"future-consumer:[a-z0-9][a-z0-9_-]*",
                                   token))
        if not ok:
            fails.append(f"{rail}: no enabled consumer and no registered "
                         f"decision (got {token!r})")

    rodin_disabled = set()
    for fr in frames:
        node = fr.ref() or fr.label()
        if node not in ("spmi", "mt6368"):
            continue
        for p in fr.props:
            if re.match(r"/delete-property/\s*status$", p):
                fails.append(f"&{node} ({fr.file}): /delete-property/ status")
        st = fr.status()
        if st is not None and st != "disabled":
            fails.append(f"&{node} ({fr.file}): status={st!r}, "
                         f"must stay disabled")
        if fr.ref() == node and st == "disabled" \
                and fr.file == "mt6899-rodin.dts":
            rodin_disabled.add(node)
    for node in ("spmi", "mt6368"):
        if node not in rodin_disabled:
            fails.append(f"&{node} not explicitly disabled in "
                         f"mt6899-rodin.dts")

    n_cons = sum(1 for r in EXPECTED if r in consumers)
    print(f"rails={len(defined)} consumers={n_cons} "
          f"disabled-consumers={len(disabled_consumers)} "
          f"no-consumer={len(EXPECTED)-n_cons} "
          f"always-on={len(always_on)} decisions={len(decided)} "
          f"shapes={len(shapes)}")
    for rail in sorted(consumers):
        print(f"  consumer {rail}: {consumers[rail]}")
    for rail in sorted(disabled_consumers):
        print(f"  disabled-consumer {rail}: {disabled_consumers[rail]}")
    for rail in sorted(shape_consumers):
        print(f"  shape-consumer {rail}: {shape_consumers[rail]}")
    for rail in sorted(shape_disabled):
        print(f"  shape-disabled-consumer {rail}: "
              f"{shape_disabled[rail]}")
    if fails:
        for f in fails:
            print(f"FAIL: {f}")
        return 1
    print("PASS: 23 rails, no dangling label, no unproven always/boot-on, "
          "every rail without enabled consumer has a registered decision, "
          "spmi/mt6368 disabled everywhere")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL: entrada ilegivel/nao-UTF8 (fail-closed): {exc}")
        sys.exit(1)
