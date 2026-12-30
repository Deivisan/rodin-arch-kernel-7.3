#!/usr/bin/env python3
# SPDX-License-Identifier: (GPL-2.0 OR MIT)
"""Fail-closed source audit of rodin (MT6899) pinmux claims. NAO-FLASHABLE.

Usage: check-rodin-pinmux-claims.py [--root <tree>]

Passes only if, in arch/arm64/boot/dts/mediatek/ (comments stripped):
  - no GPIO number is claimed by more than one pinmux group (or twice
    in one group) in mt6899-pinmux.dtsi;
  - the three known latent double-claims stay unmaterialised:
      * GPIO143/144 only as SCL3/SDA3 in i2c3-pins (the PCIe header
        also names them PERSTN/CLKREQN -- owner unresolved, see WARN);
      * GPIO11-14 only as SPI2_* in spi2-fingerprint-pins, and no
        ANT_SEL function in any group (connsys ANTSEL omitted);
      * GPIO73 only as GPIO73 in touch-gpio-pins, and no MSDC1
        function in any group (mmc1/msdc1 group omitted);
  - zero pinctrl-N (any N) / pinctrl-names properties, zero
    gpio-hog and zero generic pins=/function= pinconf in any
    .dts/.dtsi (mentions inside comments do not count;
    mediatek,pins of the EINT table is not generic pins=);
  - every PINMUX macro in mt6899-pinmux.dtsi is accounted for by
    exactly one labelled group: an unlabelled group or a second
    pinmux property in a group double-claims a pin (e.g. touch
    IRQ GPIO9) while GROUP_RE alone sees nothing (lane B02);
  - no status = "okay"/"ok" / delete-property status anywhere
    inside a brace-matched pio block (&pio, &{/.../pinctrl@
    10005000} or a pinctrl@10005000 node redefinition, which DT
    merging would let override the disabled statement) in any
    fragment: the old [^}]* scan stopped at the first nested
    group's closing brace, so &pio { x-pins {...}; status =
    "okay"; } in another fragment escaped (lanes B02/C02; brace
    counting blanks string contents, so x = "}"; cannot end the
    block early either);
  - no pinmux property outside mt6899-pinmux.dtsi and no raw
    (non-PINMUX-macro) pinmux cell inside it: a raw cell such as
    <0x900> is GPIO9 mux0 and would double-claim the touch IRQ
    while every macro-scanning checker sees nothing (lane
    noite-0829/03, mutant passed claims/conflitos-v2/cross/sparse);
  - no pinconf property (the full generic set: bias-*,
    drive-strength[-ua]/open-drain/open-source/push-pull,
    slew-rate, input-enable/disable/schmitt-*/debounce,
    output-enable/disable/low/high/impedance-ohms, power-source,
    low-power-*, mediatek,pull-*-adv) in any fragment: no
    vendor electrical value is recorded, so any of them -- in
    whichever fragment, not only mt6899-pinmux.dtsi -- invents
    bias/drive behaviour;
  - comment markers inside string literals do not strip code:
    &pio { a = "/*"; status = "okay"; b = "*/"; } (or a = "//"
    on the status line) is a real flip, not a comment (lane B5);
  - no overlay flip: a fragment targeting &pio (target =
    <&pio> or target-path "...pinctrl@10005000") or any
    __overlay__ block carrying status = "okay"/"ok" or
    /delete-property/ status merges into the target node
    without ever spelling &pio { ... }, so the brace-matched
    pio scan above saw nothing (lane pinmux-2302; zero
    overlays exist under mediatek/ today); fragments are
    scanned recursively, .dtso included -- a flip in
    mediatek/sub/x.dtsi or evil.dtso was outside the old
    non-recursive *.dts/*.dtsi glob;
  - no #define whose body spells a claim/flip (status =,
    pinctrl-N, pinmux =, gpio-hog, pinconf): the C
    preprocessor expands it inside &pio { FLIP }; while
    every regex here scans the unexpanded source (the only
    defines in the tree today are GIC_SPI/GIC_PPI/
    IRQ_TYPE_LEVEL_HIGH numerics);
  - &pio / pio node is status = "disabled" in mt6899.dtsi,
    mt6899-pinmux.dtsi and mt6899-rodin.dts, and never "okay".
Unresolved textual claims found in comments are printed as WARN and
do not fail the check; inventing an owner for them would.  Missing
files, groups or properties are failures, never skips.
"""
import argparse
import re
import sys
from pathlib import Path

