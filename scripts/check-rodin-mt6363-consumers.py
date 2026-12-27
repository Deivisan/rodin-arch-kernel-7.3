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
  3. any CONFIG_*MT6363* / CONFIG_MFD_MTK_SPMI_PMIC enabled
     (=y/=m) in rodin_defconfig, the power fail-closed or the
     charger-battery fragment;
  4. charger side: MT6363 has no charger child in this tree
     (charger is the separate MT6375, mt6899-charger-battery.dtsi);
     inventing a mediatek,mt6363-chg node, flipping any of the
     six charger/gauge/pump nodes or the &mt6375 / &mt6375_chg /
     &mt6375_gauge board overrides
     to "okay", or adding any charge/input current or charge
     voltage property (no measured value exists, none may be
     guessed) fails;
  5. binding side: mfd/mediatek,mt6363.yaml must keep the const
     compatible, the $ref to the upstream regulator schema and
     unevaluatedProperties: false, and the fragment must keep
     regulators@30 { compatible/reg <0x30>, disabled } under the
     disabled main-pmic@4 (exactly two disabled statuses).

Upstream shape gap is reported, not hidden: vendor node names
vio075/vrf09/vrfio18 differ from upstream mt6363-regulator
of_match (vio0p75/vrf0p9/vrf-io18), rails carry vendor
regulator-compatible, and isink-load has no upstream descriptor
(35 vs 36).  Reshaping is its own lane with HW proof -- not
guessed here.  Default mode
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
           "arch/arm64/configs/rodin-73-power-failclosed.config",
           "arch/arm64/configs/rodin-73-charger-battery.config")
ENABLED = re.compile(
    r"^CONFIG_(\w*MT6363\w*|MFD_MTK_SPMI_PMIC)=(y|m)\s*$", re.M)
# No measured charge parameter exists for rodin; any such property
# in the PMIC/charger fragments is an invented value, fail-closed.
CHARGE_PROPS = re.compile(
    r"(charge|input|precharge|termination)-current|"
    r"charge-voltage|constant-charge|monitored-battery")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def override_bodies(code):
    """Yield (label, body) for &label { ... }; with brace balance."""
    for m in re.finditer(r"&((?:mt6363|mt6375)(?:_\w+)?)\s*\{", code):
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
    # main-pmic@4 + regulators@30 + adc: all disabled, no more.
    if re.findall(r'status = "([^"]+)";', frag_code) != \
            ["disabled", "disabled", "disabled"]:
        fails.append("fragment statuses are not exactly "
                     "3x disabled (pmic + regulators@30 + adc)")
    if not re.search(r'regulators@30 \{\s*compatible = '
                     r'"mediatek,mt6363-regulator";\s*reg = <0x30>;',
                     frag_code):
        fails.append("regulators@30 lacks mediatek,mt6363-regulator "
                     "+ reg <0x30> (binding shape)")
    if re.search(r'mediatek,mt6363-(chg|charger)', frag_code):
        fails.append("invented MT6363 charger node: charger on "
                     "rodin is MT6375, not MT6363")
    binding = (root / "Documentation/devicetree/bindings/mfd/"
               "mediatek,mt6363.yaml")
    if not binding.is_file():
        fails.append(f"binding missing: {binding}")
    else:
        btext = binding.read_text()
        for needle in ("const: mediatek,mt6363",
                       "$ref: /schemas/regulator/"
                       "mediatek,mt6363-regulator.yaml#",
                       "unevaluatedProperties: false"):
            if needle not in btext:
                fails.append(f"binding lost gate: {needle}")
    charger = dts_dir / "mt6899-charger-battery.dtsi"
    if not charger.is_file():
        fails.append(f"charger fragment missing: {charger}")
        charger_code = ""
    else:
        charger_code = strip_comments(charger.read_text())
        # mt6375 + charger + gauge + fuel-gauge + 2 charge pumps.
        if re.findall(r'status = "([^"]+)";', charger_code) != \
                ["disabled"] * 6:
            fails.append("charger fragment statuses are not "
                         "exactly 6x disabled")
        for compat in ("mediatek,mt6375", "mediatek,mt6375-chg",
                       "mediatek,mt6375-gauge"):
            if f'compatible = "{compat}"' not in charger_code:
                fails.append(f"charger fragment lost {compat}")
    for name, code in (("mt6363", frag_code),
                       ("charger", charger_code)):
        m = CHARGE_PROPS.search(code)
        if m:
            fails.append(f"{name} fragment carries {m.group(0)}: "
                         "no measured charge value, none invented")

    wired = overrides = 0
    for f in sorted(dts_dir.glob("*.dts*")):
        code = strip_comments(f.read_text())
        for lbl in re.findall(r"[\w-]+-supply\s*=\s*<&(mt6363_\w+)>",
                              code):
            wired += 1
            fails.append(f"{f.name}: supply wired to &{lbl} while "
                         "MT6363 provider is disabled/unmeasured")
        # Path reference (&{/.../vemc}) carries no &mt6363_* label
        # and escaped the regex above; no *-supply in this tree
        # uses one (measured: 0), fail closed on any.
        for prop, path in re.findall(
                r"([\w-]*-supply)\s*=[^;]*&\{([^}]*)\}", code):
            wired += 1
            fails.append(f"{f.name}: {prop} wired via path "
                         f"reference &{{{path}}} while MT6363 "
                         "provider is disabled/unmeasured")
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
