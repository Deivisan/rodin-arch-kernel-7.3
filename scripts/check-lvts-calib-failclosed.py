#!/usr/bin/env python3
"""Gate: MT6899 LVTS calibration header stays fail-closed.

HW=0, NAO-FLASHABLE.  Fails if the header loses the per-cell
presence check, the cross-cell coefficient uniqueness check,
the single-sentinel-word rejection, the degenerate-range
rejection, the fallback/provider/range proof checks, the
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
    # Offsets derivados dos lengths exatos (sem tabela separada,
    # 0042): 0,13,15,16,19,24,25,26,28 words. Pinar a derivacao.
    "unsigned int first = 0;",
    "mt6899_lvts_calib_cell_lengths[cell] / 4U",
    "first += count;",
    "!proof->fallback_known || proof->fallback_active",
    "!proof->provider_proven",
    "if (!any_nonzero || !any_not_ones)",       # per-cell presence
    # Binary pattern (<=2 distinct words over all 29, e.g.
    # alternating test values) is missing data like constant
    # fill; per-cell presence alone passes it.
    "words[j] == words[i]",
    "distinct_words <= 2U",
    # Unicidade entre celulas: a coefficient word duplicated
    # in a different cell (two sensors sharing one word) is
    # copied/aliased data; per-cell presence, the binary
    # pattern check and in-range values all pass it.  Pin
    # the pairwise cross-cell comparison and its derived
    # offsets (no offset table to drift).
    "for (b = a + 1U;",
    "words[first_a + x] ==",
    "words[first_b + y])",
    "first_b += count_b;",
    "first_a += count_a;",
    "proof->num_ranges != MT6899_LVTS_CALIB_NUM_WORDS",
    # Degenerate range (min == max) restates the word
    # instead of bounding it: rejected like an inverted
    # range, so the comparison must be >=, never > alone.
    "proof->ranges[i].min >= proof->ranges[i].max",
    # Single sentinel word is missing/saturated data
    # (-ENODATA), not merely out of range, even when its
    # cell stays live via its other words.
    "words[i] == 0U || words[i] == 0xffffffffU",
    # Sentinel-inclusive range (min==0 OR max==all-ones) is
    # rejected: either half alone admits a missing/saturated
    # word; && would only catch the vacuous full-u32 range.
    "proof->ranges[i].min == 0U ||",
    "proof->ranges[i].max == 0xffffffffU",
    "words[i] < proof->ranges[i].min",
    "words[i] > proof->ranges[i].max",
    "return -ERANGE;",
    "return -ENODATA;",
    "first += count;",          # offsets derived from lengths
    "first != MT6899_LVTS_CALIB_NUM_WORDS",
    # Per-cell extraction gate: cell bound, strict in-cell
    # word bound (== count is the next cell, an alias), flat
    # index derived from the exact lengths, delegation to
    # the flat gate (which owns proof + -ENODEV).
    "cell >= MT6899_LVTS_CALIB_NUM_CELLS",
    "word_in_cell >=",
    "first += mt6899_lvts_calib_cell_lengths[i] / 4U;",
    "first + word_in_cell",
    "mt6899_lvts_calib_coefficient(lengths, words, proof,",
]
FORBIDDEN = [
    "cell_offsets",             # redundant table can drift
    "280000", "14437",          # vendor temperature term: not proven here
    "DEFAULT_COEF", "default_coef", "fallback_coef",
]
# Extraction must never yield a value, in any spelling.
FORBIDDEN_RE = [
    r"\*\s*out\s*(=(?!=)|\+\+|--|\+=|-=)",
    r"\bout\s*\[[^\]]*\]\s*=(?!=)",
    r"\bout\s*(\+\+|--|\+=|-=)",
    r"\*\s*\(?\s*(\+\+|--)\s*out\b",
    r"\bmem(?:cpy|set|move)\s*\(\s*out\b",
    r"\*\(\s*out\s*\)\s*=(?!=)",
]
# Only these return expressions may exist, per function: a
# conditional success/leak (return words[index], ternary 0,
# magic-word early return 0) is not in the whitelist.
ALLOWED_RETURNS = {
    "mt6899_lvts_calib_validate_proof":
        {"-EINVAL", "-ENODATA", "-ERANGE", "0"},
    "mt6899_lvts_calib_enable_gate": {"ret", "-ENODEV"},
    "mt6899_lvts_calib_coefficient": {"-EINVAL", "ret", "-ENODEV"},
    # Delegates to the flat gate; no success/-ENODEV of its own.
    "mt6899_lvts_calib_cell_coefficient": {"-EINVAL", "ret"},
}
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
    for fn, allowed in ALLOWED_RETURNS.items():
        body = function_body(text, fn)
        if not body:
            errors.append(f"missing function: {fn}")
            continue
        returns = [re.sub(r"[\s()]", "", expr) for expr in
                   re.findall(r"return\s+([^;]+);", body)]
        for expr in returns:
            if expr not in allowed:
                errors.append(f"non-whitelisted return in {fn}: {expr}")
        if fn == "mt6899_lvts_calib_validate_proof":
            # The single success return is the final statement:
            # an early/magic-word return 0 bypasses every proof.
            if returns.count("0") != 1 or not returns or \
                    returns[-1] != "0":
                errors.append("validate success return not final/unique")
        elif fn == "mt6899_lvts_calib_cell_coefficient":
            # No refusal of its own: it must delegate to the
            # flat gate, never decide success/-ENODEV itself.
            if "mt6899_lvts_calib_coefficient(lengths, words, proof," \
                    not in body:
                errors.append(f"no flat-gate delegation in {fn}")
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
