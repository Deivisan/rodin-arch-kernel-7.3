#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""MT6363 consumer/enablement guard (rodin MT6899, Linux 7.3).

NAO-FLASHABLE, HW=0.  The in-tree check-rodin-mt6363-disabled.py
validates the fragment itself (36 vendor rails, disabled, no
always-on).  This checker covers what it cannot see, i.e. every
way another file could power a rail behind its back:

  1. any *-supply = <&mt6363_*> wired in any mediatek DTS/DTSI
     (APU vsram/vbuck2, fingerprint vufs18, UFS vemc, MMC vio18
     are vendor consumers; wiring before the SPMI+regulator
     provider is measured would claim a disabled PMIC);
  2. any &mt6363 / &mt6363_<rail> override block flipping
     status to "okay" or adding regulator-always-on/boot-on;
  3. CONFIG_REGULATOR_MT6363 / CONFIG_MFD_MT6363 enabled (=y/=m)
     in rodin_defconfig or the power fail-closed fragment.

Upstream shape gap is reported, not hidden: vendor node names
vio075/vrf09/vrfio18 differ from upstream mt6363-regulator
of_match (vio0p75/vrf0p9/vrf-io18), regulators{} lacks
compatible="mediatek,mt6363-regulator" + reg base, rails carry
vendor regulator-compatible, and isink-load has no upstream
descriptor (35 vs 36).  Reshaping needs the upstream reg base
from the real 7.3 binding -- not guessed here.  Default mode
prints these as BLOCKER lines and still passes the safety
invariants; --strict-upstream turns them into FAILs.

Usage: check-rodin-mt6363-consumers.py [--strict-upstream] [root]
"""
import pathlib
import re
import sys

RENAMES = {"vio075": "vio0p75", "vrf09": "vrf0p9",
           "vrfio18": "vrf-io18"}
CONFIGS = ("arch/arm64/configs/rodin_defconfig",
           "arch/arm64/configs/rodin-73-power-failclosed.config")
ENABLED = re.compile(
    r"^CONFIG_(REGULATOR_MT6363|MFD_MT6363|MFD_MTK_SPMI_PMIC)"
    r"=(y|m)\s*$", re.M)


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def override_bodies(code):
    """Yield (label, body) for &label { ... }; with brace balance."""
    for m in re.finditer(r"&(mt6363(?:_\w+)?)\s*\{", code):
        depth, i = 1, m.end()
        while i < len(code) and depth:
            depth += {"{": 1, "}": -1}.get(code[i], 0)
            i += 1
        yield m.group(1), code[m.end():i - 1]


def main(argv):
    strict = "--strict-upstream" in argv
    args = [a for a in argv[1:] if not a.startswith("--")]
    root = (pathlib.Path(args[0]) if args else
            pathlib.Path(__file__).resolve().parent.parent)
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    frag = dts_dir / "mt6899-mt6363.dtsi"
    fails, blockers = [], []
    if not frag.is_file():
        print(f"FAIL: fragment missing: {frag}")
        return 1
    frag_code = strip_comments(frag.read_text())
    if re.findall(r'status = "([^"]+)";', frag_code) != ["disabled"]:
        fails.append("fragment status is not exactly [disabled]")

    wired = overrides = 0
    for f in sorted(dts_dir.glob("*.dts*")):
        code = strip_comments(f.read_text())
        for lbl in re.findall(r"[\w-]+-supply\s*=\s*<&(mt6363_\w+)>",
                              code):
            wired += 1
            fails.append(f"{f.name}: supply wired to &{lbl} while "
                         "MT6363 provider is disabled/unmeasured")
        if f.resolve() == frag.resolve():
            continue
        for lbl, body in override_bodies(code):
            overrides += 1
            if re.search(r'status\s*=\s*"okay"', body):
                fails.append(f"{f.name}: &{lbl} override status=okay")
            for bad in ("regulator-always-on", "regulator-boot-on"):
                if bad in body:
                    fails.append(f"{f.name}: &{lbl} override {bad}")

    enabled = []
    for rel in CONFIGS:
        cfg = root / rel
        if not cfg.is_file():
            fails.append(f"config missing: {rel}")
            continue
        for sym, val in ENABLED.findall(cfg.read_text()):
            enabled.append(f"{sym}={val}")
            fails.append(f"{rel}: CONFIG_{sym}={val} enables MT6363 "
                         "provider before DTS shape/SPMI IRQ proof")

    nodes = re.findall(r"mt6363_\w+: ([\w-]+) \{", frag_code)
    for old, new in RENAMES.items():
        if old in nodes:
            blockers.append(f"rail node {old} != upstream {new}")
    if "isink-load" in nodes:
        blockers.append("isink-load: no upstream descriptor (36 vs 35)")
    if 'compatible = "mediatek,mt6363-regulator"' not in frag_code:
        blockers.append('regulators{} lacks compatible='
                        '"mediatek,mt6363-regulator" + reg base '
                        "(upstream value not in this tree; no guess)")
    if "regulator-compatible" in frag_code:
        blockers.append("regulator-compatible is vendor shape; "
                        "upstream matches rail node names")

    print(f"rails={len(nodes)} supplies-wired={wired} "
          f"overrides={overrides} provider-configs={enabled or 'off'}")
    for b in blockers:
        print(f"{'FAIL' if strict else 'BLOCKER'}: {b}")
    for f in fails:
        print(f"FAIL: {f}")
    if fails or (strict and blockers):
        return 1
    print("verify OK: no MT6363 supply/override/provider enablement; "
          "disabled, zero always-on (NAO-FLASHABLE HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
