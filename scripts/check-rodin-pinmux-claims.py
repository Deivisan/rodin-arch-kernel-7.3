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
  - zero pinctrl-0 / pinctrl-names properties in any .dts/.dtsi
    (mentions inside comments do not count);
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
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"),
                  text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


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
    fragments = sorted(dts_dir.glob("*.dts")) + sorted(dts_dir.glob("*.dtsi"))
    if not fragments:
        errors.append(f"no .dts/.dtsi under {MEDIATEK}")
    for path in fragments:
        code = strip_comments(path.read_text())
        for prop in ("pinctrl-0", "pinctrl-names"):
            if re.search(rf"\b{prop}\b\s*=", code):
                errors.append(f"{path.name}: real {prop} property "
                              "(groups must stay inert, zero consumers)")
        if re.search(r"&pio\s*\{[^}]*status\s*=\s*\"okay\"", code, re.S):
            errors.append(f"{path.name}: &pio flipped to okay")
        # A group hidden in another fragment is still a claim:
        # pinmux groups live only in mt6899-pinmux.dtsi, and
        # pinconf lives nowhere until a vendor value is recorded.
        if path.name != "mt6899-pinmux.dtsi" \
                and re.search(r"\bpinmux\s*=", code):
            errors.append(
                f"{path.name}: pinmux property outside "
                "mt6899-pinmux.dtsi (unscanned pin claim)")
        for m in PINCONF_RE.finditer(code):
            errors.append(
                f"{path.name}: pinconf {m.group(1)!r} with no "
                "vendor bias/drive record (fail-closed)")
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
