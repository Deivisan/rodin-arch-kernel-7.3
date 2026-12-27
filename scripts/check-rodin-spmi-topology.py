#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed SPMI topology gate for the MT6363 main PMIC (rodin 7.3).

Complement, not duplicate: check-rodin-mt6363-disabled.py pins the
36 rails, check-rodin-mt6363-consumers.py (noite-2112/07) pins
consumer supplies / charger / MT6363 configs in 3 files, and
check-rodin-watchdog-rtc-suspend.py pins &spmi status=okay flips.
None of them pins the bus itself, so a swapped pmif/spmimst reg
window, a USID typo (main-pmic@4 with reg <0x5 0>), a duplicated
USID, a fourth SPMI child, or CONFIG_SPMI=y dropped into any
other rodin-73-*.config fragment passed every gate.  This checker
closes exactly that, HW=0 NAO-FLASHABLE, nothing enabled:

  1. bus node spmi@1cc04000: compatible, the 6 reg windows and
     reg-names in exact order (binding mediatek,mt6899-spmi),
     #address-cells=<2> #size-cells=<0> #interrupt-cells=<3>;
  2. direct SPMI children are exactly MT6363 main-pmic@4 (in
     mt6899-mt6363.dtsi under &spmi), MT6368 second-pmic@5 and
     MT6685 mt6685@9 (in mt6899.dtsi): unit-address == reg USID,
     reg second cell 0, USIDs unique, IRQ tuple exactly
     <USID 0 4> for mt6363/mt6368, mt6685 keeps its legacy
     2-cell domain with rtc interrupts <0x9 0> (documented gate,
     not converted by invention).  The fragment is censused too:
     exactly one &spmi block whose only direct child is
     main-pmic@4, exactly one interrupts/interrupt-parent in the
     whole fragment (no child consumes the unproven MT6363 IRQ
     domain yet) and no interrupts-extended/interrupt-map(-mask)
     remapping the tuple in the fragment or the bus head -- a
     duplicate sibling/second &spmi block otherwise reuses a
     USID+IRQ tuple past every search-based gate;
  3. every arch/arm64/configs/rodin*.config fragment plus
     rodin_defconfig: SPMI/SPMI_MTK_PMIF/MFD_MTK_SPMI_PMIC/
     MFD_MT6363/REGULATOR_MT6363 never =y/=m, and SPMI +
     SPMI_MTK_PMIF stay explicitly off in defconfig and the
     power fail-closed fragment (deleting the pin fails);
  4. mfd/mediatek,mt6363.yaml pins status const disabled and
     requires status+interrupts, so a DTS-only flip fails
     dtbs_check (same precedent as the SPMI bus binding).
