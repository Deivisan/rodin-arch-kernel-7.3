#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed LARB/IOMMU identity gate: MT6899 (lane F3, base 895d88a).

NAO-FLASHABLE, HW=0.  Complements check-rodin-iommu-smi-disabled.py,
which pins the 42-node census (label/name/compatible/reg/status x2)
but never reads the identity properties: swapping mediatek,larb-id
between two LARBs, duplicating a common-id, changing an IOMMU SPI
or #iommu-cells, or adding an iommus=/mediatek,larb consumer in a
fragment other than the three files it scans (camera/display/apu)
all passed every gate.  A swapped larb-id is not cosmetic: the SMI
driver indexes its larb bitmask/port table by that id, so the wrong
LARB would be clocked/reset for a consumer once providers land.

This gate pins, in mt6899-iommu-smi.dtsi:
  * 35 LARBs, larb-id == label suffix, exact id set, and the direct
    larbs 6/10/24/31 (vendor: no DT node) must stay absent;
  * 3 SMI-commons with common-id 0/1/2 (sysram keeps mt6991 compat);
  * 4 IOMMUs with exact SPI + trigger and #iommu-cells = <1>;
and scans every *.dts/*.dtsi/*.dtso under
arch/arm64/boot/dts/mediatek for consumer phandles (iommus=,
mediatek,larb(s)=, mediatek,smi-supply=) after comment stripping.
The only exemption is a *-shape.dts staging file, and only while
neither mt6899-rodin.dts nor mt6899.dtsi includes it; a shape
include fails closed.

G3 (noite-0942 caca7 lane04, base c2aa7c3): that scan only matched
three enumerated property names, so four arm/wire vectors in any
other fragment (camera/pcie, included after the IOMMU fragment)
passed: (A) path redefinition soc { iommu@1e816000 {
status = "okay"; }; } -- no &label, no consumer property, yet DT
merge overwrites the disabled status; (B) a generic phandle
foo = <&disp_iommu 0> under a non-enumerated property (the
&label census in check-rodin-iommu-smi-disabled.py covers only
its three files); (C) iommu-map = <0 &disp_iommu 0 0x100> on a
PCI host (the consumer regex \biommus never matches iommu-map);
(D) a .dtso overlay target = <&disp_iommu> / __overlay__ okay,
dropped by the suffix filter.  Now the whole-dir scan also
censuses every &<42 labels> reference (at most the one board
override in mt6899-rodin.dts, zero elsewhere), forbids
redefining any of the 42 node names outside the defining
fragment, forbids iommu-map/-mask, and includes .dtso.

--dtb <file> additionally decompiles a built DTB with dtc and
requires the same 42 nodes present, every one status="disabled",
larb/common ids intact and zero iommus properties anywhere.
Missing dtc, missing files or parse drift fail, never skip.
Usage: $0 [--root <repo-root>] [--dtb <mt6899-rodin.dtb>]
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

DTS = "arch/arm64/boot/dts/mediatek"
LARB_IDS = (0, 1, 2, 3, 4, 5, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17,
            18, 19, 20, 21, 22, 23, 25, 26, 27, 28, 29, 30, 32, 33,
            34, 35, 36, 37, 38)
DIRECT_LARBS = (6, 10, 24, 31)  # vendor direct-to-common, no DT node
COMMONS = {"smi_disp_common": 0, "smi_mdp_common": 1,
           "smi_sysram_common": 2}
IOMMUS = {"disp_iommu": 672, "mdp_iommu": 667,
          "apu_iommu0": 302, "apu_iommu1": 307}
CONSUMER = re.compile(
    r"\b(iommus|mediatek,larbs?|mediatek,smi-supply)\s*=")
# G3: the 42 labels and node names, for the whole-dir census.
LABELS = (tuple(COMMONS) + tuple(f"smi_larb{i}" for i in LARB_IDS)
          + tuple(IOMMUS))
NODE_NAMES = (
    "smi-disp-comm@1e801000",  # smi_disp_common
    "smi-mdp-comm@1e809000",  # smi_mdp_common
    "smi-sysram-comm@1e806000",  # smi_sysram_common
    "smi-larb0@1440c000",  # smi_larb0
    "smi-larb1@1440d000",  # smi_larb1
    "smi-larb2@1f002000",  # smi_larb2
    "smi-larb3@1f802000",  # smi_larb3
    "smi-larb4@1602e000",  # smi_larb4
    "smi-larb5@1600d000",  # smi_larb5
    "smi-larb7@17010000",  # smi_larb7
    "smi-larb8@17810000",  # smi_larb8
    "smi-larb9@15001000",  # smi_larb9
    "smi-larb11@15230000",  # smi_larb11
    "smi-larb12@15320000",  # smi_larb12
    "smi-larb13@1a001000",  # smi_larb13
    "smi-larb14@1a002000",  # smi_larb14
    "smi-larb15@15140000",  # smi_larb15
    "smi-larb16@1a010000",  # smi_larb16
    "smi-larb17@1a011000",  # smi_larb17
    "smi-larb18@15006000",  # smi_larb18
    "smi-larb19@1a018000",  # smi_larb19
    "smi-larb20@14410000",  # smi_larb20
    "smi-larb21@14411000",  # smi_larb21
    "smi-larb22@15530000",  # smi_larb22
    "smi-larb23@15630000",  # smi_larb23
    "smi-larb25@1a016000",  # smi_larb25
    "smi-larb26@1a017000",  # smi_larb26
    "smi-larb27@1a003000",  # smi_larb27
    "smi-larb28@15720000",  # smi_larb28
    "smi-larb29@1a004000",  # smi_larb29
    "smi-larb30@1b801000",  # smi_larb30
    "smi-larb32@14020000",  # smi_larb32
    "smi-larb33@1420f000",  # smi_larb33
    "smi-larb34@1a013000",  # smi_larb34
    "smi-larb35@1a015000",  # smi_larb35
    "smi-larb36@1a012000",  # smi_larb36
    "smi-larb37@1a014000",  # smi_larb37
    "smi-larb38@15190000",  # smi_larb38
    "iommu@1e816000",  # disp_iommu
    "iommu@1e81b000",  # mdp_iommu
    "iommu@19010000",  # apu_iommu0
    "iommu@19015000",  # apu_iommu1
)
IOMMU_MAP = re.compile(r"\biommu-map(-mask)?\s*=")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def node_bodies(frag):
    """label -> body for the fragment's flat node definitions."""
    out = {}
    for m in re.finditer(r"(\w+):\s*[\w@.-]+\s*\{(.*?)\n\t\t\};",
                         frag, re.S):
        out.setdefault(m.group(1), []).append(m.group(2))
    return out


def one_int(body, prop):
    vals = re.findall(rf"{re.escape(prop)}\s*=\s*<(0x[0-9a-fA-F]+|\d+)>",
                      body)
    return [int(v, 0) for v in vals]


def check_source(root, fails):
    dts_dir = root / DTS
    frag_p = dts_dir / "mt6899-iommu-smi.dtsi"
    if not frag_p.is_file() or not frag_p.stat().st_size:
        fails.append(f"missing/empty: {DTS}/mt6899-iommu-smi.dtsi")
        return
    frag = strip_comments(frag_p.read_text(errors="strict"))
    bodies = node_bodies(frag)

    for lid in LARB_IDS:
        label = f"smi_larb{lid}"
        got = bodies.get(label, [])
        if len(got) != 1:
            fails.append(f"{label}: {len(got)} definitions, want 1")
            continue
        ids = one_int(got[0], "mediatek,larb-id")
        if ids != [lid]:
            fails.append(f"{label}: larb-id {ids} != [{lid}] "
                         "(swapped id clocks the wrong LARB)")
        if one_int(got[0], "#mediatek,larb-cells") != [1]:
            fails.append(f"{label}: #mediatek,larb-cells != [1] "
                         "(consumer phandle carries 1 port cell)")
    for lid in DIRECT_LARBS:
        if f"smi_larb{lid}" in bodies:
            fails.append(f"smi_larb{lid}: direct larb gained a DT node")
    extra = {k for k in bodies if k.startswith("smi_larb")} - \
        {f"smi_larb{i}" for i in LARB_IDS}
    if extra:
        fails.append(f"unexpected larb labels: {sorted(extra)}")

    for label, cid in COMMONS.items():
        got = bodies.get(label, [])
        if len(got) != 1 or one_int(got[0], "mediatek,common-id") != [cid]:
            fails.append(f"{label}: common-id != [{cid}]")
    for label, spi in IOMMUS.items():
        got = bodies.get(label, [])
        if len(got) != 1:
            fails.append(f"{label}: {len(got)} definitions, want 1")
            continue
        irq = re.findall(r"interrupts\s*=\s*<0\s+(\d+)\s+(\d+)>", got[0])
        if irq != [(str(spi), "4")]:
            fails.append(f"{label}: interrupts {irq} != <0 {spi} 4>")
        if one_int(got[0], "#iommu-cells") != [1]:
            fails.append(f"{label}: #iommu-cells != <1>")

    # Consumer scan over the whole mediatek DTS dir, not 3 files.
    includes = ""
    for name in ("mt6899-rodin.dts", "mt6899.dtsi"):
        p = dts_dir / name
        if not p.is_file():
            fails.append(f"missing: {DTS}/{name}")
        else:
            includes += strip_comments(p.read_text(errors="strict"))
    for p in sorted(dts_dir.glob("*.dts*")):
        if p.suffix not in (".dts", ".dtsi", ".dtso"):
            continue
        text = strip_comments(p.read_text(errors="strict"))
        if p.name.endswith("-shape.dts"):
            if f'#include "{p.name}"' in includes:
                fails.append(f"{p.name}: shape file included by board")
            continue
        for m in CONSUMER.finditer(text):
            fails.append(f"{p.name}: consumer phandle {m.group(1)}= "
                         "with no IOMMU/SMI provider enabled")
        # G3: iommu-map/-mask wires a PCI host to a disabled IOMMU
        # without ever spelling iommus=.
        if IOMMU_MAP.search(text):
            fails.append(f"{p.name}: iommu-map/-mask consumer mapping "
                         "with no IOMMU provider enabled")
        # G3: census every &label reference in the whole dir, not
        # just enumerated properties in three files.  The only
        # legal reference is each label's board override in
        # mt6899-rodin.dts (exact status-only body pinned by
        # check-rodin-iommu-smi-disabled.py); a second reference
        # there, or any elsewhere (incl. .dtso target=), is a
        # consumer/provider/overlay phandle before proof+OK.
        for label in LABELS:
            got = len(re.findall(rf"&{label}\b", text))
            want = 1 if p.name == "mt6899-rodin.dts" else 0
            if got > want:
                fails.append(f"{p.name}: &{label} referenced {got}x, "
                             f"want at most {want} (consumer/provider/"
                             "overlay phandle before providers+proof+OK)")
        # G3: path redefinition needs no &label at all: a later
        # fragment reopening soc { iommu@1e816000 { status =
        # "okay"; }; } merges over the disabled node.  The 42
        # node names may only be defined in the fragment itself.
        if p.name != "mt6899-iommu-smi.dtsi":
            for name in NODE_NAMES:
                pat = r"(?<![\w@.-])" + re.escape(name) + r"\s*\{"
                if re.search(pat, text):
                    fails.append(f"{p.name}: node {name} redefined "
                                 "outside mt6899-iommu-smi.dtsi "
                                 "(path merge can flip status/provider "
                                 "wiring past the &label census)")


def check_dtb(dtb, fails):
    try:
        out = subprocess.run(
            ["dtc", "-I", "dtb", "-O", "dts", str(dtb)],
            capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired) as exc:
        fails.append(f"dtc decompile unavailable: {exc}")
        return
    if out.returncode != 0:
        fails.append(f"dtc decompile failed: {out.stderr.strip()[:200]}")
        return
    text = out.stdout
    if re.search(r"\biommus\s*=", text):
        fails.append("DTB: iommus consumer property present")
    # Decompiled nodes: name@addr { ... }; ids print as hex cells.
    seen_larb, seen_common, iommu_okay = {}, {}, 0
    for m in re.finditer(r"([\w-]+)@([0-9a-f]+)\s*\{(.*?)\n\t*\};",
                         text, re.S):
        name, body = m.group(1), m.group(3)
        status = re.findall(r'status\s*=\s*"(\w+)"', body)
        if name.startswith("smi-larb"):
            lid = int(name.removeprefix("smi-larb"))
            ids = one_int(body, "mediatek,larb-id")
            seen_larb[lid] = (ids, status)
        elif name.startswith("smi-") and name.endswith("-comm"):
            ids = one_int(body, "mediatek,common-id")
            seen_common[name] = (ids, status)
        elif name == "iommu":
            if status != ["disabled"]:
                iommu_okay += 1
    if set(seen_larb) != set(LARB_IDS):
        fails.append(f"DTB larb census drift: "
                     f"missing={sorted(set(LARB_IDS) - set(seen_larb))} "
                     f"extra={sorted(set(seen_larb) - set(LARB_IDS))}")
    for lid, (ids, status) in seen_larb.items():
        if ids != [lid] or status != ["disabled"]:
            fails.append(f"DTB smi-larb{lid}: id={ids} status={status}")
    if len(seen_common) != 3 or any(
            s != ["disabled"] for _, s in seen_common.values()):
        fails.append(f"DTB smi-common census/status drift: {seen_common}")
    if iommu_okay:
        fails.append(f"DTB: {iommu_okay} iommu node(s) not disabled")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--dtb")
    args = ap.parse_args()
    fails = []
    check_source(Path(args.root), fails)
    if args.dtb:
        check_dtb(Path(args.dtb), fails)
    if fails:
        print("\n".join("FAIL " + f for f in fails), file=sys.stderr)
        return 1
    print(f"iommu-larb-ids OK: {len(LARB_IDS)} larbs id==suffix "
          f"(direct {DIRECT_LARBS} absent), 3 commons, 4 iommus "
          f"SPI/cells pinned, zero consumers/iommu-map, "
          "&label census whole-dir, no path redefinition"
          f"{', DTB disabled' if args.dtb else ''} NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
