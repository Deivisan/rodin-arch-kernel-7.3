#!/usr/bin/env python3
"""Fail-closed checker for the MT6375 charger skeleton (offline).

Audits, read-only:
  * worktree DTS/config: MT6375 subtree disabled node by node,
    no actuation properties, no MT6375 driver enabled;
  * staging driver-data/skeleton: probe returns only the guard,
    guard returns only -ENODEV, zero bus/register/power-supply/
    regulator/GPIO/IRQ actuation calls in code (comments stripped
    string-aware), Kconfig default-off, config not set.

Worktree resolution: $RODIN_WORKTREE if set, else the nearest
ancestor of this staging dir that contains the charger DTS
fragment (covers the integrated lab/orch4-power/charger-mt6375
layout inside the worktree), else a sibling
orch4-power2/orch4-power tree next to an ancestor.

Exit 0 = PASS, 1 = FAIL (reasons on stderr).  No HW, no flash.
"""
import os
import re
import sys
from pathlib import Path

STAGING = Path(__file__).resolve().parent.parent
DTSI_REL = "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi"


def find_worktree():
    env = os.environ.get("RODIN_WORKTREE")
    if env:
        return Path(env)
    for anc in (STAGING, *STAGING.parents):
        for cand in (anc, anc / "orch4-power2", anc / "orch4-power"):
            if (cand / DTSI_REL).is_file():
                return cand
    return STAGING.parent / "orch4-power"


WORKTREE = find_worktree()

# Actuation-adjacent API families, matched as calls so plain
# identifiers such as parent_i2c_addr do not false-positive.
# The optional devm_ prefix is part of the match because \b does
# not fire between devm_ and the family name.
FORBIDDEN_CALL_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:devm_)?"
    r"(?:regmap|i2c|power_supply|regulator|gpiod|gpio|"
    r"request(?:_threaded|_any_context)?_irq|enable_irq|"
    r"of_property_read|device_property_read|"
    r"fwnode_property_read|schedule_work|queue_work|"
    r"pm_runtime)(?:_\w*)?\s*\(")
FORBIDDEN_CODE_TOKENS = (
    "writel", "writeb", "writew", "iowrite", "pmic_write",
    "charger_set", "set_charging", "set_input_current",
    "set_charge_current", "otg_enable",
)


def strip_c_comments(text):
    """Remove /* */ and // comments, respecting string/char
    literals so a "/*" inside a string cannot hide code (and a
    "//" inside a string cannot truncate the rest of a line)."""
    out = []
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in "\"'":
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == c:
                    j += 1
                    break
                j += 1
            out.append(text[i:j])
            i = j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def check_driver(c_text, h_text):
    errs = []
    c_code = strip_c_comments(c_text)
    h_code = strip_c_comments(h_text)
    code = c_code + "\n" + h_code
    for m in FORBIDDEN_CALL_RE.finditer(code):
        errs.append(f"forbidden actuation call in code: {m.group(0)}")
    for tok in FORBIDDEN_CODE_TOKENS:
        if tok in code:
            errs.append(f"forbidden actuation token in code: {tok}")
    if "mt6375_charger_probe_guard" not in code:
        errs.append("probe guard missing")
    # Probe must return the guard result, and nothing else: any
    # other return in the .c (0, (0), a variable, a ternary) is
    # a path around the fail-closed refusal.
    returns = re.findall(r"\breturn\b[^;]*;", c_code)
    if returns != ["return mt6375_charger_probe_guard(data);"]:
        errs.append(f"probe must return only the guard, got: {returns}")
    # Guard must refuse on gate failure AND unconditionally, and
    # must never return anything but -ENODEV.
    h_returns = re.findall(r"\breturn\b[^;]*;", h_code)
    if h_returns != ["return -ENODEV;"] * 2:
        errs.append(f"guard must return -ENODEV twice, got: {h_returns}")
    if re.search(r"\.hw_validated\s*=\s*true", code):
        errs.append("hw_validated must stay false (HW=0)")
    if re.search(r"\.actuation_allowed\s*=\s*true", code):
        errs.append("actuation_allowed must stay false")
    if ".parent_i2c_addr = 0x34" not in code:
        errs.append("parent_i2c_addr must record DTS reservation 0x34")
    if '"mediatek,mt6375-chg"' not in code:
        errs.append("charger child compatible missing")
    if re.search(r'compatible\s*=\s*"mediatek,mt6375"', code):
        errs.append("driver must not claim the MFD parent compatible")
    return errs


def check_kconfig_config(kconfig_text, config_text):
    errs = []
    if "config CHARGER_MT6375" not in kconfig_text:
        errs.append("CHARGER_MT6375 Kconfig missing")
    if re.search(r"^\s*(default|def_bool|def_tristate)\b",
                 kconfig_text, flags=re.M):
        errs.append("CHARGER_MT6375 must have no default (off)")
    if re.search(r"^\s*(select|imply)\s+CHARGER_MT6375\b",
                 kconfig_text, flags=re.M):
        errs.append("nothing may select/imply CHARGER_MT6375")
    if re.search(r"^CONFIG_CHARGER_MT6375\s*=", config_text, flags=re.M):
        errs.append("config fragment must not enable CHARGER_MT6375")
    if "# CONFIG_CHARGER_MT6375 is not set" not in config_text:
        errs.append("config fragment must state not-set explicitly")
    return errs


