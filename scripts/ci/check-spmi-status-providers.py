#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""SPMI status/providers fail-closed gate (rodin 7.3, HW=0).

NAO-FLASHABLE. Complement, not duplicate:
  - check-rodin-spmi-topology.py pins bus windows/USIDs/configs
    but never reads child status (mt6363/mt6368/mt6685);
  - check-providers-binding.py pins the bus node status in its
    definition file only; a board override (&spmi/&mt6368
    status="okay" in mt6899-rodin.dts, DTS last-wins) is not a
    node definition and escapes its parser;
  - bindings spmi/mediatek,mt6899-spmi.yaml and
    mfd/mediatek,mt6363.yaml pin status const disabled, but
    mfd/mediatek,mt6368.yaml and mfd/mediatek,mt6685.yaml did
    not declare status at all, so dtbs_check had no const to
    reject an okay flip on USID 5/9.

This gate closes exactly that, stdlib only, nothing enabled:
  1. exactly one spmi@1cc04000 definition, head status disabled,
     and no status="okay" anywhere in its subtree;
  2. main-pmic@4 / second-pmic@5 / mt6685@9 definitions exist
     once, head status disabled, no okay in their subtrees;
  3. every &spmi/&mt6363/&mt6368/&mt6685_mfd/&mt6685_rtc
     override in any mt6899*.dts* has no status="okay" anywhere
     in its body (nested child flip included);
  4. all four provider bindings declare status const disabled
     and list status in required, so dtbs_check rejects a
     DTS-only flip even if this checker is removed.
"""
import argparse
import pathlib
import re
import sys

DTS_DIR = "arch/arm64/boot/dts/mediatek"
BINDINGS = (
    "Documentation/devicetree/bindings/spmi/mediatek,mt6899-spmi.yaml",
    "Documentation/devicetree/bindings/mfd/mediatek,mt6363.yaml",
    "Documentation/devicetree/bindings/mfd/mediatek,mt6368.yaml",
    "Documentation/devicetree/bindings/mfd/mediatek,mt6685.yaml",
)
# (label, node@unit) definitions that must stay disabled
DEFS = (("spmi", "spmi@1cc04000"), ("mt6363", "main-pmic@4"),
        ("mt6368", "second-pmic@5"), ("mt6685_mfd", "mt6685@9"))
REFS = ("spmi", "mt6363", "mt6368", "mt6685_mfd", "mt6685_rtc")
OKAY = re.compile(r'\bstatus\s*=\s*"okay"\s*;')
DISABLED = re.compile(r'\bstatus\s*=\s*"disabled"\s*;')


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def bodies(code, pattern):
    """Balanced-brace bodies for every match of pattern + '{'."""
    out = []
    for m in re.finditer(pattern, code):
        depth, i = 1, m.end()
        while i < len(code) and depth:
            depth += {"{": 1, "}": -1}.get(code[i], 0)
            i += 1
        out.append(code[m.end():i - 1] if depth == 0 else None)
    return out


def check_texts(texts, bindings):
    """texts: {dts filename: raw text}; bindings: {rel: raw text
    or None}. Pure, so mutant tests need no fixture tree."""
    fails = []
    texts = {name: strip_comments(t) for name, t in texts.items()}
    if not texts:
        return [f"no mt6899*.dts* under {DTS_DIR} (fail-open)"]

    for label, node in DEFS:
        found = []
        for name, code in texts.items():
            for body in bodies(
                    code, rf"\b{label}:\s*{re.escape(node)}\s*\{{"):
                found.append((name, body))
        if len(found) != 1:
            fails.append(f"{label}: {node} defined {len(found)}x, "
                         "want exactly 1")
            continue
        name, body = found[0]
        if body is None:
            fails.append(f"{label}: unbalanced braces in {name}")
            continue
        head = body.split("{", 1)[0]
        if not DISABLED.search(head):
            fails.append(f"{label}: {node} head status != disabled "
                         f"in {name} (missing status probes by "
                         "default once a driver lands)")
        if OKAY.search(body):
            fails.append(f"{label}: status okay inside {node} "
                         f"subtree in {name} (HW=0)")

    for ref in REFS:
        for name, code in texts.items():
            for body in bodies(code, rf"&{ref}\s*\{{"):
                if body is None:
                    fails.append(f"&{ref}: unbalanced braces "
                                 f"in {name}")
                elif OKAY.search(body):
                    fails.append(
                        f"&{ref} override in {name} sets status "
                        "okay (DTS last-wins board flip, HW=0)")

    for rel in BINDINGS:
        text = bindings.get(rel)
        if text is None:
            fails.append(f"binding missing: {rel}")
            continue
        if not re.search(r"^\s+status:\s*\n\s+const: disabled\s*$",
                         text, re.M):
            fails.append(f"{rel}: status not const disabled "
                         "(dtbs_check cannot reject an okay flip)")
        req = re.search(r"^required:\s*\n((?:\s+- .+\n)+)",
                        text, re.M)
        if not req or not re.search(r"-\s+status\s*$",
                                    req.group(1), re.M):
            fails.append(f"{rel}: required lacks status")
    return fails


def check(root):
    dts_dir = root / DTS_DIR
    files = sorted(dts_dir.glob("mt6899*.dts")) + \
        sorted(dts_dir.glob("mt6899*.dtsi"))
    texts = {f.name: f.read_text() for f in files}
    bindings = {}
    for rel in BINDINGS:
        path = root / rel
        bindings[rel] = path.read_text() if path.is_file() else None
    return check_texts(texts, bindings)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(
        pathlib.Path(__file__).resolve().parents[2]))
    args = ap.parse_args(argv)
    fails = check(pathlib.Path(args.root))
    if fails:
        print("FAIL spmi-status-providers (NAO-FLASHABLE, HW=0):")
        for f in fails:
            print(f"  - {f}")
        return 1
    print("PASS spmi-status-providers: bus+USID 4/5/9 disabled, "
          "no board override okay, 4 bindings pin status const "
          "disabled (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
