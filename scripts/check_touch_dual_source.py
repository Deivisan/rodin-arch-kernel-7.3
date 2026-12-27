#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed gate: rodin touch dual-source (Goodix/FocalTech).

NAO-FLASHABLE, HW=0.  The rodin touch is dual-source on ONE SPI
child (spi1 CS0, IRQ GPIO9, reset GPIO134): the same
xiaomi,touch-spi node carries the goodix,* set (GT9916R, first
source) and the focaltech,* set (FT3683G, second source).  Which
controller is fitted is a runtime probe question that has NOT
been measured on 7.3, and the shared INT line IRQ-storms on the
proven 6.6 hardware (~135 IRQ/s, GPIO9 stuck low).  Selection
of one source is therefore only allowed with proof; enabling
both is never allowed.

Rules, all must hold or exit 1 (missing/unparseable input also
fails closed):
  1. Shape: exactly one touch@0 definition across the two touch
     fragments, carrying BOTH goodix,* and focaltech,* property
     sets, compatible exactly "xiaomi,touch-spi".  A per-vendor
     compatible (goodix,gt9916r / focaltech,ft3683g) on the node
     would let a skeleton driver bind without selection proof.
  2. DT: every status assignment to goodix_touch / &spi1 in
     ANY arch/arm64/boot/dts/mediatek/*.dts|*.dtsi|*.dtso is
     "disabled", UNLESS a valid proof file is given (rule 4);
     a second touch@0 definition anywhere there also fails.
     Scanning only the two fragments + rodin.dts would let a
     new .dtsi flip the node (or add the other source as a
     second CS0 child) unseen.  Unknown status values fail.
  3. Config exclusivity across rodin_defconfig, the touch
     fragments AND every other arch/arm64/configs/*.config /
     *_defconfig present (a new fragment enabling the other
     source must not bypass the gate); the named CFG_FILES
     must exist or the gate fails closed:
     CONFIG_TOUCHSCREEN_GOODIX_GT9916R and
     CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G are NEVER both enabled
     (=m/=y) -- they would compete for the same CS0/IRQ/reset.
     Neither may be =y (both Kconfig fragments are module-only,
     "depends on m").  Conflicting assignments for one symbol
     (enabled in one file, "not set" in another) fail: ambiguous
     selection is not selection.
  4. Proof (--proof proof.json), required to enable the DT node
     and to name the selected source; exactly one source:
       {"source": "goodix"|"focaltech",
        "chip_id_measured": "<non-empty string>",
        "irq_delta_60s": <= 5,
        "real_touch_observed": true,
        "deivison_ok": true}
     With a valid proof the DT node may be "okay" only if the
     proven source's driver is =m and the other source is off.
     A proof naming both sources, a storm-level IRQ delta, or a
     missing explicit OK fails.  This gate never authorizes
     flash/reboot/UFS; check_display_touch_disabled.py remains
     the stricter DT-disabled layer until that lane is retired
     by a measured selection.

Usage: check_touch_dual_source.py [--root DIR] [--proof JSON]
Exit: 0 PASS, 1 FAIL (violated or unprovable).
"""
import argparse
import json
import re
import sys
from pathlib import Path

DTS_FILES = (
    "arch/arm64/boot/dts/mediatek/mt6899-touch-goodix.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-touch-focaltech.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
)
CFG_FILES = (
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/rodin-73-display-touch.config",
    "arch/arm64/configs/rodin-73-touch-goodix.config",
)
SYMBOLS = {
    "goodix": "CONFIG_TOUCHSCREEN_GOODIX_GT9916R",
    "focaltech": "CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G",
}
BLOCK_RE = re.compile(r"(?:&(?:goodix_touch|spi1)|goodix_touch\s*:\s*touch@0)\s*\{")
STATUS_RE = re.compile(r'status\s*=\s*"([^"]*)"\s*;')
COMPAT_RE = re.compile(r"compatible\s*=\s*([^;]+);")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def blocks(text):
    """Yield bodies of goodix_touch/spi1 blocks (brace-matched)."""
    for m in BLOCK_RE.finditer(text):
        depth, i = 1, m.end()
        while i < len(text) and depth:
            depth += {"{": 1, "}": -1}.get(text[i], 0)
            i += 1
        if depth:
            raise ValueError("unbalanced braces in touch block")
        yield text[m.end():i - 1]


def parse_config(text, symbol):
    vals = set()
    for line in text.splitlines():
        m = re.match(rf"{symbol}\s*=\s*([ym])\b", line.strip())
        if m:
            vals.add(m.group(1))
        elif line.strip() == f"# {symbol} is not set":
            vals.add("n")
    return vals


def load_proof(path):
    proof = json.loads(Path(path).read_text())
    if not isinstance(proof, dict):
        raise ValueError("proof is not a JSON object")
    source = proof.get("source")
    if not isinstance(source, str) or source not in SYMBOLS:
        raise ValueError(f"proof source must be exactly one of "
                         f"{sorted(SYMBOLS)}, got {source!r}")
    if not str(proof.get("chip_id_measured", "")).strip():
        raise ValueError("proof lacks measured chip_id_measured")
    irq = proof.get("irq_delta_60s")
    if (not isinstance(irq, (int, float)) or isinstance(irq, bool)
            or not 0 <= irq <= 5):  # also rejects NaN/inf/negative
        raise ValueError(f"proof irq_delta_60s must be 0..5, got {irq!r}")
    if proof.get("real_touch_observed") is not True:
        raise ValueError("proof lacks real_touch_observed=true")
    if proof.get("deivison_ok") is not True:
        raise ValueError("proof lacks deivison_ok=true")
    return source


def check(root, proof_path=None):
    errors = []
    root = Path(root)
    dts = {}
    for rel in DTS_FILES:
        p = root / rel
        if not p.is_file():
            errors.append(f"missing {rel} (fail-closed)")
    for rel in CFG_FILES:
        if not (root / rel).is_file():
            errors.append(f"missing {rel} (fail-closed)")
    if errors:
        return errors
    # Every mediatek DTS source present, not just the named three:
    # a stray fragment must not flip/add the touch node unseen.
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    for p in sorted(dts_dir.glob("*")):
        if p.suffix in (".dts", ".dtsi", ".dtso") and p.is_file():
            dts[str(p.relative_to(root))] = strip_comments(
                p.read_text(errors="replace"))

    frag = dts[DTS_FILES[0]] + dts[DTS_FILES[1]]
    n_touch = sum(len(re.findall(r"\btouch@0\s*\{", t))
                  for t in dts.values())
    if n_touch != 1:
        errors.append(f"expected exactly one touch@0 definition, "
                      f"found {n_touch} (segundo filho CS0 = outra fonte)")
    for prefix in ("goodix,", "focaltech,"):
        if prefix not in frag:
            errors.append(f"dual-source set {prefix}* missing")
    for rel, text in dts.items():
        for body in blocks(text):
            for compat in COMPAT_RE.findall(body):
                if compat.strip() != '"xiaomi,touch-spi"':
                    errors.append(f"{rel}: touch compatible {compat.strip()} "
                                  "!= \"xiaomi,touch-spi\" (bind sem prova)")

    statuses = []
    try:
        for rel, text in dts.items():
            for body in blocks(text):
                statuses += [(rel, s) for s in STATUS_RE.findall(body)]
    except ValueError as exc:
        errors.append(str(exc))
    if not statuses:
        errors.append("no touch status assignment found (fail-closed)")
    unknown = [s for _, s in statuses if s not in ("disabled", "okay", "ok")]
    if unknown:
        errors.append(f"unknown touch status values: {unknown}")
    dt_enabled = any(s in ("okay", "ok") for _, s in statuses)

    cfg_paths = [root / rel for rel in CFG_FILES]
    cfg_dir = root / "arch/arm64/configs"
    if cfg_dir.is_dir():
        cfg_paths += [p for p in sorted(cfg_dir.glob("*"))
                      if p.is_file() and p not in cfg_paths
                      and (p.suffix == ".config"
                           or p.name.endswith("_defconfig"))]
    cfg = {}
    for source, symbol in SYMBOLS.items():
        vals = set()
        for p in cfg_paths:
            vals |= parse_config(p.read_text(errors="replace"), symbol)
        cfg[source] = vals
        if len(vals) > 1:
            errors.append(f"{symbol}: conflicting assignments {sorted(vals)}")
        if "y" in vals:
            errors.append(f"{symbol}=y: module-only (depends on m), nunca built-in")
    enabled = [s for s, v in cfg.items() if v & {"m", "y"}]
    if len(enabled) > 1:
        errors.append(f"dual-source: BOTH drivers enabled {enabled} "
                      "(mesmo CS0/IRQ9/reset134) -- nunca os dois")

    if dt_enabled:
        if not proof_path:
            errors.append("touch DT enabled sem prova de selecao (--proof)")
        else:
            try:
                source = load_proof(proof_path)
            except (OSError, ValueError, json.JSONDecodeError) as exc:
                errors.append(f"invalid proof: {exc}")
            else:
                other = "focaltech" if source == "goodix" else "goodix"
                if cfg[source] != {"m"}:
                    errors.append(f"proven source {source} driver must be =m, "
                                  f"got {sorted(cfg[source]) or 'absent'}")
                if cfg[other] & {"m", "y"}:
                    errors.append(f"non-selected source {other} still enabled")
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--proof")
    args = ap.parse_args(argv)
    errors = check(args.root, args.proof)
    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        return 1
    print("PASS: touch dual-source fail-closed "
          "(DT disabled ou selecao provada de fonte unica; nunca os dois)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
