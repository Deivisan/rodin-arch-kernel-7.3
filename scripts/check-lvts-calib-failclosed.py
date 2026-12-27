#!/usr/bin/env python3
"""Gate: MT6899 LVTS calibration header stays fail-closed.

HW=0, NAO-FLASHABLE.  Fails if the header loses the per-cell
presence check, the fallback/provider/range proof checks, the
-ERANGE rejection, or gains a success path in the enable gate
/ coefficient extraction, a hardcoded default coefficient, or
the vendor temperature term.  No value is proven, so no value
may appear as a default.
"""
import re
import sys
from pathlib import Path

REQUIRED = [
    "52U, 8U, 4U, 12U, 20U, 4U, 4U, 8U, 4U",   # exact cell lengths
    "!proof->fallback_known || proof->fallback_active",
    "!proof->provider_proven",
    "if (!any_nonzero || !any_not_ones)",       # per-cell presence
    "proof->num_ranges != MT6899_LVTS_CALIB_NUM_WORDS",
    "words[i] < proof->ranges[i].min",
    "words[i] > proof->ranges[i].max",
    "return -ERANGE;",
    "return -ENODATA;",
    "first += count;",          # offsets derived from lengths
    "first != MT6899_LVTS_CALIB_NUM_WORDS",
]
FORBIDDEN = [
    "cell_offsets",             # redundant table can drift
    "280000", "14437",          # vendor temperature term: not proven here
    "DEFAULT_COEF", "default_coef", "fallback_coef",
]
# Extraction must never yield a value, in any spelling.
FORBIDDEN_RE = [
    r"\*\s*out\s*=(?!=)", r"\bout\s*\[\s*0\s*\]\s*=(?!=)",
    r"\bmemcpy\s*\(\s*out\b", r"\*\(\s*out\s*\)\s*=(?!=)",
]
# Probe wiring: the gate must be consulted, not an orphan header.
DRIVER_REQUIRED = [
    '#include "mt6899-lvts-calib.h"',
    "mt6899_lvts_calib_enable_gate(NULL, NULL, NULL)",
    "if (calib_gate)",
]


def strip_comments(text: str) -> str:
    """Tokens in comments prove nothing; check code only."""
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def function_body(text: str, name: str) -> str:
    start = text.find(name)
    if start < 0:
        return ""
    brace = text.find("{", start)
    depth = 0
    for i in range(brace, len(text)):
        depth += (text[i] == "{") - (text[i] == "}")
        if depth == 0:
            return text[brace:i + 1]
    return ""


def check(text: str, driver_text: str | None = None) -> list[str]:
    text = strip_comments(text)
    errors = [f"missing: {token}" for token in REQUIRED
              if token not in text]
    errors += [f"forbidden: {token}" for token in FORBIDDEN
               if token in text]
    errors += [f"forbidden: {pat}" for pat in FORBIDDEN_RE
               if re.search(pat, text)]
    if driver_text is not None:
        driver = strip_comments(driver_text)
        errors += [f"driver missing: {token}"
                   for token in DRIVER_REQUIRED
                   if token not in driver]
    for fn in ("mt6899_lvts_calib_enable_gate",
               "mt6899_lvts_calib_coefficient"):
        body = function_body(text, fn)
        if not body:
            errors.append(f"missing function: {fn}")
        elif re.search(r"return\s*\(?\s*0\s*\)?\s*;", body):
            errors.append(f"success path in {fn}")
        elif "return -ENODEV;" not in body:
            errors.append(f"no -ENODEV refusal in {fn}")
    # No hardcoded proven-range instance may sneak in.
    if re.search(r"calib_range\s+\w+\s*(\[\w*\])?\s*=\s*\{", text):
        errors.append("hardcoded range table instance")
    return errors


def main(argv: list[str]) -> int:
    path = Path(argv[1]) if len(argv) > 1 else Path(
        "drivers/thermal/mt6899-lvts-calib.h")
    # Enforce probe wiring when the driver sits beside the
    # header (real tree); a lone mutant header has no sibling.
    driver = path.parent / "mt6899-lvts.c"
    errors = check(path.read_text(),
                   driver.read_text() if driver.exists() else None)
    if errors:
        for error in errors:
            print(f"FAIL {path}: {error}")
        return 1
    print(f"PASS {path}: LVTS calibration gate fail-closed, HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