MEDIATEK = Path("arch/arm64/boot/dts/mediatek")
PIN_RE = re.compile(r"PINMUX_GPIO(\d+)__FUNC_([A-Z0-9_]+)")
GROUP_RE = re.compile(
    r"(\w+):\s*([\w-]+)\s*\{\s*pinmux\s*=\s*<(.*?)>;", re.S)

# pin -> (only allowed group, only allowed function)
EXCLUSIVE = {
    143: ("i2c3-pins", "SCL3"),
    144: ("i2c3-pins", "SDA3"),
    11: ("spi2-fingerprint-pins", "SPI2_CLK"),
    12: ("spi2-fingerprint-pins", "SPI2_CSB"),
    13: ("spi2-fingerprint-pins", "SPI2_MI"),
    14: ("spi2-fingerprint-pins", "SPI2_MO"),
    73: ("touch-gpio-pins", "GPIO73"),
}
FORBIDDEN_FUNC_PREFIXES = ("ANT_SEL", "MSDC1")
# Pinconf with no vendor record in this tree (see pinmux header):
# forbidden in every fragment, not only mt6899-pinmux.dtsi.  The
# list is the whole generic pinconf set (pinconf-generic.yaml)
# plus the MediaTek vendor pull properties: naming only
# bias-*/drive-strength/input-schmitt-enable let input-enable,
# input-schmitt-disable, drive-open-drain, drive-strength-ua
# (the \b after "strength" never matched "-ua" before "="),
# output-enable and mediatek,pull-up-adv pass this checker
# silently -- only the disabled pio probe would have refused
# them, and it never runs.  Any value is invented here, valid
# enum or not, so presence alone fails.
PINCONF_RE = re.compile(
    r"\b(bias-[a-z-]+|drive-strength(?:-ua)?|drive-open-drain|"
    r"drive-open-source|drive-push-pull|slew-rate|"
    r"input-enable|input-disable|input-schmitt-enable|"
    r"input-schmitt-disable|input-debounce|output-enable|"
    r"output-disable|output-low|output-high|"
    r"output-impedance-ohms|power-source|low-power-enable|"
    r"low-power-disable|mediatek,pull-up-adv|"
    r"mediatek,pull-down-adv)\b\s*(?:=|;)")


