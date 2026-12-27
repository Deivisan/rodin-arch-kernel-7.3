#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed source gate: MT6899 IOMMU/SMI (lane1774).

NAO-FLASHABLE, HW=0.  Audit of main 0a52ed093fb8: lane25 gave
apu_iommu0/1 a redundant &label override in mt6899-rodin.dts plus a
checker, but the other 40 IOMMU/SMI nodes (disp/mdp IOMMU, 3
SMI-common, 35 LARBs) relied on status="disabled" in
mt6899-iommu-smi.dtsi alone -- one fragment flip, or a dropped
status line (implicitly "okay" in DT), armed the board, and node
deletion / reg corruption / an iommus= consumer phandle passed
every gate (the DTB okay-count only sees status flips).  The
defconfig also built CONFIG_MTK_IOMMU=y in while the fragment
itself states no mt6899 driver data exists in 7.3.

This gate pins the exact 42-node census (label, node name,
compatible, reg), requires status="disabled" in the fragment AND
as a board override for every node, forbids iommus=/mediatek,larb
consumer phandles in the included DTS, and requires the
MTK_IOMMU off-pin (MTK_SMI must not be pinned =y either; an =m
select from a module is inert with every node disabled).
Missing/duplicate/extra nodes or properties fail, never skip.
Usage: $0 [--root <repo-root>]
"""
import argparse
import re
import sys
from pathlib import Path

DTS = "arch/arm64/boot/dts/mediatek"
# label -> (node name, compatible, reg base); size is 0x1000 for all.
NODES = {
    "smi_disp_common": ("smi-disp-comm@1e801000", "mediatek,mt6899-smi-common", 0x1e801000),
    "smi_mdp_common": ("smi-mdp-comm@1e809000", "mediatek,mt6899-smi-common", 0x1e809000),
    "smi_sysram_common": ("smi-sysram-comm@1e806000", "mediatek,mt6991-smi-common", 0x1e806000),
    "smi_larb0": ("smi-larb0@1440c000", "mediatek,mt6899-smi-larb", 0x1440c000),
    "smi_larb1": ("smi-larb1@1440d000", "mediatek,mt6899-smi-larb", 0x1440d000),
    "smi_larb2": ("smi-larb2@1f002000", "mediatek,mt6899-smi-larb", 0x1f002000),
    "smi_larb3": ("smi-larb3@1f802000", "mediatek,mt6899-smi-larb", 0x1f802000),
    "smi_larb4": ("smi-larb4@1602e000", "mediatek,mt6899-smi-larb", 0x1602e000),
    "smi_larb5": ("smi-larb5@1600d000", "mediatek,mt6899-smi-larb", 0x1600d000),
    "smi_larb7": ("smi-larb7@17010000", "mediatek,mt6899-smi-larb", 0x17010000),
    "smi_larb8": ("smi-larb8@17810000", "mediatek,mt6899-smi-larb", 0x17810000),
    "smi_larb9": ("smi-larb9@15001000", "mediatek,mt6899-smi-larb", 0x15001000),
    "smi_larb11": ("smi-larb11@15230000", "mediatek,mt6899-smi-larb", 0x15230000),
    "smi_larb12": ("smi-larb12@15320000", "mediatek,mt6899-smi-larb", 0x15320000),
    "smi_larb13": ("smi-larb13@1a001000", "mediatek,mt6899-smi-larb", 0x1a001000),
    "smi_larb14": ("smi-larb14@1a002000", "mediatek,mt6899-smi-larb", 0x1a002000),
    "smi_larb15": ("smi-larb15@15140000", "mediatek,mt6899-smi-larb", 0x15140000),
    "smi_larb16": ("smi-larb16@1a010000", "mediatek,mt6899-smi-larb", 0x1a010000),
    "smi_larb17": ("smi-larb17@1a011000", "mediatek,mt6899-smi-larb", 0x1a011000),
    "smi_larb18": ("smi-larb18@15006000", "mediatek,mt6899-smi-larb", 0x15006000),
    "smi_larb19": ("smi-larb19@1a018000", "mediatek,mt6899-smi-larb", 0x1a018000),
    "smi_larb20": ("smi-larb20@14410000", "mediatek,mt6899-smi-larb", 0x14410000),
    "smi_larb21": ("smi-larb21@14411000", "mediatek,mt6899-smi-larb", 0x14411000),
    "smi_larb22": ("smi-larb22@15530000", "mediatek,mt6899-smi-larb", 0x15530000),
    "smi_larb23": ("smi-larb23@15630000", "mediatek,mt6899-smi-larb", 0x15630000),
    "smi_larb25": ("smi-larb25@1a016000", "mediatek,mt6899-smi-larb", 0x1a016000),
    "smi_larb26": ("smi-larb26@1a017000", "mediatek,mt6899-smi-larb", 0x1a017000),
    "smi_larb27": ("smi-larb27@1a003000", "mediatek,mt6899-smi-larb", 0x1a003000),
    "smi_larb28": ("smi-larb28@15720000", "mediatek,mt6899-smi-larb", 0x15720000),
    "smi_larb29": ("smi-larb29@1a004000", "mediatek,mt6899-smi-larb", 0x1a004000),
    "smi_larb30": ("smi-larb30@1b801000", "mediatek,mt6899-smi-larb", 0x1b801000),
    "smi_larb32": ("smi-larb32@14020000", "mediatek,mt6899-smi-larb", 0x14020000),
    "smi_larb33": ("smi-larb33@1420f000", "mediatek,mt6899-smi-larb", 0x1420f000),
    "smi_larb34": ("smi-larb34@1a013000", "mediatek,mt6899-smi-larb", 0x1a013000),
    "smi_larb35": ("smi-larb35@1a015000", "mediatek,mt6899-smi-larb", 0x1a015000),
    "smi_larb36": ("smi-larb36@1a012000", "mediatek,mt6899-smi-larb", 0x1a012000),
    "smi_larb37": ("smi-larb37@1a014000", "mediatek,mt6899-smi-larb", 0x1a014000),
    "smi_larb38": ("smi-larb38@15190000", "mediatek,mt6899-smi-larb", 0x15190000),
    "disp_iommu": ("iommu@1e816000", "mediatek,mt6899-disp-iommu", 0x1e816000),
    "mdp_iommu": ("iommu@1e81b000", "mediatek,mt6899-mdp-iommu", 0x1e81b000),
    "apu_iommu0": ("iommu@19010000", "mediatek,mt6899-apu-iommu0", 0x19010000),
    "apu_iommu1": ("iommu@19015000", "mediatek,mt6899-apu-iommu1", 0x19015000),
}
ALLOWED_PROPS = {"compatible", "reg", "interrupts", "#iommu-cells",
                 "#mediatek,larb-cells",
                 "mediatek,common-id", "mediatek,larb-id", "status"}
FORBIDDEN = [r"\biommus\s*=", r"mediatek,larbs?\s*=",
             r"mediatek,smi-supply\s*="]


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    fails = []

    def read(rel):
        p = root / rel
        if not p.is_file() or not p.stat().st_size:
            fails.append(f"missing/empty: {rel}")
            return ""
        return p.read_text(errors="strict")

    frag = strip_comments(read(f"{DTS}/mt6899-iommu-smi.dtsi"))
    rodin = strip_comments(read(f"{DTS}/mt6899-rodin.dts"))
    soc = strip_comments(read(f"{DTS}/mt6899.dtsi"))
    defconfig = read("arch/arm64/configs/rodin_defconfig")
    if fails:
        print("\n".join("FAIL " + f for f in fails), file=sys.stderr)
        return 1
    if '#include "mt6899-iommu-smi.dtsi"' not in soc:
        fails.append("mt6899.dtsi no longer includes iommu-smi fragment")

    seen = {}
    for m in re.finditer(r"(\w+):\s*([\w@.-]+)\s*\{(.*?)\n\t\t\};",
                         frag, re.S):
        label, name, body = m.groups()
        if label in seen:
            fails.append(f"duplicate label in fragment: {label}")
        seen[label] = (name, body)
    if set(seen) != set(NODES):
        fails.append(f"fragment census drift: missing="
                     f"{sorted(set(NODES) - set(seen))} extra="
                     f"{sorted(set(seen) - set(NODES))}")
    for label, (name, compat, reg) in NODES.items():
        if label not in seen:
            continue
        got_name, body = seen[label]
        if got_name != name:
            fails.append(f"{label}: node name {got_name} != {name}")
        if f'compatible = "{compat}";' not in body:
            fails.append(f"{label}: compatible drift (want {compat})")
        if not re.search(rf"reg = <0x0 {reg:#x} 0x0 0x1000>;", body):
            fails.append(f"{label}: reg drift (want {reg:#x}/0x1000)")
        if body.count('status = "disabled";') != 1 or "okay" in body:
            fails.append(f"{label}: fragment status not exactly disabled")
        props = set(re.findall(r"^\t\t\t([\w#,-]+)\s*=", body, re.M))
        if not props <= ALLOWED_PROPS:
            fails.append(f"{label}: extra properties {sorted(props - ALLOWED_PROPS)}")
        # Redundant board override: fragment flip must not arm board.
        ov = re.findall(rf"&{label}\s*\{{(.*?)\}};", rodin, re.S)
        if len(ov) != 1 or ov[0].count('status = "disabled";') != 1 \
                or "okay" in ov[0]:
            fails.append(f"{label}: board override missing/not disabled "
                         f"(found {len(ov)})")

    for name, text in (("mt6899-iommu-smi.dtsi", frag),
                       ("mt6899-rodin.dts", rodin),
                       ("mt6899.dtsi", soc)):
        for pat in FORBIDDEN:
            if re.search(pat, text):
                fails.append(f"{name}: forbidden consumer phandle /{pat}/")

    if defconfig.count("# CONFIG_MTK_IOMMU is not set") != 1 or \
            re.search(r"^CONFIG_MTK_IOMMU=[ym]$", defconfig, re.M):
        fails.append("defconfig: CONFIG_MTK_IOMMU must be pinned not-set "
                     "(no mt6899 driver data in 7.3)")
    if re.search(r"^CONFIG_MTK_SMI=y$", defconfig, re.M):
        fails.append("defconfig: CONFIG_MTK_SMI=y pinned built-in "
                     "with every SMI node disabled")

    if fails:
        print("\n".join("FAIL " + f for f in fails), file=sys.stderr)
        return 1
    print(f"iommu-smi OK: {len(NODES)} nodes disabled x2 "
          f"(fragment+board), zero iommus/larb phandles, "
          f"MTK_IOMMU off NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
