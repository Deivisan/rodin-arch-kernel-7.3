#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed coverage check: clk/pinctrl/power compatibles (rodin).

Every compatible below appears in arch/arm64/boot/dts/mediatek/*.dts*
(status = "disabled", NAO-FLASHABLE) and must stay described by a
binding under Documentation/devicetree/bindings/, or be an explicitly
allowlisted upstream/generic compatible whose schema lives in the
full kernel tree (this repo is a partial tree). A new DTS node in
these subsystems without a binding, or a deleted/renamed binding,
fails this check instead of silently shipping an undescribed node.
No status flip is authorised by this script; HW stays 0.
"""
import re
import sys
from pathlib import Path

# compatible -> binding file (repo-relative) that must mention it.
# mediatek,gpio and mediatek,mt6375-gauge are pinned as child-node
# patternProperties inside the parent binding, not standalone files:
# a standalone schema would duplicate that coverage.
COVERAGE = {
    # clock
    "mediatek,mt6899-topckgen": "clock/mediatek,mt6899-clock.yaml",
    "mediatek,mt6899-infra_infracfg_ao_reg": "clock/mediatek,mt6899-clock.yaml",
    "mediatek,mt6899-apmixedsys": "clock/mediatek,mt6899-clock.yaml",
    "mediatek,mt6899-pericfg_ao": "clock/mediatek,mt6899-clock.yaml",
    "mediatek,mt6899-mmsys0": "clock/mediatek,mt6899-mmsys-clock.yaml",
    "mediatek,mt6899-mmsys1": "clock/mediatek,mt6899-mmsys-clock.yaml",
    "mediatek,mt6899-ovlsys_config": "clock/mediatek,mt6899-mmsys-clock.yaml",
    "mediatek,mt6899-imp_iic_wrap_c": "clock/mediatek,mt6899-imp-iic-wrap.yaml",
    "mediatek,mt6899-imp_iic_wrap_s": "clock/mediatek,mt6899-imp-iic-wrap.yaml",
    "mediatek,mt6899-imp_iic_wrap_w": "clock/mediatek,mt6899-imp-iic-wrap.yaml",
    "mediatek,mt6899-imp_iic_wrap_n": "clock/mediatek,mt6899-imp-iic-wrap.yaml",
    "mediatek,mt6899-ufscfg_ao": "clock/mediatek,mt6899-ufscfg.yaml",
    "mediatek,mt6899-ufscfg_pdn": "clock/mediatek,mt6899-ufscfg.yaml",
    "mediatek,mt6899-hw_ccf": "soc/mediatek,mt6899-hw-ccf.yaml",
    "mediatek,mt6899-mm_hw_ccf": "soc/mediatek,mt6899-hw-ccf.yaml",
    # pinctrl / gpio / eint
    "mediatek,mt6899-pinctrl": "pinctrl/mediatek,mt6899-pinctrl.yaml",
    "mediatek,mt6983-eint": "pinctrl/mediatek,mt6983-eint.yaml",
    "mediatek,gpio": "pinctrl/mediatek,mt6899-pinctrl.yaml",
    "mediatek,pcie-eint-wake": "soc/mediatek,pcie-eint-wake.yaml",
    # power / cpufreq / cpuidle / supply
    "mediatek,mt6899-power-controller": "power/mediatek,mt6899-power-controller.yaml",
    "mediatek,mt6899-hfrp-power-controller": "power/mediatek,mt6899-power-controller.yaml",
    "mediatek,mt6899-infra-ifrbus-ao": "soc/mediatek,mt6899-scpsys-syscon.yaml",
    "mediatek,mt6899-emi-nemicfg-ao": "soc/mediatek,mt6899-scpsys-syscon.yaml",
    "mediatek,mt6899-emi-semicfg-ao": "soc/mediatek,mt6899-scpsys-syscon.yaml",
    "mediatek,mt6899-vlpcfg": "soc/mediatek,mt6899-scpsys-syscon.yaml",
    "mediatek,mt6899-cpufreq-hw": "cpufreq/mediatek,mt6899-cpufreq-hw.yaml",
    "mediatek,cpufreq-hybrid": "cpufreq/mediatek,cpufreq-hybrid.yaml",
    "mediatek,fdvfs": "cpufreq/mediatek,cpufreq-hybrid.yaml",
    "mediatek,mt6899-idle-states": "cpuidle/mediatek,mt6899-idle-states.yaml",
    "mediatek,mt6363-charger": "power/supply/mediatek,mt6363-charger.yaml",
    "mediatek,mt6375-chg": "power/supply/mediatek,mt6375-chg.yaml",
    "mediatek,mt6375-gauge": "power/supply/mediatek,mt6375-gauge.yaml",
    "ti,bq25985": "power/supply/ti,bq25985.yaml",
    "sc,sc858x-standalone": "power/supply/sc,sc858x-standalone.yaml",
    "rodin,charger-onda5-disabled": "power/supply/rodin,charger-onda5-disabled.yaml",
}

# Schemas that live upstream in the full kernel tree; do not vendor
# copies here. mediatek,mt6363-regulator is $ref'd by
# mfd/mediatek,mt6363.yaml and merged upstream (see its description).
UPSTREAM = {"fixed-clock", "gpio-keys", "ti,bq28z610",
            "mediatek,mt6363-regulator", "arm,idle-state"}

# (?<![-\w]) keeps e.g. regulator-compatible = "VS2" from being
# mistaken for a node compatible.
COMPAT_RE = re.compile(r'(?<![-\w])compatible\s*=\s*((?:"[^"]+"\s*,?\s*)+);')
STRING_RE = re.compile(r'"([^"]+)"')
# Heuristic scope: only police compatibles that look like these
# subsystems, so unrelated new nodes do not false-fail this check.
SCOPE_RE = re.compile(
    r"(clock|clk|pinctrl|gpio|eint|power|cpufreq|fdvfs|ccf|vlpcfg|"
    r"ifrbus|nemicfg|semicfg|idle|chg|gauge|charger|topckgen|apmixed|"
    r"pericfg|infracfg|mmsys|ovlsys|ufscfg|imp_iic|regulator)")


def strip_dts_comments(text, path):
    """Remove /* */ and // comments outside strings.

    Without this, compatible = /*x*/ "mediatek,...-power"; is valid
    DTS that COMPAT_RE cannot see, so an undescribed node slips past
    the scope check below.
    """
    out = []
    i = 0
    in_string = False
    while i < len(text):
        ch = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if in_string:
            out.append(ch)
            if ch == "\\" and nxt:
                out.append(nxt)
                i += 2
                continue
            if ch == '"':
                in_string = False
            i += 1
        elif ch == '"':
            in_string = True
            out.append(ch)
            i += 1
        elif ch == "/" and nxt == "*":
            end = text.find("*/", i + 2)
            if end < 0:
                raise ValueError(f"{path.name}: unterminated /* comment")
            out.append(" ")
            i = end + 2
        elif ch == "/" and nxt == "/":
            end = text.find("\n", i)
            if end < 0:
                break
            out.append("\n")
            i = end + 1
        else:
            out.append(ch)
            i += 1
    if in_string:
        raise ValueError(f"{path.name}: unterminated string")
    return "".join(out)


_KEY_RE = re.compile(
    r'^[ ]*(?:-[ ]+)?"?([A-Za-z0-9_$#][\w.$#-]*)"?[ ]*:(?:[ ]|$)')
_BLOCK_SCALAR_RE = re.compile(
    r'(?::[ ]+|^[ ]*-[ ]+)(?:!!\w+[ ]+)?[|>]'
    r'(?:[+-][0-9]?|[0-9][+-]?)?[ ]*(?:#.*)?$')
_QUOTED_VALUE_RE = re.compile(r'(?::[ ]+|^[ ]*-[ ]+)(["\'])(.*)$')


def binding_describes(text, compat):
    """True only for a const/enum entry under a compatible: key.

    A bare substring search also matches $id, description, examples
    and longer renamed compatibles, so renaming the const/enum entry
    used to pass while the binding no longer described the node.
    Matching the entry shape alone is not enough either: the same
    line inside a description/examples block scalar (or under an
    unrelated key) is prose, not schema, and must not count. Walk
    the YAML indentation, skipping block scalars and multi-line
    quoted scalars, and require a compatible: ancestor key.
    """
    entry = re.compile(
        r"^[ ]*(?:-[ ]+(?:const:[ ]*)?|const:[ ]*)"
        r"[\"']?" + re.escape(compat) + r"[\"']?[ ]*(?:#.*)?$")
    stack = []  # (indent, key) ancestors of the current line
    block_indent = None
    quote = None
    for raw in text.splitlines():
        stripped = raw.strip()
        indent = len(raw) - len(raw.lstrip(" "))
        if block_indent is not None:
            if not stripped or indent > block_indent:
                continue
            block_indent = None
        if quote is not None:
            closing = (r'(?<!\\)"' if quote == '"' else r"'(?!')")
            if re.search(closing, raw):
                quote = None
            continue
        if not stripped or stripped.startswith("#"):
            continue
        while stack and stack[-1][0] >= indent:
            stack.pop()
        if entry.match(raw) and any(k == "compatible" for _, k in stack):
            return True
        key = _KEY_RE.match(raw)
        if key:
            stack.append((indent, key.group(1)))
        if _BLOCK_SCALAR_RE.search(raw):
            block_indent = indent
            continue
        quoted = _QUOTED_VALUE_RE.search(raw)
        if quoted:
            q, rest = quoted.groups()
            if q == '"' and not re.search(r'(?<!\\)"', rest):
                quote = q
            elif q == "'" and "'" not in rest.replace("''", ""):
                quote = q
    return False


def dts_compatibles(root):
    found = set()
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    if not dts_dir.is_dir():
        raise ValueError("DTS dir missing: arch/arm64/boot/dts/mediatek")
    paths = sorted(dts_dir.glob("*.dts*"))
    if not paths:
        raise ValueError("no DTS files in arch/arm64/boot/dts/mediatek")
    for path in paths:
        text = strip_dts_comments(path.read_text(), path)
        for match in COMPAT_RE.finditer(text):
            found.update(STRING_RE.findall(match.group(1)))
    if not found:
        raise ValueError("no compatibles found in arch/arm64/boot/dts/mediatek")
    return found


def check(root):
    errors = []
    bindings = root / "Documentation/devicetree/bindings"
    for compat, rel in sorted(COVERAGE.items()):
        path = bindings / rel
        if not path.is_file():
            errors.append(f"{compat}: binding missing: {rel}")
        elif not binding_describes(path.read_text(), compat):
            errors.append(f"{compat}: no const/enum entry in {rel}")
    try:
        in_dts = dts_compatibles(root)
    except (OSError, ValueError) as exc:
        errors.append(str(exc))
        in_dts = set()
    for compat in sorted(in_dts):
        if compat in COVERAGE or compat in UPSTREAM:
            continue
        if SCOPE_RE.search(compat):
            errors.append(f"{compat}: in DTS, no binding coverage entry")
    return errors


def main(argv):
    root = Path(argv[1]) if len(argv) > 1 else Path.cwd()
    errors = check(root)
    for error in errors:
        print(f"FAIL: {error}")
    if errors:
        return 1
    print(f"PASS: {len(COVERAGE)} clk/pinctrl/power compatibles covered, "
          f"{len(UPSTREAM)} upstream-allowlisted")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