"""
import argparse
import pathlib
import re
import sys

DTS = "arch/arm64/boot/dts/mediatek"
WINDOWS = [(0x1CC04000, 0x8FF), (0x1CC01000, 0x100),
           (0x1C020000, 0x8FF), (0x1CC01800, 0x100),
           (0x1C014000, 0x8FF), (0x1CC08000, 0x100)]
NAMES = ["pmif", "spmimst", "pmif-m2", "spmimst-m2",
         "pmif-p", "spmimst-p"]
# label, node, usid, file, irq cells (None = legacy mt6685 shape)
CHILDREN = (("mt6363", "main-pmic", 4, "mt6899-mt6363.dtsi", 3),
            ("mt6368", "second-pmic", 5, "mt6899.dtsi", 3),
            ("mt6685_mfd", "mt6685", 9, "mt6899.dtsi", 2))
ARMING = ("SPMI", "SPMI_MTK_PMIF", "MFD_MTK_SPMI_PMIC",
          "MFD_MT6363", "REGULATOR_MT6363")
PINNED_OFF = ("arch/arm64/configs/rodin_defconfig",
              "arch/arm64/configs/rodin-73-power-failclosed.config")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def body_of(code, pattern):
    m = re.search(pattern, code)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(code) and depth:
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        i += 1
    return code[m.end():i - 1] if depth == 0 else None


def cells(body, prop):
    m = re.search(rf"(?<![\w-]){re.escape(prop)}\s*=\s*<([^>]*)>;",
                  body or "")
    if not m:
        return None
    try:
        return [int(t, 0) for t in m.group(1).split()]
    except ValueError:
        return None


def direct_children(body):
    """Depth-1 nodes with a unit address: [(name, unit-addr)]."""
    direct, depth = [], 0
    for line in (body or "").splitlines():
        if depth == 0:
            m = re.match(r"\s*(?:\w+:\s*)?([a-z0-9-]+)@([0-9a-f]+)\s*\{",
                         line)
            if m:
                direct.append((m.group(1), int(m.group(2), 16)))
        depth += line.count("{") - line.count("}")
    return direct


REMAP = ("interrupts-extended", "interrupt-map",
         "interrupt-map-mask")


def check(root):
    fails = []
    texts = {}
    for name in ("mt6899.dtsi", "mt6899-mt6363.dtsi"):
        p = root / DTS / name
        if not p.is_file():
            return [f"missing {DTS}/{name}"]
        texts[name] = strip_comments(p.read_text())

    bus = body_of(texts["mt6899.dtsi"], r"\bspmi:\s*spmi@1cc04000\s*\{")
    if bus is None:
        return ["spmi: spmi@1cc04000 node missing in mt6899.dtsi"]
    # Bus props live before the first child node.
    head = bus.split("{", 1)[0]
    if 'compatible = "mediatek,mt6899-spmi";' not in head:
        fails.append("spmi compatible != mediatek,mt6899-spmi")
    reg = re.search(r"(?<![\w-])reg\s*=\s*(.*?);", head, re.S)
    got = [(int(a, 0), int(b, 0)) for a, b in re.findall(
        r"<0\s+(0x[0-9a-fA-F]+)\s+0\s+(0x[0-9a-fA-F]+)>",
        reg.group(1) if reg else "")]
    if got != WINDOWS:
        fails.append(f"spmi reg windows {got} != pinned {WINDOWS} "
                     "(pmif/spmimst order is the binding contract)")
    names = re.search(r'reg-names\s*=\s*(.*?);', head, re.S)
    if re.findall(r'"([^"]+)"', names.group(1) if names else "") != NAMES:
        fails.append(f"spmi reg-names != {NAMES}")
    for prop, want in (("#address-cells", [2]), ("#size-cells", [0]),
                       ("#interrupt-cells", [3])):
        if cells(head, prop) != want:
            fails.append(f"spmi {prop} != <{want[0]}>")
    if "interrupt-controller;" not in head:
        fails.append("spmi lost interrupt-controller")
    for prop in REMAP:
        if re.search(rf"(?<![\w-]){prop}\s*=", head):
            fails.append(f"spmi head gained {prop} (IRQ remap of "
                         "the pinned <USID 0 4> tuples)")

    # Direct children of the bus in mt6899.dtsi (depth-1 nodes with
    # a unit address); mt6363 arrives via &spmi in its fragment.
    direct = direct_children(bus)
    if sorted(direct) != [("mt6685", 9), ("second-pmic", 5)]:
        fails.append(f"spmi direct children {sorted(direct)} != "
                     "mt6685@9 + second-pmic@5 (mt6363 via fragment; "
                     "a 4th child is undescribed HW)")

    # Census the fragment itself, not just the bus body: a
    # duplicate main-pmic@4 sibling or a second &spmi block
    # reuses a USID+IRQ tuple and every search-based gate still
    # finds the original first match.
    frag = texts["mt6899-mt6363.dtsi"]
    if len(re.findall(r"&spmi\s*\{", frag)) != 1:
        fails.append("mt6363 fragment must hold exactly one &spmi "
                     "block (second block duplicates a USID)")
    frag_direct = direct_children(body_of(frag, r"&spmi\s*\{"))
    if frag_direct != [("main-pmic", 4)]:
        fails.append(f"mt6363 fragment &spmi children {frag_direct} "
                     "!= [main-pmic@4] (duplicate/extra SPMI child "
                     "reuses a USID+IRQ tuple)")
    for prop in ("interrupts", "interrupt-parent"):
        n = len(re.findall(rf"(?<![\w-]){prop}\s*=", frag))
        if n != 1:
            fails.append(f"mt6363 fragment has {n} {prop} != 1 "
                         "(no child may consume the unproven "
                         "MT6363 IRQ domain yet)")
    for prop in REMAP:
        if re.search(rf"(?<![\w-]){prop}\s*=", frag):
            fails.append(f"mt6363 fragment gained {prop} (IRQ "
                         "remap past the pinned <4 0 4> tuple)")

    usids = []
    for label, node, usid, fname, irq_cells in CHILDREN:
        body = body_of(texts[fname],
                       rf"\b{label}:\s*{node}@{usid:x}\s*\{{")
        if body is None:
            fails.append(f"{label}: {node}@{usid:x} missing in {fname}")
            continue
        head = body.split("{", 1)[0]
        if cells(head, "reg") != [usid, 0]:
            fails.append(f"{label} reg != <{usid:#x} 0> "
                         "(unit-address/USID mismatch)")
        usids.append(usid)
        if cells(head, "#interrupt-cells") != [irq_cells]:
            fails.append(f"{label} #interrupt-cells != <{irq_cells}>")
        irq = cells(head, "interrupts")
        if irq_cells == 3:
            if irq != [usid, 0, 4]:
                fails.append(f"{label} interrupts {irq}: want exact "
                             f"<{usid} 0 4> (USID peripheral flags)")
            if "interrupt-parent = <&spmi>;" not in head:
                fails.append(f"{label} lost interrupt-parent = <&spmi>")
        elif irq is not None:
            fails.append("mt6685_mfd gained interrupts: legacy shape "
                         "is rtc <0x9 0> under its 2-cell domain")
    if len(usids) != len(set(usids)):
        fails.append(f"duplicate SPMI USIDs {usids}")
    rtc = body_of(texts["mt6899.dtsi"], r"\bmt6685_rtc:\s*rtc\s*\{")
    if cells((rtc or "").split("{", 1)[0], "interrupts") != [9, 0]:
        fails.append("mt6685_rtc interrupts != <0x9 0>")

    cfg_dir = root / "arch/arm64/configs"
    configs = sorted(cfg_dir.glob("rodin*.config")) + \
        [cfg_dir / "rodin_defconfig"]
    if not configs or not configs[-1].is_file():
        fails.append("no rodin configs to sweep (fail-open)")
    for path in configs:
        if not path.is_file():
            continue
        for sym in ARMING:
            if re.search(rf"^CONFIG_{sym}=(y|m)\s*$",
                         path.read_text(), re.M):
                fails.append(f"{path.name}: CONFIG_{sym} enabled "
                             "(SPMI/MT6363 driver without HW proof)")
    for rel in PINNED_OFF:
        p = root / rel
        text = p.read_text() if p.is_file() else ""
        for sym in ("SPMI", "SPMI_MTK_PMIF"):
            if f"# CONFIG_{sym} is not set" not in text:
                fails.append(f"{rel}: pin '# CONFIG_{sym} is not set' "
                             "missing")

    binding = (root / "Documentation/devicetree/bindings/mfd/"
               "mediatek,mt6363.yaml")
    if not binding.is_file():
        fails.append("binding mfd/mediatek,mt6363.yaml missing")
    else:
        b = binding.read_text()
        if not re.search(r"^\s+status:\s*\n\s+const: disabled\s*$",
                         b, re.M):
            fails.append("mt6363 binding does not pin status const "
                         "disabled (DTS-only flip would pass dtbs_check)")
        req = re.search(r"^required:\s*\n((?:\s+- .+\n)+)", b, re.M)
        required = req.group(1) if req else ""
        for item in ("status", "interrupts"):
            if not re.search(rf"-\s+{item}\s*$", required, re.M):
                fails.append(f"mt6363 binding required lacks {item}")
    return fails


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(
        pathlib.Path(__file__).resolve().parents[1]))
    args = ap.parse_args(argv)
    fails = check(pathlib.Path(args.root))
    if fails:
        print("FAIL spmi-topology (NAO-FLASHABLE, HW=0):")
        for f in fails:
            print(f"  - {f}")
        return 1
    print("PASS spmi-topology: bus windows/names pinned, USIDs "
          "4/5/9 unique, SPMI/MT6363 configs off everywhere "
          "(NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
