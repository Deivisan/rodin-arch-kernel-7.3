#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: MT6363 rail consumers map (rodin/MT6899, 7.3).

NAO-FLASHABLE, HW=0.  Companion to check-rodin-mt6363-disabled.py
(rails verbatim) and mirror of check-rodin-mt6368-rail-consumers.py,
but stricter: this lane maps consumers WITHOUT wiring any supply.
Rules, all must hold or exit 1 with FAIL:
 1. Exactly the 36 known mt6363_* regulator labels are defined,
    once each, in arch/arm64/boot/dts/mediatek/*.dts(i)/.dtso
    (every DTS file, not only mt6899*: a new overlay/board file
    must not escape); none extra/missing/duplicated.
 2. Zero wired consumers: any *-supply = <&mt6363_*> in real
    (non-comment) DTS fails, and so does any *-supply wired by
    path reference (&{/.../vemc}: a real phandle dtc resolves to
    the rail node, but with no &mt6363_* label for the regexes
    to see; measured 0 in tree, fail closed).  Wiring
    APU/fingerprint/UFS/MMC is a
    separate lane (driver ported+measured, OK do Deivison).
 3. No dangling &mt6363_* reference (comments stripped).
 4. Zero regulator-always-on / regulator-boot-on in real DTS.
    Vendor always-on (11 in mt6363.dtsi + 14 mt6899.dts overrides)
    was deliberately dropped; reintroducing needs its own lane.
 5. &mt6363 stays status = "disabled": every status on an
    &mt6363 block in any DTS file must be "disabled" (a later
    status="okay" override wins), /delete-property/ status on
    it fails, and the fragment keeps its explicit disabled.
 6. docs/power/mt6363-rail-consumers.md carries exactly one
    decision row per rail, token matching EXPECTED_DECISIONS:
    future-consumer:<name> only for the 5 vendor-verbatim supplies
    (apu vsram/vcore, fingerprint vufs18, ufs vcc, mmc2 vqmmc),
    vendor-always-on-dropped for the other 21 vendor always-on
    rails, keep-disabled-no-consumer for the remaining 10.
    Doc drift (missing/extra/retokenised row) fails.
 7. Rail voltage/name semantics (mirror of the mt6368 rule, which
    this checker lacked: an inverted vemc min/max, a swapped
    regulator-name and a /delete-property/ of the max all passed):
    every definition carries regulator-name == its label and a
    regulator-min/max-microvolt pair (only mt6363_isink_load has
    neither, as in vendor); an override (&rail { ... }) may narrow
    the range but the merged values must satisfy every min <=
    every max (include order is not modelled, so any ordering that
    could invert the range fails), each value a single decimal/hex
    cell <= 20 V, no duplicate prop in one block and no
    /delete-property/ of name/min/max.

Usage: check-rodin-mt6363-rail-consumers.py [repo-root]
"""
import re
import sys
from pathlib import Path

FUTURE = {
    "mt6363_vsram_apu": "future-consumer:apu-vsram",
    "mt6363_vbuck2": "future-consumer:apu-vcore",
    "mt6363_vufs18": "future-consumer:fingerprint-vufs18",
    "mt6363_vemc": "future-consumer:ufs-vcc",
    "mt6363_vio18": "future-consumer:mmc2-vqmmc",
}
# Vendor always-on dropped, no verbatim consumer named in tree:
# 9 from mt6363.dtsi + 12 from mt6899.dts overrides.
DROPPED = (
    "mt6363_vs2", "mt6363_vs1", "mt6363_vs3", "mt6363_vtref18",
    "mt6363_vaux18", "mt6363_va15", "mt6363_vio075",
    "mt6363_va12_1", "mt6363_va12_2",
    "mt6363_vbuck1", "mt6363_vbuck4", "mt6363_vbuck5",
    "mt6363_vbuck6", "mt6363_vm18", "mt6363_vufs12",
    "mt6363_vcn15", "mt6363_vrf12", "mt6363_vsram_cpul",
    "mt6363_vsram_modem", "mt6363_vsram_digrf", "mt6363_vsram_mdfe",
)
KEEP = (
    "mt6363_vbuck3", "mt6363_vbuck7", "mt6363_vsram_cpub",
    "mt6363_vsram_cpum", "mt6363_vcn13", "mt6363_vrf18",
    "mt6363_vrfio18", "mt6363_vrf13", "mt6363_vrf09",
    "mt6363_isink_load",
)
EXPECTED_DECISIONS = dict(
    FUTURE,
    **{r: "vendor-always-on-dropped" for r in DROPPED},
    **{r: "keep-disabled-no-consumer" for r in KEEP},
)
assert len(EXPECTED_DECISIONS) == 36, len(EXPECTED_DECISIONS)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def mt6363_status_fails(clean):
    """Every &mt6363 block in every DTS file: status, if present,
    must be "disabled" (a later status="okay" override wins in DTS,
    so the fragment alone does not excuse another file), and
    /delete-property/ status fails.  Mirrors the mt6368 checker."""
    fails = []
    for name, text in sorted(clean.items()):
        for m in re.finditer(r"&mt6363\s*\{", text):
            depth, i, top = 1, m.end(), []
            while i < len(text) and depth:
                c = text[i]
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                elif depth == 1:
                    top.append(c)
                i += 1
            for prop in "".join(top).split(";"):
                prop = prop.strip()
                if re.match(r"/delete-property/\s*status$", prop):
                    fails.append(
                        f"&mt6363 ({name}): /delete-property/ status")
                st = re.match(r'status\s*=\s*"([^"]*)"$', prop)
                if st and st.group(1) != "disabled":
                    fails.append(
                        f"&mt6363 ({name}): status={st.group(1)!r}, "
                        f"must stay disabled")
    return fails


def parse_frames(text, fname):
    """Brace-matched blocks: [(header, file, [direct props])]."""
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
            frame = (" ".join("".join(buf).split()), fname, [])
            frames.append(frame)
            stack.append(frame)
            buf = []
        elif c == "}":
            if stack:
                stack.pop()
            buf = []
        elif c == ";":
            stmt = " ".join("".join(buf).split())
            if stack and stmt:
                stack[-1][2].append(stmt)
            buf = []
        else:
            buf.append(c)
        i += 1
    return frames


def rail_voltage_fails(clean):
    """Rule 7: name/min/max semantics merged over def + overrides."""
    fails, mins, maxs = [], {}, {}
    for name, text in sorted(clean.items()):
        for header, fname, props in parse_frames(text, name):
            m = re.match(r"([a-z0-9_]+)\s*:", header)
            r = re.match(r"&([a-z0-9_]+)$", header)
            rail = (m.group(1) if m else r.group(1) if r else None)
            if rail not in EXPECTED_DECISIONS:
                continue
            seen = {}
            for p in props:
                dm = re.match(
                    r"/delete-property/\s*(regulator-(?:name|min-microvolt"
                    r"|max-microvolt))$", p)
                if dm:
                    fails.append(f"{rail} ({fname}): /delete-property/ "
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
                    fails.append(f"{rail} ({fname}): unparseable {p!r} "
                                 f"(want one decimal/hex cell)")
                    continue
                else:
                    continue
                if key in seen:
                    fails.append(f"{rail} ({fname}): duplicate "
                                 f"regulator-{key} in one block")
                seen[key] = val
                if key == "name" and val != rail:
                    fails.append(f"{rail} ({fname}): regulator-name "
                                 f"{val!r} != label")
                if key in ("min", "max"):
                    if val > 20_000_000:
                        fails.append(f"{rail} ({fname}): {key} {val} uV "
                                     f"> 20 V sanity cap")
                    (mins if key == "min" else maxs).setdefault(
                        rail, []).append(val)
            if m:  # definition block: name + pair, isink excepted
                if "name" not in seen:
                    fails.append(f"{rail} ({fname}): definition without "
                                 f"regulator-name")
                if ("min" in seen) != ("max" in seen):
                    fails.append(f"{rail} ({fname}): min/max not paired "
                                 f"in definition")
                elif "min" not in seen and rail != "mt6363_isink_load":
                    fails.append(f"{rail} ({fname}): definition without "
                                 f"min/max-microvolt")
    for rail in sorted(set(mins) & set(maxs)):
        if max(mins[rail]) > min(maxs[rail]):
            fails.append(
                f"{rail}: merged min {sorted(mins[rail])} > max "
                f"{sorted(maxs[rail])} uV (definition + overrides)")
    return fails


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else \
        Path(__file__).resolve().parent.parent
    mediatek = root / "arch/arm64/boot/dts/mediatek"
    doc_path = root / "docs/power/mt6363-rail-consumers.md"
    fails = []

    files = sorted(p for pat in ("*.dts", "*.dtsi", "*.dtso")
                   for p in mediatek.glob(pat))
    if not files:
        print(f"FAIL: no DTS under {mediatek}")
        return 1
    clean = {f.name: strip_comments(f.read_text(encoding="utf-8", errors="strict"))
             for f in files}
    all_code = "\n".join(clean.values())

    defined_list = re.findall(
        r"\b(mt6363_[a-z0-9_]+)\s*:\s*[a-z0-9-]+\s*\{", all_code)
    defined = set(defined_list)
    for rail in sorted(defined):
        if defined_list.count(rail) > 1:
            fails.append(f"{rail}: duplicate rail definition")
    if defined != set(EXPECTED_DECISIONS):
        fails.append(
            f"rail set mismatch "
            f"missing={sorted(set(EXPECTED_DECISIONS) - defined)} "
            f"extra={sorted(defined - set(EXPECTED_DECISIONS))}")

    wired = re.findall(
        r"([a-z0-9_-]*-supply)\s*=\s*<&(mt6363_[a-z0-9_]+)\b[^>]*>",
        all_code)
    wired += re.findall(
        r"([a-z0-9_-]*-supply)\s*=\s*&(mt6363_[a-z0-9_]+)\s*;",
        all_code)
    # Path reference (&{/.../vemc}) is a real phandle dtc resolves
    # to the rail node but carries no &mt6363_* label, so the two
    # regexes above miss it: a consumer could wire a disabled rail
    # behind this guard (same bypass class scpsys fixed for
    # controller aliases).  No *-supply in this tree uses a path
    # reference (measured: 0); fail closed on any, in any position
    # of the property value.
    wired += [(prop, "path:" + path) for prop, path in re.findall(
        r"((?:[a-z0-9_-]*-)?supply)\s*=[^;]*&\{([^}]*)\}", all_code)]
    if wired:
        fails.append(f"supply wired (separate lane): {wired}")

    refs = {r for r in re.findall(r"&([a-z0-9_]+)", all_code)
            if r.startswith("mt6363")}
    dangling = refs - defined - {"mt6363"}
    if dangling:
        fails.append(f"dangling &mt6363_* reference(s): {sorted(dangling)}")

    if re.search(r"regulator-(always|boot)-on\s*(=[^;]*)?;",
                 all_code):
        fails.append("regulator-always/boot-on present in real DTS")

    frag = clean.get("mt6899-mt6363.dtsi", "")
    statuses = re.findall(r'status\s*=\s*"([^"]+)"', frag)
    if not statuses or set(statuses) != {"disabled"}:
        fails.append(f"fragment statuses {statuses}, want ['disabled']")
    fails.extend(mt6363_status_fails(clean))
    fails.extend(rail_voltage_fails(clean))

    if not doc_path.is_file():
        fails.append(f"decision map missing: {doc_path}")
        doc = ""
    else:
        doc = doc_path.read_text(encoding="utf-8", errors="strict")
    rows = re.findall(
        r"\|\s*(mt6363_[a-z0-9_]+)\s*\|[^|]*\|\s*decision:\s*([a-z0-9_:-]+)",
        doc)
    decided = {}
    for rail, token in rows:
        if rail in decided:
            fails.append(f"{rail}: duplicate decision row")
        decided[rail] = token
    if decided != EXPECTED_DECISIONS:
        for rail in sorted(set(EXPECTED_DECISIONS) | set(decided)):
            if decided.get(rail) != EXPECTED_DECISIONS.get(rail):
                fails.append(
                    f"{rail}: decision {decided.get(rail)!r} != "
                    f"{EXPECTED_DECISIONS.get(rail)!r}")

    print(f"rails={len(defined)}/36 wired={len(wired)} "
          f"future={len(FUTURE)} dropped={len(DROPPED)} "
          f"keep={len(KEEP)} decisions={len(decided)}")
    for f in fails:
        print(f"FAIL: {f}")
    if fails:
        return 1
    print("PASS: 36 rails mapped, zero supply wired, zero "
          "always/boot-on, mt6363 disabled, decisions exact")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL: entrada ilegivel/nao-UTF8 (fail-closed): {exc}")
        sys.exit(1)