def strip_comments(text):
    # String-aware: a /* or // inside a string literal is data,
    # not a comment.  The regex strip removed everything between
    # a = "/*" and b = "*/" -- including a real status = "okay",
    # gpio-hog or pinctrl-N between them -- so the flip passed
    # while dtc, which lexes strings first, would apply it.
    # Newlines inside block comments are preserved (line numbers
    # in later scans stay put); an unterminated string ends at
    # the newline, as in dtc, so following lines stay scanned.
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] == '"':
            j = i + 1
            while j < n and text[j] not in '"\n':
                j += 2 if text[j] == "\\" else 1
            j = min(j + (j < n and text[j] == '"'), n)
            out.append(text[i:j])
            i = j
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            out.append("\n" * text.count("\n", i, end))
            i = end
        elif text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end < 0 else end
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent),
                    help="tree root (default: parent of scripts/)")
    root = Path(ap.parse_args().root)
    dts_dir = root / MEDIATEK
    errors, warnings = [], []

    def read(name):
        path = dts_dir / name
        if not path.is_file():
            errors.append(f"missing {MEDIATEK}/{name}")
            return ""
        return path.read_text()

    pinmux_raw = read("mt6899-pinmux.dtsi")
    pinmux = strip_comments(pinmux_raw)
    groups = {}
    claimed = {}
    for _label, name, body in GROUP_RE.findall(pinmux):
        pins = [(int(n), fn) for n, fn in PIN_RE.findall(body)]
        if not pins:
            errors.append(f"group {name}: empty/unparseable pinmux")
        groups[name] = pins
        for num, fn in pins:
            if num in claimed:
                errors.append(
                    f"GPIO{num} double-claimed: {claimed[num]} and "
                    f"{name}/{fn}")
            claimed[num] = f"{name}/{fn}"
            if fn.startswith(FORBIDDEN_FUNC_PREFIXES):
                errors.append(f"GPIO{num} {name}: forbidden {fn} "
                              "(omitted fail-closed, see pinmux header)")
            want = EXCLUSIVE.get(num)
            if want and (name, fn) != want:
                errors.append(f"GPIO{num} claimed as {name}/{fn}, "
                              f"only {want[0]}/{want[1]} is described; "
                              "owner of the rival claim is unresolved")
    if not groups:
        errors.append("no pinmux groups parsed from mt6899-pinmux.dtsi")
    # Macro accounting: GROUP_RE only sees a labelled group whose
    # first property is pinmux.  An unlabelled group, a second
    # pinmux property, or a macro outside any group claims a pin
    # invisibly; no pin is legitimately claimed twice in this
    # file, so any repeated GPIO number in the whole fragment --
    # or a macro count above the grouped claims -- fails.
    seen_macro = {}
    for num_s, fn in PIN_RE.findall(pinmux):
        num = int(num_s)
        if num in seen_macro:
            errors.append(
                f"GPIO{num} claimed again as {fn} outside the "
                f"grouped claims (first: {seen_macro[num]}); "
                "unlabelled group / second pinmux property / "
                "stray macro is still a pin claim")
        seen_macro[num] = fn
    if len(seen_macro) != len(claimed):
        errors.append(
            f"pinmux macro accounting: {len(seen_macro)} distinct "
            f"GPIO macros vs {len(claimed)} grouped claims")
    # Raw cells bypass every macro scan: <0x900> claims GPIO9
    # without naming it.  Every cell must be a PINMUX macro.
    for prop in re.findall(r"\bpinmux\s*=\s*(.*?);", pinmux, re.S):
        cells = re.findall(r"<(.*?)>", prop, re.S)
        if not cells:
            errors.append("mt6899-pinmux.dtsi: pinmux with no cells")
        for tok in " ".join(cells).replace(",", " ").split():
            if not PIN_RE.fullmatch(tok):
                errors.append(
                    f"mt6899-pinmux.dtsi: raw pinmux cell {tok!r} "
                    "(only PINMUX_GPIO<n>__FUNC_<f> macros allowed)")
    for num, (group, fn) in EXCLUSIVE.items():
        if (num, fn) not in groups.get(group, []):
            errors.append(f"expected GPIO{num}/{fn} in {group}, absent")

    # pinctrl-0 zero + pio disabled, across every fragment.
    fragments = sorted({p for pat in ("*.dts", "*.dtsi", "*.dtso")
                        for p in dts_dir.rglob(pat)})
    if not fragments:
        errors.append(f"no .dts/.dtsi under {MEDIATEK}")
    for path in fragments:
        code = strip_comments(path.read_text())
        for m in re.finditer(r"\b(pinctrl-\d+|pinctrl-names)\s*=", code):
            errors.append(f"{path.name}: real {m.group(1)} property "
                          "(groups must stay inert, zero consumers)")
        # No hog and no generic pinconf claim form: a gpio-hog on a
        # sensitive pin (touch IRQ GPIO9, reset/avdd/VEN) or a
        # pins=/function= group muxes/drives without naming a
        # PINMUX macro.  Zero of either exists in the tree today;
        # mediatek,pins (EINT table) is excluded by the lookbehind.
        if re.search(r"\bgpio-hog\b\s*(?:;|=)", code):
            errors.append(f"{path.name}: gpio-hog (zero hogs "
                          "fail-closed; pio disabled, no driver)")
        for m in re.finditer(r"(?<![\w,-])(pins|function)\s*=", code):
            errors.append(f"{path.name}: generic {m.group(1)}= "
                          "pinconf claim (only PINMUX macros in "
                          "mt6899-pinmux.dtsi may claim a pin)")
        # Brace-matched pio blocks: [^}]* stopped at the first
        # nested group, letting a later status="okay" escape.
        # Count braces on string-blanked code (same offsets) so a
        # "}" inside a string cannot end the block early, and
        # match every spelling that merges into the pio node:
        # &pio, a path reference, or a node redefinition.
        blanked = re.sub(r'"[^"\n]*"',
                         lambda m: '"' + " " * (len(m.group(0)) - 2) + '"',
                         code)
        for m in re.finditer(
                r"&pio\s*\{|&\{[^}]*pinctrl@10005000[^}]*\}\s*\{"
                r"|(?:^|[\s{;])(?:\w+:\s*)?pinctrl@10005000\s*\{",
                blanked):
            depth, i = 1, m.end()
            while i < len(blanked) and depth:
                depth += (blanked[i] == "{") - (blanked[i] == "}")
                i += 1
            block = code[m.end():i]
            if re.search(r'status\s*=\s*"(?:okay|ok)"', block):
                errors.append(f"{path.name}: pio flipped to okay")
            if re.search(r"/delete-property/\s*status\b", block):
                errors.append(f"{path.name}: pio status deleted "
                              "(absence of status is okay in DT)")
        # A group hidden in another fragment is still a claim:
        # pinmux groups live only in mt6899-pinmux.dtsi, and
        # pinconf lives nowhere until a vendor value is recorded.
        if path != dts_dir / "mt6899-pinmux.dtsi" \
                and re.search(r"\bpinmux\s*=", code):
            errors.append(
                f"{path.name}: pinmux property outside "
                "mt6899-pinmux.dtsi (unscanned pin claim)")
        for m in PINCONF_RE.finditer(code):
            errors.append(
                f"{path.name}: pinconf {m.group(1)!r} with no "
                "vendor bias/drive record (fail-closed)")
        # Overlay flip: fragment/__overlay__ merges into the
        # target without spelling &pio { ... }.
        if re.search(r"target\s*=\s*<&pio\s*>", code) or re.search(
                r'target-path\s*=\s*"[^"]*pinctrl@10005000[^"]*"',
                code):
            errors.append(
                f"{path.name}: overlay fragment targets pio "
                "(zero overlays fail-closed; flip would merge "
                "past the &pio scan)")
        for m in re.finditer(r"__overlay__\s*\{", blanked):
            depth, i = 1, m.end()
            while i < len(blanked) and depth:
                depth += (blanked[i] == "{") - (blanked[i] == "}")
                i += 1
            block = code[m.end():i]
            if re.search(r'status\s*=\s*"(?:okay|ok)"', block) \
                    or re.search(r"/delete-property/\s*status\b",
                                 block):
                errors.append(
                    f"{path.name}: __overlay__ flips/deletes "
                    "status (absence of status is okay in DT; "
                    "overlay merge escapes the &node scans)")
        # Preprocessor flip/claim: #define body is expanded by
        # cpp inside &pio { ... } but scanned unexpanded here.
        joined = code.replace("\\\n", " ")
        for line in joined.splitlines():
            if re.match(r"\s*#\s*define\b", line) and (
                    re.search(r"\b(status\s*=|pinctrl-\d+\s*=|"
                              r"pinmux\s*=|gpio-hog\b)", line)
                    or PINCONF_RE.search(line)):
                errors.append(
                    f"{path.name}: #define spells a pinmux "
                    f"claim/flip: {line.strip()!r}")
    for name, pat in (
            ("mt6899.dtsi",
             r"pio:\s*pinctrl@10005000\s*\{.*?status\s*=\s*\"disabled\""),
            ("mt6899-pinmux.dtsi",
             r"&pio\s*\{\s*status\s*=\s*\"disabled\""),
            ("mt6899-rodin.dts",
             r"&pio\s*\{\s*status\s*=\s*\"disabled\"")):
        if not re.search(pat, strip_comments(read(name)), re.S):
            errors.append(f"{name}: pio disabled statement not found")

    # Latent textual claims: warn, never resolve by fiat.
    pcie_raw = read("mt6899-pcie.dtsi")
    if "GPIO143/144/145" in pcie_raw and "PERSTN" in pcie_raw:
        warnings.append("GPIO143/144: i2c3-pins (SCL3/SDA3, NFC bus) vs "
                        "pcie0 PERSTN/CLKREQN in mt6899-pcie.dtsi header; "
                        "owner unresolved, no pcie pinmux group described")
    connsys_raw = read("mt6899-connsys.dtsi")
    if "ANTSEL" in connsys_raw:
        warnings.append("ANTSEL: connsys header omits ANTSEL groups "
                        "(GPIO13/14, 173-186) while pinmux header notes "
                        "GPIO11-14 = ANT_SEL18-21 alt func = spi2 "
                        "fingerprint pins; vendor ANTSEL pin set unresolved")
    if "msdc1 group" in pinmux_raw:
        warnings.append("GPIO73: touch avdd (touch-gpio-pins) vs "
                        "MSDC1_CMD alt func; msdc1 group omitted, "
                        "mmc1 stays disabled with no pin state")

    for w in warnings:
        print(f"WARN: {w}")
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print(f"verify OK: {len(groups)} pinmux groups, {len(claimed)} pins, "
          "no double-claim, pinctrl-0 zero, pio disabled "
          f"({len(warnings)} unresolved textual claim(s) above)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
