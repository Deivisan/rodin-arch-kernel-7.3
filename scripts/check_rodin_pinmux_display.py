#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: rodin (MT6899) display/touch pinmux groups.

Lane orch3-06 (local, NAO-FLASHABLE).  Source-text checker: no dtc,
fdtget or compiled DTB required, so it runs anywhere; the DTB-level
scripts/check-rodin-pinmux-disabled.sh remains the compiled proof.

Vendor evidence for the display group (already recorded in the
consolidated tree, mt6899-rodin.dts display-panel comment, kleaf-166-v2
rodin.dts &dsi0): both O10 DSC panel candidates share
  pm-enable-gpios      = <&pio 64 0>
  reset-gpios          = <&pio 41 0>
  dvdd-gpios           = <&pio 72 0>
  mi,esd-err-irq-gpio  = <&pio 122 0x2002>
i.e. all four pins in GPIO mode (func 0).  The alternate muxes the
pinfunc table offers on those pins (GPIO41 LCM_RST, GPIO64 DSI2_TE,
GPIO72 MSDC1_CLK) are therefore NOT the board assignment and must not
be described.  No vendor bias/pull/drive/slew value for any pinmux
group is recorded in the tree, so none may appear: adding one needs
vendor evidence quoted in the same change plus an allowlist entry
here, never a guessed default.

Rules, all must hold or exit 1:
  1. display-gpio-pins exists exactly once with exactly
     {41:GPIO41, 64:GPIO64, 72:GPIO72, 122:GPIO122}.
  2. Touch groups unchanged: spi1-touch-pins {50..53 SPI1_*},
     touch-gpio-pins {9,73,134 as GPIO}.
  3. Double-claim zero: every GPIO appears in at most one group
     (and at most once inside it) across the whole pinmux file.
  4. Zero bias/pull/drive/slew/input/output pinconf properties in
     the pinmux file (comments stripped first).
  5. &pio carries status = "disabled" and no status = "okay"/"ok"
     appears anywhere in the pinmux file.
  6. Zero pinctrl-<n> references in the pinmux file and in every
     supplied DTS/DTSI text (groups stay inert while pio disabled).
  7. Every PINMUX_GPIO<n>__FUNC_<f> macro used is defined in the
     supplied pinfunc header (when one is supplied); unknown,
     empty or duplicated groups fail closed.

Usage:
  check_rodin_pinmux_display.py --pinmux mt6899-pinmux.dtsi \
      [--dts-dir arch/arm64/boot/dts/mediatek] \
      [--pinfunc include/dt-bindings/pinctrl/mt6899-pinfunc.h]
