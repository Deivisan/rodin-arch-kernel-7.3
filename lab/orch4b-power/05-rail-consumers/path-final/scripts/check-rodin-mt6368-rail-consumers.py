#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: MT6368 rail consumers (rodin/MT6899, 7.3).

NAO-FLASHABLE, HW=0.  Rules, all must hold or exit 1 with FAIL:
 1. Exactly the 23 known mt6368_* regulator labels are defined in
    arch/arm64/boot/dts/mediatek/mt6899*.dts(i); no extra, none missing.
 2. No dangling reference: every &mt6368_* phandle (comments stripped)
    resolves to a defined label (or &mt6368 itself).
 3. regulator-always-on / regulator-boot-on in real (non-comment) DTS
    is rejected unless docs/power/mt6368-rail-consumers.md carries a
    proof line `always-on-proof: <rail> <evidence>` for that rail AND
    the rail has a real -supply consumer.  Vendor always-on (VUSB/
    VANT18, SX9373/VRF18_AIF) is not proof.
 4. Every rail without a real -supply consumer must have a registered
    decision row in the map doc:
        | mt6368_<rail> | ... | decision: <token> | ... |
    token in {keep-disabled-no-consumer, future-consumer:<name>,
              board-constraint-only, vendor-always-on-dropped}.
    A board override (&rail { regulator-min/max }) is a constraint,
    NOT a consumer, and does not satisfy this rule by itself.
 5. &spmi and &mt6368 stay status = "disabled" in mt6899-rodin.dts
    while no regulator driver is ported/measured: if the driver ever
    probes with full constraints, the regulator core may disable
    every consumer-less rail the bootloader left on.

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


def blocks(text):
    """(label, body, start, end) for label:/&label { ... }; brace-matched."""
    out = []
    for m in re.finditer(r"(?:&|\b)([a-z][a-z0-9_]*)\s*(?::\s*[\w@.,+-]+\s*)?\{", text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        out.append((m.group(1), text[m.end():i - 1], m.start(), i))
    return out


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path(__file__).resolve().parent.parent
    mediatek = root / "arch/arm64/boot/dts/mediatek"
    doc_path = root / "docs/power/mt6368-rail-consumers.md"
    fails = []

    files = sorted(mediatek.glob("mt6899*.dts")) + sorted(mediatek.glob("mt6899*.dtsi"))
    if not files:
        print(f"FAIL: no mt6899 DTS under {mediatek}")
        return 1
    clean = {f.name: strip_comments(f.read_text(errors="ignore")) for f in files}

    defined = set()
    for name, text in clean.items():
        defined |= set(re.findall(r"\b(mt6368_[a-z0-9_]+)\s*:\s*[a-z0-9-]+\s*\{", text))
    if defined != EXPECTED:
        fails.append(f"rail set mismatch missing={sorted(EXPECTED-defined)} "
                     f"extra={sorted(defined-EXPECTED)}")

    consumers = {}   # rail -> [(file, prop)]
    refs = set()
    always_on = {}   # rail -> file (nearest preceding label in its block)
    for name, text in clean.items():
        blks = blocks(text)
        for m in re.finditer(r"([a-z0-9_-]*-supply)\s*=\s*([^;]*);", text):
            prop = m.group(1)
            for rail in re.findall(r"&([a-z0-9_]+)", m.group(2)):
                if not rail.startswith("mt6368_"):
                    continue
                # Real consumer only: enclosing node is not the rail
                # itself (self-supply) and is not status=disabled
                # (shape/panel nodes wire supplies while disabled).
                enc = [b for b in blks if b[2] < m.start() < b[3]]
                inner = max(enc, key=lambda b: b[2]) if enc else None
                if inner and inner[0] == rail:
                    fails.append(f"{name}: {rail} self-supply is not "
                                 "a consumer")
                    continue
                if inner and re.search(
                        r'\bstatus\s*=\s*"disabled"\s*;', inner[1]):
                    continue
                consumers.setdefault(rail, []).append((name, prop))
        refs |= {r for r in re.findall(r"&([a-z0-9_]+)", text)
                 if r.startswith("mt6368")}
        # attribute always-on/boot-on to enclosing &rail/label block
        for m in re.finditer(r"(?:&|\b)(mt6368_[a-z0-9_]+)\s*(?::\s*[a-z0-9-]+\s*)?\{(.*?)\};",
                             text, flags=re.S):
            if re.search(r"regulator-(always|boot)-on\b[^;]*;", m.group(2)):
                always_on[m.group(1)] = name
        # any stray always-on not attributed above still fails closed
        stray = len(re.findall(r"regulator-(always|boot)-on\b[^;]*;", text))
        if stray and not any(f == name for f in always_on.values()):
            fails.append(f"{name}: unattributed regulator-always/boot-on")

    dangling = refs - defined - {"mt6368"}
    if dangling:
        fails.append(f"dangling &mt6368_* reference(s): {sorted(dangling)}")

    if not doc_path.is_file():
        fails.append(f"decision map missing: {doc_path}")
        doc = ""
    else:
        doc = doc_path.read_text(errors="ignore")

    for rail, fname in sorted(always_on.items()):
        proof = re.search(rf"always-on-proof:\s*{rail}\s+(\S.*)", doc)
        if not proof or rail not in consumers:
            fails.append(f"{rail} ({fname}): regulator-always/boot-on without "
                         f"proof line + real consumer")

    decided = {}
    for rail, token in re.findall(
            r"\|\s*(mt6368_[a-z0-9_]+)\s*\|[^|]*\|\s*decision:\s*([a-z0-9_:-]+)",
            doc):
        decided[rail] = token
    for rail in sorted(EXPECTED):
        if rail in consumers:
            continue
        token = decided.get(rail, "")
        if not (token in DECISIONS or re.fullmatch(
                r"future-consumer:[a-z0-9][a-z0-9_-]*", token or "")):
            fails.append(f"{rail}: no consumer and no registered decision "
                         f"(got {token!r})")

    rodin = clean.get("mt6899-rodin.dts", "")
    for node in ("spmi", "mt6368"):
        if not re.search(rf"&{node}\s*\{{\s*status\s*=\s*\"disabled\"\s*;", rodin):
            fails.append(f"&{node} not explicitly disabled in mt6899-rodin.dts")
    # A later override anywhere re-enabling &spmi/&mt6368 (any
    # spacing, or /delete-property/ status) merges over the
    # disabled node: presence of "disabled" is not enough.
    for name, text in clean.items():
        for label, body, _s, _e in blocks(text):
            if label in ("spmi", "mt6368") and (
                    re.search(r'\bstatus\s*=\s*"okay"\s*;', body)
                    or "/delete-property/" in body
                    or "/delete-node/" in body):
                fails.append(f"{name}: &{label} re-enabled by override "
                             "(status okay/delete-property)")

    n_cons = sum(1 for r in EXPECTED if r in consumers)
    print(f"rails={len(defined)} consumers={n_cons} "
          f"no-consumer={len(EXPECTED)-n_cons} always-on={len(always_on)} "
          f"decisions={len(decided)}")
    for rail in sorted(consumers):
        print(f"  consumer {rail}: {consumers[rail]}")
    if fails:
        for f in fails:
            print(f"FAIL: {f}")
        return 1
    print("PASS: 23 rails, no dangling label, no unproven always/boot-on, "
          "every consumer-less rail has a registered decision")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
