#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed source gate: MT6899 APU / APU-IOMMU / APU power (lane25).

NAO-FLASHABLE, HW=0.  No apusys driver, firmware loader, rpmsg
transport, apu_top_3 power sequencing or APU IOMMU driver is ported
to 7.3, so every APU node must stay status = "disabled" twice over:
in its defining fragment AND as a redundant &label override in
mt6899-rodin.dts (one flipped fragment must not arm the board),
and no &label override in any other DTS/DTSI of the mediatek dir
may re-arm it either, nor a path-reference override (&{/mdla}):
appended after the rodin overrides it wins in dtc while a
&label-only scan never sees it.  A plain node redefinition
(/ { mdla { status = "okay"; }; };, likewise &{/} { mdla {...} }
or / { soc { iommu@19010000 {...} } }) merges into the same node
path in dtc and wins the same way, so each APU node name may head
exactly one node in the whole dir: its labelled definition.
No consumer/power phandle may appear either: iommus=,
mediatek,apusys-power, *-supply, power-domains and firmware-name
all point at providers that do not exist in this tree yet; adding
one half-probes or defers against a half-powered APU, whether it
lands in a fragment or in a &label override.  Likewise any
&label phandle reference to an APU node anywhere in the dir
(e.g. a consumer node outside the APU fragments pointing
iommus/power-domains at apu_iommu0/apu_top_3) is rejected: the
only legitimate &label use is the disabled override header.
Duplicate/second
status or override blocks and a config fragment that re-enables a
pinned symbol after its pin are likewise rejected.  Comment
stripping is string-aware: a "//" or "/*" inside a string literal
must not erase the rest of the line/block for this checker while
dtc still parses it (note = "x //"; status = "okay"; re-arms).
A /delete-property/ status after status = "disabled" is likewise
rejected: dtc drops the property and a node with no status is
enabled by default.  The orphan
mt6899-apu-iommu-power.dtsi (duplicate apu_iommu0/1) must not come
back, and the apusys/remoteproc config symbols must stay off.