Exit: 0 PASS, 1 FAIL (rule violated / unprovable), 2 usage/IO error.
"""
import argparse
import re
import sys
from pathlib import Path

EXPECTED = {
    "display-gpio-pins": {41: "GPIO41", 64: "GPIO64",
                          72: "GPIO72", 122: "GPIO122"},
    "spi1-touch-pins": {50: "SPI1_CLK", 51: "SPI1_CSB",
                        52: "SPI1_MI", 53: "SPI1_MO"},
    "touch-gpio-pins": {9: "GPIO9", 73: "GPIO73", 134: "GPIO134"},
}

PINCONF_RE = re.compile(
    r"\b(bias-[a-z-]+|drive-strength|slew-rate|input-enable|"
    r"input-disable|input-schmitt-enable|output-low|output-high|"
    r"power-source|low-power-disable|pinconf[a-z-]*)\b")
PINCTRL_REF_RE = re.compile(r"\bpinctrl-\d+\b")
GROUP_RE = re.compile(
    r"([A-Za-z0-9_]+)\s*:\s*([A-Za-z0-9_-]+)\s*\{(.*?)\};", re.S)
PINMUX_RE = re.compile(r"PINMUX_GPIO(\d+)__FUNC_([A-Z0-9_]+)")
DEFINE_RE = re.compile(r"#define\s+(PINMUX_GPIO\d+__FUNC_[A-Z0-9_]+)\b")


def strip_comments(text):
    """Remove /* */ and // comments, preserving strings/newlines."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            if j >= n:
                raise ValueError("unterminated string")
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                raise ValueError("unterminated /* comment")
            out.append("\n" * text[i:j + 2].count("\n"))
            i = j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def check_text(pinmux_text, other_dts=None, pinfunc_text=None):
    """Return list of error strings; [] means PASS. Fail-closed."""
    errors = []
    try:
        code = strip_comments(pinmux_text)
    except ValueError as exc:
        return [f"pinmux: {exc}"]
    if not code.strip():
        return ["pinmux: empty input (fail closed)"]

    # Rule 5: pio disabled, nothing okay in the pinmux file.
    if not re.search(r'&pio\s*\{\s*status\s*=\s*"disabled"\s*;', code):
        errors.append('pinmux: &pio must open with status = "disabled"')
    for m in re.finditer(r'status\s*=\s*"([^"]*)"', code):
        if m.group(1) != "disabled":
            errors.append(f'pinmux: status = "{m.group(1)}" forbidden, '
                          'only "disabled" (pio stays off)')

    # Rule 4: no pinconf without vendor evidence.
    for m in PINCONF_RE.finditer(code):
        errors.append(f"pinmux: pinconf {m.group(1)!r} without vendor "
                      "bias/pull evidence (fail closed)")

    # Rule 6 (pinmux file itself).
    if PINCTRL_REF_RE.search(code):
        errors.append("pinmux: pinctrl-<n> reference forbidden "
                      "(groups inert while pio disabled)")

    # Groups: parse every label: name { ... }; block that has pinmux.
    groups, labels = {}, []
    for label, name, body in GROUP_RE.findall(code):
        if "pinmux" not in body:
            continue
        labels.append(label)
        if name in groups:
            errors.append(f"pinmux: duplicate group {name!r}")
        pins = [(int(g), f) for g, f in PINMUX_RE.findall(body)]
        if not pins:
            errors.append(f"pinmux: group {name!r} has no "
                          "PINMUX_GPIO<n>__FUNC_<f> entries")
        # Any pinmux cell not in macro form is unprovable.
        cells = re.findall(r"<([^>]*)>", body)
        for cell in cells:
            if not PINMUX_RE.fullmatch(cell.strip()):
                errors.append(f"pinmux: group {name!r} unparsable "
                              f"pinmux cell <{cell.strip()}>")
        groups.setdefault(name, []).extend(pins)
    if len(labels) != len(set(labels)):
        errors.append("pinmux: duplicate group label")
    if not groups:
        errors.append("pinmux: no pinmux groups parsed (fail closed)")

    # Rule 3: double-claim zero across all groups.
    owner = {}
    for name, pins in groups.items():
        for gpio, func in pins:
            if gpio in owner:
                errors.append(f"pinmux: GPIO{gpio} double-claimed by "
                              f"{owner[gpio]!r} and {name!r}")
            owner.setdefault(gpio, name)

    # Rules 1+2: exact expected display/touch groups.
    for name, want in EXPECTED.items():
        got_list = groups.get(name)
        if got_list is None:
            errors.append(f"pinmux: required group {name!r} missing")
            continue
        if dict(got_list) != want or len(got_list) != len(want):
            errors.append(f"pinmux: group {name!r} = {sorted(got_list)}, "
                          f"want exactly {sorted(want.items())} "
                          "(vendor GPIO mode, no alt mux)")

    # Rule 7: macros must exist in the pinfunc header, when supplied.
    if pinfunc_text is not None:
        defined = set(DEFINE_RE.findall(pinfunc_text))
        if not defined:
            errors.append("pinfunc: no PINMUX defines parsed "
                          "(fail closed)")
        for name, pins in groups.items():
            for gpio, func in pins:
                macro = f"PINMUX_GPIO{gpio}__FUNC_{func}"
                if macro not in defined:
                    errors.append(f"pinmux: {macro} (group {name!r}) "
                                  "not defined in pinfunc header")

    # Rule 6 (rest of the DTS tree): zero pinctrl-<n> anywhere.
    for fname, text in (other_dts or {}).items():
        try:
            other = strip_comments(text)
        except ValueError as exc:
            errors.append(f"{fname}: {exc}")
            continue
        if PINCTRL_REF_RE.search(other):
            errors.append(f"{fname}: pinctrl-<n> reference forbidden "
                          "while pio disabled (fail closed)")
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pinmux", required=True, type=Path)
    ap.add_argument("--dts-dir", type=Path, default=None,
                    help="scan *.dts/*.dtsi here for pinctrl-<n>")
    ap.add_argument("--pinfunc", type=Path, default=None)
    args = ap.parse_args(argv)
    try:
        pinmux_text = args.pinmux.read_text(encoding="utf-8")
        pinfunc_text = (args.pinfunc.read_text(encoding="utf-8")
                        if args.pinfunc else None)
        other = {}
        if args.dts_dir:
            files = sorted(args.dts_dir.glob("*.dts")) + \
                sorted(args.dts_dir.glob("*.dtsi"))
            if not files:
                print(f"FAIL: no DTS files in {args.dts_dir} "
                      "(fail closed)")
                return 1
            for f in files:
                if f.resolve() != args.pinmux.resolve():
                    other[f.name] = f.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL: cannot read input: {exc}", file=sys.stderr)
        return 2
    errors = check_text(pinmux_text, other, pinfunc_text)
    for err in errors:
        print(f"FAIL: {err}")
    if errors:
        return 1
    print("PASS: display/touch pinmux exact, double-claim zero, "
          "zero pinconf, pio disabled, zero pinctrl-<n>")
    return 0


if __name__ == "__main__":
    sys.exit(main())
