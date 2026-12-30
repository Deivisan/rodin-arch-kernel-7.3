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

G2 (noite-0400 lane10, base 524f775): the board override was only
checked for a disabled status, so provider wiring could be staged
inside it (power-domains=/clocks=/resets=/*-supply= pointing at a
provider) while every node stayed disabled -- one later status
flip would then probe against an unproven power/clock provider,
with no providers+proof+OK step in between.  Likewise a consumer
phandle under any property name other than the three enumerated
ones (e.g. foo = <&smi_larb0 0>) passed.  Now each board override
must be exactly status="disabled" and nothing else, and every
&label reference in the three included files is censused: exactly
one per label in mt6899-rodin.dts (its own override), zero in the
fragment and in mt6899.dtsi.  Any extra reference, under any
property, fails before a provider can be wired or a consumer can
attach.  Census measured on main: 42 overrides, all status-only;
zero &label references in fragment/soc.

Vigia-0348 lane5 (base 3c6a544): the fragment property allowlist
only matched lines with exactly three tabs and an "=", so provider
wiring staged inside a fragment node evaded it while every node
stayed disabled -- measured: clocks/clock-names at two tabs plus a
boolean dma-coherent; in disp_iommu passed all six IOMMU/SMI source
checkers (rc=0), leaving only the heavy dtbs_check tier to notice.
dtc accepts any indentation, boolean properties and several
properties per line, so the body is now split on ";" and every
segment must be one allowlisted property, exactly once, with no
child node and no /delete-* directive.  A later status flip must
not find clocks/power already wired in the fragment either.
Produtividade-1941 lane7 (base 5ba6784): the FORBIDDEN/&label
census above only scanned the fragment, mt6899.dtsi and
mt6899-rodin.dts, so an invented consumer phandle staged in any
other included fragment (measured: iommus=<&mdp_iommu 3> plus
mediatek,larb=<&smi_larb11 0> appended to mt6899-camera.dtsi,
and &disp_iommu{status="okay"} appended to mt6899-usb.dtsi)
passed rc=0 while every provider stayed disabled on paper.
Now the census covers every mt6899*.dts/.dtsi: reachable files
(#include graph from mt6899-rodin.dts, 34 on base) must carry
zero iommus=/mediatek,larb=/mediatek,smi-supply= and zero
&label refs outside the board overrides; unreachable files
must carry none either, except the pinned display-ports shape
staging file, whose stub disp_iommu/smi_larb0/smi_larb1 nodes
(no reg, no status) are decoys that never count toward the 42
disabled census and whose invented specifier IDs are pinned
exactly -- growing them, including the shape, or adding it to
Makefile.rodin fails.  String literals are masked (same
length, status strings preserved) before every census, so a
phandle/override quoted inside a string neither satisfies the
disabled charge nor triggers it; comments likewise.
Exact fragment form: any content outside the 42 labelled
nodes (unlabelled merge node/directive) fails, and each node
body is exactly its kind's property set with exact values
(compatible, reg, id/IRQ/cells, status="disabled").  The old
union allowlist let interrupts= land on a LARB and an
unlabelled iommu@1e816000 { clocks = ...; } merge unseen.
Lote 0453: string-aware comment strip (above), quoted/angle
includes resolving into the DTS dir join the census under
any extension (a .h flip passed), and ## token paste / a
#define naming iommu/smi/status fails (macro-built &label
passed).  Usage: $0 [--root <repo-root>]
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
COMMON_ID = {"smi_disp_common": 0, "smi_mdp_common": 1,
             "smi_sysram_common": 2}
IOMMU_IRQ = {"disp_iommu": 672, "mdp_iommu": 667,
             "apu_iommu0": 302, "apu_iommu1": 307}
# Unreachable staging shape: stub providers + invented specifier
# IDs, pinned exactly.  Any growth needs a reviewed re-pin; the
# stubs never count toward the 42-node disabled census.
SHAPE = "mt6899-rodin-display-ports-shape.dts"
SHAPE_DEFS = {"disp_iommu": 1, "smi_larb0": 1, "smi_larb1": 1}
SHAPE_REFS = {"disp_iommu": 2, "smi_larb0": 1, "smi_larb1": 1}
SHAPE_FORBIDDEN = {r"\biommus\s*=": 1, r"mediatek,larbs?\s*=": 1,
                   r"mediatek,smi-supply\s*=": 0}


def strip_comments(text):
    """Remove /* */ and // comments, string-aware.

    Lote 0453: the regex strip treated "/*" inside a string
    as a comment start, so &dsi0{rodin,audit="/*";};
    &disp_iommu{status="okay";}; &dsi0{rodin,audit2="*/";};
    appended to the board DTS vanished from the census while
    cpp/dtc kept the last status assignment.  Same length
    (offsets preserved); comments become spaces.
    """
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            out.append("".join("\n" if c == "\n" else " "
                               for c in text[i:end]))
            i = end
        elif text.startswith("//", i):
            end = text.find("\n", i)
            end = n if end < 0 else end
            out.append(" " * (end - i))
            i = end
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] not in '"\n':
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n) if j < n and text[j] == '"' else j
            out.append(text[i:j])
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def mask_strings(text):
    """Blank string contents, same length (offsets preserved).

    status="disabled"/"okay" survive so the disabled charge is
    still readable; every other quoted phandle/override/node is
    a decoy and must neither satisfy nor trigger a census.
    """
    def repl(m):
        inner = m.group(0)[1:-1]
        if inner in ("disabled", "okay"):
            return m.group(0)
        return '"' + " " * len(inner) + '"'
    return re.sub(r'"(?:\\.|[^"\\])*"', repl, text)


def clean(text):
    return mask_strings(strip_comments(text))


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

    frag_raw = strip_comments(read(f"{DTS}/mt6899-iommu-smi.dtsi"))
    frag = mask_strings(frag_raw)
    rodin = clean(read(f"{DTS}/mt6899-rodin.dts"))
    soc = clean(read(f"{DTS}/mt6899.dtsi"))
    defconfig = read("arch/arm64/configs/rodin_defconfig")
    makefile = read(f"{DTS}/Makefile.rodin")
    dts_dir = root / DTS
    dts_files = sorted(dts_dir.glob("mt6899*.dts")) + \
        sorted(dts_dir.glob("mt6899*.dtsi")) if dts_dir.is_dir() else []
    texts, raw_texts = {}, {}
    for f in dts_files:
        if not f.stat().st_size:
            fails.append(f"missing/empty: {DTS}/{f.name}")
        raw_texts[f.name] = strip_comments(f.read_text(errors="strict"))
        texts[f.name] = mask_strings(raw_texts[f.name])
    if "mt6899-rodin.dts" not in texts or \
            "mt6899-iommu-smi.dtsi" not in texts:
        fails.append("board/fragment DTS missing from census dir")
    if fails:
        print("\n".join("FAIL " + f for f in fails), file=sys.stderr)
        return 1
    if '#include "mt6899-iommu-smi.dtsi"' not in raw_texts["mt6899.dtsi"]:
        fails.append("mt6899.dtsi no longer includes iommu-smi fragment")
    # Reachable = #include graph from the board .dts.  Only
    # reachable files can arm the board; unreachable ones are
    # charged separately below so an orphan cannot stage a
    # consumer phandle for a later one-line include.
    reachable, stack = set(), ["mt6899-rodin.dts"]
    while stack:
        name = stack.pop()
        if name in reachable:
            continue
        reachable.add(name)
        for quoted, angled in re.findall(
                r'(?m)^\s*#include\s*(?:"([^"]+)"|<([^>]+)>)',
                raw_texts[name]):
            inc = quoted or angled
            if inc in texts:
                stack.append(inc)
                continue
            # B6 + lote 0453: a reachable include resolving into
            # the DTS dir joins the census under ANY name and
            # ANY extension (quoted mt6899-evil.h carrying an
            # okay flip passed rc=0; angle <rodin-evil.dtsi>
            # likewise).  Angle includes also resolve against
            # the dts/ parent (mediatek/...).  Unresolved angle
            # headers (dt-bindings/...) stay macro-only, ignored.
            cand = [dts_dir / inc]
            if angled:
                cand.append(dts_dir.parent / inc)
            hit = next((c for c in cand
                        if not Path(inc).is_absolute()
                        and c.is_file()), None)
            if hit is not None:
                raw_texts[inc] = strip_comments(
                    hit.read_text(errors="strict"))
                texts[inc] = mask_strings(raw_texts[inc])
                stack.append(inc)
            elif quoted and inc.endswith((".dts", ".dtsi")):
                fails.append(f"{name}: includes missing {inc}")
    if SHAPE in reachable:
        fails.append(f"{SHAPE}: staging shape became reachable "
                     f"(stub providers + invented IDs)")
    if SHAPE in makefile or "shape" in makefile:
        fails.append("Makefile.rodin: staging shape in build")

    seen = {}
    node_spans = []
    for m in re.finditer(r"(\w+):\s*([\w@.-]+)\s*\{(.*?)\n\t\t\};",
                         frag, re.S):
        label, name, body = m.groups()
        node_spans.append(m.span())
        if label in seen:
            fails.append(f"duplicate label in fragment: {label}")
        seen[label] = (name, body, frag_raw[m.span(3)[0]:m.span(3)[1]])
    if set(seen) != set(NODES):
        fails.append(f"fragment census drift: missing="
                     f"{sorted(set(NODES) - set(seen))} extra="
                     f"{sorted(set(seen) - set(NODES))}")
    # Nothing may live outside the 42 labelled nodes: an
    # unlabelled node with a censused name merges into it in
    # the DTB, staging clocks/power-domains while disabled.
    residual, pos = [], 0
    for start, end in node_spans:
        residual.append(frag[pos:start])
        pos = end
    residual.append(frag[pos:])
    if "".join(residual).strip():
        fails.append("fragment: content outside the 42 labelled "
                     "nodes (unlabelled merge/extra node/directive)")
    for label, (name, compat, reg) in NODES.items():
        if label not in seen:
            continue
        got_name, body, raw_body = seen[label]
        if got_name != name:
            fails.append(f"{label}: node name {got_name} != {name}")
        if f'compatible = "{compat}";' not in raw_body:
            fails.append(f"{label}: compatible drift (want {compat})")
        if not re.search(rf"reg = <0x0 {reg:#x} 0x0 0x1000>;", body):
            fails.append(f"{label}: reg drift (want {reg:#x}/0x1000)")
        if body.count('status = "disabled";') != 1 or "okay" in body:
            fails.append(f"{label}: fragment status not exactly disabled")
        # Segment parse, not line/indent regex: dtc accepts any
        # indentation, boolean props (no "=") and several props
        # per line, all of which evaded the old ^\t\t\t...=
        # allowlist.  Every ";" segment must be exactly one
        # allowlisted property; "{" means a child node (e.g. a
        # staged iommu bank) and /delete-* is never a property.
        props = []
        for seg in body.split(";"):
            seg = seg.strip()
            if not seg:
                continue
            if "{" in seg or "}" in seg:
                fails.append(f"{label}: child node in fragment "
                             f"node body: {seg.splitlines()[0]!r}")
                continue
            props.append(seg.split()[0].rstrip("="))
        if len(props) != len(set(props)):
            fails.append(f"{label}: duplicate properties "
                         f"{sorted(p for p in set(props) if props.count(p) > 1)}")
        if not set(props) <= ALLOWED_PROPS:
            fails.append(f"{label}: extra properties "
                         f"{sorted(set(props) - ALLOWED_PROPS)}")
        # Exact per-kind form, values included.
        raw_segs = [" ".join(s.split())
                    for s in raw_body.split(";") if s.strip()]
        want = {f'compatible = "{compat}"',
                f"reg = <0x0 {reg:#x} 0x0 0x1000>",
                'status = "disabled"'}
        if label in COMMON_ID:
            want.add(f"mediatek,common-id = <{COMMON_ID[label]}>")
        elif label in IOMMU_IRQ:
            want |= {f"interrupts = <0 {IOMMU_IRQ[label]} 4>",
                     "#iommu-cells = <1>"}
        else:
            want |= {"#mediatek,larb-cells = <1>",
                     "mediatek,larb-id = "
                     f"<{int(label.removeprefix('smi_larb'))}>"}
        if len(raw_segs) != len(want) or set(raw_segs) != want:
            fails.append(f"{label}: exact DT form drift "
                         f"got={sorted(raw_segs)} "
                         f"want={sorted(want)}")
        # Redundant board override: fragment flip must not arm board.
        # G2: status-only, exactly.  Any provider wiring staged here
        # (power-domains/clocks/resets/*-supply/compatible/reg)
        # fails while still disabled, before providers+proof+OK.
        ov = re.findall(rf"&{label}\s*\{{(.*?)\}};", rodin, re.S)
        if len(ov) != 1 or ov[0].strip() != 'status = "disabled";':
            fails.append(f"{label}: board override must be exactly "
                         f"status=disabled, no provider properties "
                         f"(found {len(ov)})")

    # Lane7: census EVERY mt6899 DTS, not just the three files
    # above.  Reachable consumer fragments (camera/gpu/usb/...)
    # are where an invented iommus=/mediatek,larb= would land;
    # unreachable files may not stage one either.  Sole pinned
    # exception: the display-ports shape (see SHAPE_*), whose
    # stub defs are decoys outside the 42-node census.
    for name in sorted(texts):
        text = texts[name]
        # Lote 0453: macro-built references evade the &label
        # census (#define L disp_##iommu + &L{status="okay"}
        # passed rc=0).  No censused file uses ##, and the only
        # legit defines are numeric GIC_*/IRQ_* constants.
        if "##" in text or re.search(
                r"(?m)^\s*#\s*define\b[^\n]*"
                r"(?:iommu|smi|larb|status|okay)", text):
            fails.append(f"{name}: macro token paste / #define "
                         f"naming iommu/smi/status hides a "
                         f"reference from the &label census")
        # B6: &label census misses path references; a board
        # override &{/soc/iommu@1e816000}{status="okay"} or a
        # consumer foo=<&{/soc/smi-larb0@1440c000} 0> armed the
        # provider with rc=0.  Any path ref naming an IOMMU/SMI
        # node fails, in every censused file (shape included).
        for m in re.finditer(r"&\{\s*([^}]*)\}", text):
            if re.search(r"iommu|smi-(?:larb|disp|mdp|sysram)",
                         m.group(1)):
                fails.append(f"{name}: IOMMU/SMI path reference "
                             f"&{{{m.group(1).strip()}}} bypasses "
                             f"the &label census")
        for pat in FORBIDDEN:
            got = len(re.findall(pat, text))
            want = SHAPE_FORBIDDEN[pat] if name == SHAPE else 0
            if got != want:
                fails.append(f"{name}: forbidden consumer phandle "
                             f"/{pat}/ x{got}, want {want}")
        for label in NODES:
            got = len(re.findall(rf"&{label}\b", text))
            if name == "mt6899-rodin.dts":
                want = 1
            elif name == SHAPE:
                want = SHAPE_REFS.get(label, 0)
            else:
                want = 0
            if got != want:
                fails.append(f"{name}: &{label} referenced {got}x, "
                             f"want {want} (consumer/provider phandle "
                             f"before providers+proof+OK)")
            defs = len(re.findall(rf"(?m)^\s*{label}\s*:", text))
            want_defs = 1 if name == "mt6899-iommu-smi.dtsi" else \
                SHAPE_DEFS.get(label, 0) if name == SHAPE else 0
            if defs != want_defs:
                fails.append(f"{name}: {label}: defined {defs}x, "
                             f"want {want_defs} (decoy/redefinition "
                             f"outside the fragment census)")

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
          f"(fragment+board), zero iommus/larb phandles in "
          f"{len(reachable)} reachable DTS "
          f"({len(texts)} censused, shape pinned unreachable), "
          f"board overrides status-only (no power-domains/clocks/"
          f"resets/supply provider wiring), zero extra &label refs, "
          f"MTK_IOMMU off NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