Source-only (no dtc/fdtget needed); the DTB twin is
check-rodin-apu-iommu-power-disabled.sh.  Usage: $0 [repo-root]
"""
import re
import sys
from pathlib import Path

DTS = "arch/arm64/boot/dts/mediatek"
# label -> defining fragment
NODES = {
    "apusys_rv": "mt6899-apu.dtsi",
    "apusys_hw_logger": "mt6899-apu.dtsi",
    "apu_top_3": "mt6899-apu.dtsi",
    "apu_iommu0": "mt6899-iommu-smi.dtsi",
    "apu_iommu1": "mt6899-iommu-smi.dtsi",
    "apusys_apummu": "mt6899-apu-root.dtsi",
    "mtk_apu_mem_data": "mt6899-apu-root.dtsi",
    "mtk_apu_mem_code": "mt6899-apu-root.dtsi",
    "mdla": "mt6899-apu-root.dtsi",
    "mvpu": "mt6899-apu-root.dtsi",
}
# Node names for path-reference overrides (&{/mdla}): base name
# (unit address stripped), except the generic iommu@<addr> pair.
PATH_NAMES = {"apusys-rv", "apusys-hw-logger", "apu-top-3",
              "apusys-apummu", "mtk-apu-mem-data", "mtk-apu-mem-code",
              "mdla", "mvpu", "iommu@19010000", "iommu@19015000"}
FORBIDDEN = [
    r"\biommus\s*=",
    r"mediatek,apusys-power\s*=",
    r"\b[\w,-]*-supply\s*=",
    r"\bpower-domains\s*=",
    r"\bfirmware-name\s*=",
]
# Foreign residual too: Ethos-U/Rocket/QAIC NPU (DRM_ACCEL) and the
# Qualcomm GLINK/virtio/CrOS rpmsg transport that selected RPMSG
# invisibly.  Every symbol pinned off in fragment AND defconfig.
CONFIG_OFF = ["CONFIG_MTK_APUSYS_SUPPORT", "CONFIG_MTK_APUSYS_MDLA_SUPPORT",
              "CONFIG_MTK_APUSYS_VPU", "CONFIG_REMOTEPROC",
              "CONFIG_DRM_ACCEL", "CONFIG_DRM_ACCEL_ARM_ETHOSU",
              "CONFIG_DRM_ACCEL_QAIC", "CONFIG_DRM_ACCEL_ROCKET",
              "CONFIG_RPMSG", "CONFIG_RPMSG_QCOM_GLINK",
              "CONFIG_RPMSG_QCOM_GLINK_RPM", "CONFIG_RPMSG_VIRTIO",
              "CONFIG_CROS_EC_RPMSG"]


def strip_comments(text):
    """Blank // and /* */ comments, but only outside string
    literals: dtc does not treat // or /* inside "..." as a
    comment, so neither may this checker (a regex strip let
    note = "x //"; status = "okay"; hide the re-arming status
    on the same line).  Newlines inside block comments are kept
    so line structure survives; an unterminated comment is left
    verbatim (fail-closed) instead of blanking to EOF."""
    out = []
    i, n = 0, len(text)
    while i < n:
        if text[i] == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                j += 1
                if text[j - 1] == '"':
                    break
            out.append(text[i:j])
            i = j
        elif text.startswith("//", i):
            j = text.find("\n", i)
            out.append(" ")
            i = n if j < 0 else j
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                out.append(text[i:])
                break
            out.append("".join("\n" if c == "\n" else " "
                               for c in text[i:j + 2]))
            i = j + 2
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def block(text, header_re):
    """Body of the first node matching header_re, brace-balanced."""
    m = re.search(header_re, text)
    if not m:
        return None
    i = text.index("{", m.start())
    depth = 0
    for j in range(i, len(text)):
        depth += (text[j] == "{") - (text[j] == "}")
        if depth == 0:
            return text[i + 1:j]
    return None


def blocks(text, header_re):
    """Bodies of every node matching header_re, brace-balanced."""
    out = []
    for m in re.finditer(header_re, text):
        i = text.index("{", m.start())
        depth = 0
        for j in range(i, len(text)):
            depth += (text[j] == "{") - (text[j] == "}")
            if depth == 0:
                out.append(text[i + 1:j])
                break
    return out


def status_of(body):
    # /delete-property/ status after the disabled one drops the
    # property in dtc and a status-less node is enabled by
    # default, so it re-arms exactly like status = "okay".
    # Strings are blanked first so a quoted mention is not one.
    bare = re.sub(r'"(?:\\.|[^"\\])*"', '""', body or "")
    if re.search(r"/delete-property/\s*status\s*;", bare):
        return "/delete-property/ status"
    # Every status in the block must be disabled: a duplicate
    # status = "okay" after the disabled one (dtc keeps the last)
    # or an armed child channel must not hide behind the first.
    # And the node itself must carry one: a disabled child does
    # not disable its parent, so a block whose only status sits
    # in a nested child leaves the node status-less and enabled
    # by default in dtc.  Depth is tracked string-aware so a
    # brace or a quoted status inside a string literal is not
    # structure.
    vals, own, depth = [], [], 0
    for m in re.finditer(r'\bstatus\s*=\s*"([^"]*)"'
                         r'|"(?:\\.|[^"\\])*"|[{}]', body or ""):
        tok = m.group(0)
        if tok == "{":
            depth += 1
        elif tok == "}":
            depth -= 1
        elif m.group(1) is not None:
            vals.append(m.group(1))
            if depth == 0:
                own.append(m.group(1))
    if not own:
        return None
    bad = [v for v in vals if v != "disabled"]
    return bad[0] if bad else "disabled"


def check(root):
    errs = []
    texts = {}
    for name in set(NODES.values()) | {"mt6899-rodin.dts", "mt6899.dtsi"}:
        p = root / DTS / name
        if not p.is_file():
            errs.append(f"MISSING {DTS}/{name}")
            texts[name] = ""
        else:
            texts[name] = strip_comments(p.read_text())
    # Every DTS/DTSI in the dir, not just the defining fragments:
    # a &label override (or duplicate label) in any included
    # fragment merges in dtc exactly like one in rodin.dts.
    all_texts = {p.name: strip_comments(p.read_text())
                 for p in sorted((root / DTS).glob("mt6899*.dts*"))}

    for label, frag in NODES.items():
        # exactly one definition across all fragments (no duplicates)
        defs = sum(len(re.findall(rf"\b{label}\s*:", t))
                   for t in all_texts.values())
        if defs != 1:
            errs.append(f"{label}: {defs} definitions, want exactly 1")
            continue
        body = block(texts[frag], rf"\b{label}\s*:\s*[\w@.-]+\s*\{{")
        if body is None:
            errs.append(f"{label}: not defined in {frag}")
        elif status_of(body) != "disabled":
            errs.append(f"{label}: status={status_of(body)!r} in {frag}, "
                        "want disabled")
        # Redundant board override, also disabled.  Every override
        # block counts (a second &label block re-arms the node),
        # in every DTS/DTSI of the dir alike.
        if not blocks(texts["mt6899-rodin.dts"], rf"&{label}\s*\{{"):
            errs.append(f"&{label}: no override in mt6899-rodin.dts")
        for name, t in all_texts.items():
            for over in blocks(t, rf"&{label}\s*\{{"):
                if status_of(over) != "disabled":
                    errs.append(f"&{label}: override in {name} "
                                f"status={status_of(over)!r}, "
                                "want disabled")

    # No power/consumer phandle in the APU fragments, IOMMU blocks
    # or any &label override (board/SoC): arming via the override
    # is the same half-probe as arming in the fragment.
    scope = texts["mt6899-apu.dtsi"] + texts["mt6899-apu-root.dtsi"]
    for label in ("apu_iommu0", "apu_iommu1"):
        scope += block(texts["mt6899-iommu-smi.dtsi"],
                       rf"\b{label}\s*:\s*[\w@.-]+\s*\{{") or ""
    for label in NODES:
        for t in all_texts.values():
            scope += "".join(blocks(t, rf"&{label}\s*\{{"))
    for pat in FORBIDDEN:
        if re.search(pat, scope):
            errs.append(f"forbidden property matching {pat!r} in APU scope")

    # A consumer outside the APU scope above (e.g. a new node in
    # mt6899-rodin.dts with iommus = <&apu_iommu0> and
    # power-domains = <&apu_top_3>) references the disabled
    # providers without touching any APU fragment/override, so
    # the FORBIDDEN scope never sees it.  The only legitimate
    # &label use is an override header (&label {, status-checked
    # above); every other &label occurrence is a phandle
    # reference to a provider that does not exist yet.
    for name, t in all_texts.items():
        bare = re.sub(r'"[^"]*"', '""', t)
        for label in NODES:
            if re.search(rf"&{label}(?![\w-])(?!\s*\{{)", bare):
                errs.append(f"&{label}: phandle reference in {name} "
                            "to a disabled APU node (only the "
                            "disabled &label override is allowed)")

    # Path-reference overrides bypass the &label scan entirely;
    # none may target an APU node, in any file of the dir.
    for name, t in all_texts.items():
        for path in re.findall(r"&\{\s*(/[\w@./-]*)\s*\}", t):
            leaf = path.rstrip("/").rsplit("/", 1)[-1]
            if leaf in PATH_NAMES or leaf.split("@")[0] in PATH_NAMES:
                errs.append(f"path override &{{{path}}} in {name} "
                            "targets an APU node")

    # Plain redefinition bypasses both scans above: no label to
    # census, no &label/&{/path} reference to inspect, yet dtc
    # merges / { mdla {...} } into /mdla and the last status
    # wins.  Census node headers by name instead: exactly one
    # per APU node (its labelled definition) across the dir.
    # String literals are blanked so a quoted "mdla {" is not a
    # header; the lookbehind excludes &label overrides, which
    # are status-checked above.  A redefinition under a fresh
    # label (foo: mdla {...}) or a different unit address still
    # counts as a second header and is rejected fail-closed.
    for name in sorted(PATH_NAMES):
        pat = rf"(?<![\w@&.-]){re.escape(name)}"
        pat += r"\s*\{" if "@" in name else r"(?:@[\w.-]+)?\s*\{"
        heads = sum(len(re.findall(pat, re.sub(r'"[^"]*"', '""', t)))
                    for t in all_texts.values())
        if heads != 1:
            errs.append(f"{name}: {heads} node headers, want exactly 1 "
                        "(plain redefinition merges in dtc and "
                        "re-arms the node)")

    # orphan duplicate fragment must stay gone and unincluded
    if (root / DTS / "mt6899-apu-iommu-power.dtsi").exists():
        errs.append("orphan mt6899-apu-iommu-power.dtsi reappeared")
    if "mt6899-apu-iommu-power" in texts["mt6899.dtsi"]:
        errs.append("mt6899.dtsi includes orphan apu-iommu-power fragment")

    # config: fragment pins every symbol off; defconfig enables none
    frag = root / "arch/arm64/configs/rodin-73-apu.config"
    ftext = frag.read_text() if frag.is_file() else ""
    if not ftext:
        errs.append("MISSING arch/arm64/configs/rodin-73-apu.config")
    # Anchored whole-line pin only: a substring inside a comment
    # ("# nota: # CONFIG_X is not set") is not a pin.
    for sym in CONFIG_OFF:
        if not re.search(rf"^# {sym} is not set$", ftext, flags=re.M):
            errs.append(f"{sym}: not pinned off in rodin-73-apu.config")
        # A pin followed by =y/=m in the same fragment re-enables
        # the symbol (last assignment wins); pin presence is not
        # enough, mirroring the defconfig check below.
        if re.search(rf"^{sym}=[ym]", ftext, flags=re.M):
            errs.append(f"{sym} enabled in rodin-73-apu.config")
    dtext = (root / "arch/arm64/configs/rodin_defconfig").read_text()
    for sym in CONFIG_OFF:
        if re.search(rf"^{sym}=[ym]", dtext, flags=re.M):
            errs.append(f"{sym} enabled in rodin_defconfig")
        if not re.search(rf"^# {sym} is not set$", dtext, flags=re.M):
            errs.append(f"{sym}: not pinned off in rodin_defconfig")
    return errs


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(__file__).resolve().parent.parent
    errs = check(root)
    for e in errs:
        print(f"FAIL: {e}")
    if errs:
        return 1
    print(f"PASS: {len(NODES)} APU/IOMMU/power nodes disabled "
          "(fragment + rodin override), no power phandles, config off")
    return 0


if __name__ == "__main__":
    sys.exit(main())