def _node_block(text, label):
    """Brace-counted body of `label: name { ... };`, or None."""
    m = re.search(rf"\b{label}\s*:\s*[^{{]*\{{", text)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(text) and depth:
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
        i += 1
    return text[m.end():i - 1] if depth == 0 else None


def check_worktree_dts(dtsi_text, rodin_text, i2c_text, cfg_text):
    errs = []
    if 'compatible = "mediatek,mt6375";' not in dtsi_text:
        errs.append("DTS parent compatible mediatek,mt6375 missing")
    if "reg = <0x34>;" not in dtsi_text:
        errs.append("DTS parent reg <0x34> missing")
    for label, compat in (("mt6375_chg", "mediatek,mt6375-chg"),
                          ("mt6375_gauge", "mediatek,mt6375-gauge")):
        if f'compatible = "{compat}";' not in dtsi_text:
            errs.append(f"DTS {compat} missing")
    # Every MT6375 node must itself say disabled: a node without
    # a status property defaults to enabled in DT, so "all
    # statuses present are disabled" is not sufficient.
    for label in ("mt6375", "mt6375_chg", "mt6375_gauge"):
        block = _node_block(dtsi_text, label)
        if block is None:
            errs.append(f"DTS node {label} missing")
        elif 'status = "disabled";' not in (
                block.split("mt6375_chg")[0]
                if label == "mt6375" else block):
            errs.append(f"DTS node {label} must state status disabled")
    statuses = re.findall(r'status\s*=\s*"([^"]+)"', dtsi_text)
    if not statuses or any(s != "disabled" for s in statuses):
        errs.append(f"charger dtsi statuses must all be disabled: {statuses}")
    # No actuation/policy property assignments anywhere in the
    # fragment (comments may name them as deliberately omitted).
    prop_res = (
        r"interrupt[\w-]*", r"[\w-]*-suppl(?:y|ies)", r"supplies",
        r"pinctrl-\d+", r"[\w-]*-gpios?", r"gpios",
        r"charger,[\w-]*", r"pd_cp_manager", r"lk_charger",
        r"constant-charge[\w-]*", r"input-current[\w-]*",
        r"termination-current[\w-]*", r"monitored-battery",
    )
    for prop in prop_res:
        if re.search(rf"^\s*{prop}\s*=", dtsi_text, flags=re.M):
            errs.append(f"charger dtsi must not assign property: {prop}")
    # Board DTS re-asserts disabled for the whole subtree.
    for label in ("mt6375", "mt6375_chg", "mt6375_gauge"):
        m = re.search(rf"&{label}\s*\{{\s*status\s*=\s*\"([^\"]+)\"",
                      rodin_text)
        if not m or m.group(1) != "disabled":
            errs.append(f"rodin.dts &{label} must re-assert disabled")
    # Parent bus i2c5 disabled.
    m = re.search(r"i2c5:\s*i2c@11f01000\s*\{(.*?)\n\t\t\};",
                  i2c_text, flags=re.S)
    if not m or 'status = "disabled";' not in m.group(1):
        errs.append("i2c5 (0x11f01000) must stay disabled")
    if re.search(r'status\s*=\s*"okay"', dtsi_text):
        errs.append("charger dtsi must contain no status okay")
    # Existing config fragment enables no MT6375/charger driver.
    if re.search(r"^CONFIG_(CHARGER_MT6375|.*MT6375.*)\s*=[ym]",
                 cfg_text, flags=re.M):
        errs.append("worktree config must not enable an MT6375 driver")
    return errs


def main():
    base = WORKTREE / "arch/arm64"
    try:
        dtsi = (base / "boot/dts/mediatek/mt6899-charger-battery.dtsi").read_text()
        rodin = (base / "boot/dts/mediatek/mt6899-rodin.dts").read_text()
        i2c = (base / "boot/dts/mediatek/mt6899-i2c-spi.dtsi").read_text()
        cfg = (base / "configs/rodin-73-charger-battery.config").read_text()
    except OSError as exc:
        print(f"FAIL: cannot read worktree (read-only audit): {exc}",
              file=sys.stderr)
        return 1
    drv = STAGING / "drivers/power/supply"
    errs = []
    errs += check_worktree_dts(dtsi, rodin, i2c, cfg)
    errs += check_driver((drv / "charger-mt6375.c").read_text(),
                         (drv / "charger-mt6375.h").read_text())
    errs += check_kconfig_config(
        (drv / "Kconfig.mt6375").read_text(),
        (STAGING / "arch/arm64/configs/rodin-73-charger-mt6375.config").read_text())
    if errs:
        for e in errs:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("PASS charger-mt6375 fail-closed: DTS triplo-disabled, "
          "probe -ENODEV, zero atuacao, config off")
    return 0


if __name__ == "__main__":
    sys.exit(main())
