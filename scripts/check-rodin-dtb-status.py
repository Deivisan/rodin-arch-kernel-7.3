#!/usr/bin/env python3
"""Expanded fail-closed DTB/DTS status checker for rodin (MT6899), kernel 7.3.

NAO-FLASHABLE, HW=0: offline validation only; authorises no flash, reboot,
slot switch or UFS write.

Why this exists (lane05 audit of scripts/build-rodin-dtb.sh):
  The build script claims "exactly 1 okay node (uart0)" but only samples a
  hardcoded list of 58 paths.  The preprocessed rodin DTS has 159 unique
  nodes carrying a status property (158 disabled + 1 okay), so 101 nodes
  (88 with no disabled ancestor) could flip to "okay" and the script would
  still pass -- including ufsphy@112a0000, mmc@11242000, scp@1c400000,
  pcie@16910000/16940000, the i2c buses that parent checked children, and
  spmi main-pmic@4.  It also never checks that the single counted "okay"
  actually is uart0, treats legacy status="ok" (also "available" to
  of_device_is_available()) as not-okay, ignores nodes with no status at
  all (implicitly available), and checks regulator-always-on on exactly
  one of ~70 regulator nodes.

This checker enumerates *every* node instead of sampling:
  R1  exactly one explicit status="okay", and it is /soc/serial@11001000
      (uart0); uart1-uart3 present and disabled.
  R2  every other explicit status is exactly "disabled" ("ok", "fail",
      "", anything else fails closed).
  R3  implicit-okay guard: a node with both compatible and reg, no status,
      and no disabled ancestor is probeable by the kernel -> fail, unless
      it matches the structural allowlist (cpus, GIC, timer/psci/clocks).
  R4  reserved-memory: the four vendor dynamic pools present+disabled,
      pmsg@6ec00000 reg exact, and no LK-owned region described
      (scp_share / atf / tee / videolfb / framebuffer) -- the rule the
      build script comments on but never checks.
  R5  no regulator-always-on / regulator-boot-on anywhere in the tree.
  R6  /chosen must exist with the exact bootargs/stdout-path the
      xiaomi,rodin binding pins as const (earlycon mtk8250 on
      uart0 + console=ttyS0,921600n8, stdout serial0:921600n8)
      and /aliases serial0..serial3 resolve to uart0..uart3
      (deleting chosen, repointing serial0, silencing/moving the
      console or appending root=/init=/ramoops.* fails, not skips).
  R7  uart0 identity: reg exactly <0 0x11001000 0 0x1000> and
      compatible contains mediatek,mt6577-uart (the one okay node
      cannot be silently re-addressed under the same path).
  R8  anti-truncation floors on CLI runs: >=300 nodes, >=100
      disabled (real census 409 nodes / 165 status / 164 disabled
      + 1 okay), so a stub tree cannot pass by having no nodes.
  R9  provider cells (lane04 coord-0015): the DTS parser used to
      skip every #-property (regex without '#'), so
      #mediatek,larb-cells was invisible in DTS input and never
      audited in DTB input. Now: every mediatek,mt6899-smi-larb
      node carries #mediatek,larb-cells=<1> exactly and a unique
      mediatek,larb-id from the closed 35-id census (gaps
      6/10/24/31 forbidden), #mediatek,larb-cells on any other
      node fails, iommu nodes carry #iommu-cells=<1>, smi-common
      ids are exactly {0,1,2} with mt6991<->2. With floors (CLI /
      real tree) the census is exact: 35 larb + 4 iommu + 3
      common; without floors any such node present is still
      validated, so synthetic mutants fail too.
  R10 parent-bus cell sizes: /, /soc and /reserved-memory keep
      #address-cells/#size-cells=<2>/<2>, else the raw reg tuples
      pinned by R4/R7 reinterpret to different addresses while
      still comparing equal (e.g. /soc <1> makes uart0 addr 0).
  R3 also covers compatible-without-reg implicit nodes, and the
  DTS parser fails closed on /delete-node//delete-property/
  (which would otherwise erase a status in dtc but not here).
  R11 DTS comments are stripped string-aware: a "/*" inside a
      string literal does not open a comment in dtc, so stripping
      it as one would erase every node up to the next "*/" string
      (e.g. a status="okay" flip) from this checker only.
  R12 cell lists (reg + CELL_PROPS) must be plain numerals:
      dtc evaluates <0 ~0x11001000 0 0x1000> to a different
      address, but extracting only the numerals made it compare
      equal to the R4/R7/R9/R10 pins.  Operators/parens/labels
      in a pinned cell list fail closed.

Inputs (no dtc/fdtget dependency -- this VM has neither):
  *.dtb   parsed as a raw FDT blob (magic/bounds/tokens validated).
  *.dts   preprocessed DTS text (cpp output, e.g. mt6899-rodin.pre.dts);
          labels and &label overrides are resolved, last status wins,
          matching dtc merge semantics for status purposes.
  --audit-script PATH   additionally diff a build script's hardcoded
          fdtget path list against the real status-node census and fail
          if any status node is unchecked or any listed path is stale.

Exit 0 = pass, 1 = any violation / unreadable / malformed input.
"""
import argparse
import re
import struct
import sys

UART0 = "/soc/serial@11001000"
UARTS = ["/soc/serial@1100%d000" % i for i in range(1, 5)]
RESERVED_POOLS = [
    "/reserved-memory/mkp-kernel-code-protection-memory",
    "/reserved-memory/ccci-dpmaif-cache-memory",
    "/reserved-memory/ccci-dpmaif-nocache-memory",
    "/reserved-memory/ssmr-reserved-cma-memory",
]
PMSG = "/reserved-memory/pmsg@6ec00000"
PMSG_REG = (0, 0x6EC00000, 0, 0x410000)
UART0_REG = (0, 0x11001000, 0, 0x1000)
# Exact chosen contract, mirroring the const pins in
# Documentation/devicetree/bindings/arm/xiaomi,rodin.yaml.  The
# binding only gates dtbs_check on the DTS source; this checker is
# the gate for a built/LK-patched DTB, so a substring test here
# would let a blob carry console=ttynull, a wrong console/baud, or
# extra root=/init=/ramoops.* tokens next to the uart0 address.
BOOTARGS = ("earlycon=mtk8250,mmio32,0x11001000 "
            "console=ttyS0,921600n8")
STDOUT_PATHS = ("serial0:921600n8", UART0 + ":921600n8")
MIN_NODES, MIN_DISABLED = 300, 100
LARB_IDS = frozenset((0, 1, 2, 3, 4, 5, 7, 8, 9, 11, 12, 13, 14, 15,
                      16, 17, 18, 19, 20, 21, 22, 23, 25, 26, 27, 28,
                      29, 30, 32, 33, 34, 35, 36, 37, 38))
IOMMU_COMPATS = frozenset(("mediatek,mt6899-disp-iommu",
                           "mediatek,mt6899-mdp-iommu",
                           "mediatek,mt6899-apu-iommu0",
                           "mediatek,mt6899-apu-iommu1"))
CELL_PROPS = ("#mediatek,larb-cells", "#iommu-cells", "#clock-cells",
              "mediatek,larb-id", "mediatek,common-id",
              "#address-cells", "#size-cells")
LK_RESERVED_HINTS = ("scp_share", "scp-share", "atf", "tee", "videolfb",
                     "framebuffer", "lk-")
# Structural nodes that are legitimately available without a status:
# CPUs, the GIC, architected timer, PSCI, fixed clocks, root/soc/odm.
IMPLICIT_OK_ALLOW = [
    re.compile(r"^/$"), re.compile(r"^/soc$"), re.compile(r"^/odm$"),
    re.compile(r"^/cpus(/|$)"), re.compile(r"^/interrupt-controller@"),
    re.compile(r"^/timer$"), re.compile(r"^/psci$"),
    re.compile(r"^/clk(13|26)m$"), re.compile(r"^/ulposc$"), re.compile(r"^/aliases$"),
    re.compile(r"^/chosen$"), re.compile(r"^/memory@"),
    re.compile(r"^/reserved-memory(/|$)"), re.compile(r"^/thermal-zones(/|$)"),
    re.compile(r"^/__symbols__$"), re.compile(r"^/__fixups__$"),
    re.compile(r"^/__local_fixups__(/|$)"),
]


class Fail(Exception):
    pass


# ---------------------------------------------------------------- FDT input
def parse_dtb(data):
    if not isinstance(data, (bytes, bytearray)) or len(data) < 40:
        raise Fail("dtb: empty or shorter than FDT header")
    magic, totalsize, off_struct, off_strings, _off_rsv, _ver, _compat, \
        _boot_cpuid, size_strings, size_struct = struct.unpack(
            ">10I", bytes(data[:40]))
    if magic != 0xD00DFEED:
        raise Fail("dtb: bad magic %#010x" % magic)
    if totalsize > len(data) or totalsize < 40:
        raise Fail("dtb: totalsize %d vs file %d" % (totalsize, len(data)))
    if off_struct + size_struct > totalsize or \
            off_strings + size_strings > totalsize:
        raise Fail("dtb: struct/strings block out of bounds")
    strings = bytes(data[off_strings:off_strings + size_strings])

    def prop_name(off):
        if off >= len(strings):
            raise Fail("dtb: property name offset out of bounds")
        end = strings.find(b"\0", off)
        if end < 0:
            raise Fail("dtb: unterminated property name")
        return strings[off:end].decode("utf-8", "strict")

    nodes = {}
    stack = []
    pos, end_struct = off_struct, off_struct + size_struct
    seen_end = False
    while pos + 4 <= end_struct:
        (token,) = struct.unpack(">I", bytes(data[pos:pos + 4]))
        pos += 4
        if token == 1:  # BEGIN_NODE
            end = data.find(b"\0", pos, end_struct)
            if end < 0:
                raise Fail("dtb: unterminated node name")
            name = bytes(data[pos:end]).decode("utf-8", "strict")
            pos = (end + 4) & ~3
            if not stack:
                path = "/"
                if name not in ("", "/"):
                    raise Fail("dtb: root node named %r" % name)
            else:
                if not name or "/" in name:
                    raise Fail("dtb: bad node name %r" % name)
                path = stack[-1].rstrip("/") + "/" + name
            if path in nodes:
                raise Fail("dtb: duplicate node %s" % path)
            nodes[path] = {}
            stack.append(path)
        elif token == 2:  # END_NODE
            if not stack:
                raise Fail("dtb: END_NODE with empty stack")
            stack.pop()
        elif token == 3:  # PROP
            if not stack or pos + 8 > end_struct:
                raise Fail("dtb: PROP outside node / truncated")
            length, name_off = struct.unpack(
                ">2I", bytes(data[pos:pos + 8]))
            pos += 8
            if pos + length > end_struct:
                raise Fail("dtb: PROP value out of bounds")
            pname = prop_name(name_off)
            if pname in nodes[stack[-1]]:
                raise Fail("dtb: duplicate property %s on %s"
                           % (pname, stack[-1]))
            nodes[stack[-1]][pname] = bytes(data[pos:pos + length])
            pos = (pos + length + 3) & ~3
        elif token == 4:  # NOP
            continue
        elif token == 9:  # END
            seen_end = True
            break
        else:
            raise Fail("dtb: unknown token %d" % token)
    if not seen_end or stack or "/" not in nodes:
        raise Fail("dtb: truncated structure block")
    if any(data[totalsize:]):
        raise Fail("dtb: non-zero trailing bytes past totalsize")
    return nodes


def _dtb_str(raw):
    return raw.split(b"\0")[0].decode("utf-8", "strict")


def _dtb_cells(raw):
    if len(raw) % 4:
        raise Fail("dtb: cell property not multiple of 4 bytes")
    return struct.unpack(">%dI" % (len(raw) // 4), raw) if raw else ()


def normalise_dtb(nodes):
    out = {}
    for path, props in nodes.items():
        rec = {"props": set(props)}
        if "status" in props:
            raw = props["status"]
            if not raw.endswith(b"\0") or b"\0" in raw[:-1]:
                raise Fail("dtb: status on %s not a single string" % path)
            rec["status"] = _dtb_str(raw)
        if "compatible" in props:
            rec["compatible"] = [s.decode("utf-8", "strict") for s in
                                 props["compatible"].split(b"\0") if s]
        for i in range(4):
            key = "serial%d" % i
            if key in props:
                rec[key] = _dtb_str(props[key])
        if "reg" in props:
            rec["reg"] = _dtb_cells(props["reg"])
        for key in CELL_PROPS:
            if key in props:
                rec[key] = _dtb_cells(props[key])
        for key in ("stdout-path", "bootargs"):
            if key in props:
                rec[key] = _dtb_str(props[key])
        out[path] = rec
    return out


# ---------------------------------------------------------------- DTS input
def _strip_dts_comments(text):
    """Remove /* */ and // comments, honouring string literals.

    dtc lexes comments outside strings only; a naive regex strip
    treats note = "/*"; as a comment opener and silently drops
    every node until the next "*/", including a status flip.
    """
    out, i, n = [], 0, len(text)
    while i < n:
        ch = text[i]
        if ch == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            if j >= n:
                raise Fail("dts: unterminated string")
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith("/*", i):
            end = text.find("*/", i + 2)
            if end < 0:
                raise Fail("dts: unterminated comment")
            out.append(" ")
            i = end + 2
        elif text.startswith("//", i):
            end = text.find("\n", i + 2)
            i = n if end < 0 else end
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def parse_dts(text):
    if not isinstance(text, str) or not text.strip():
        raise Fail("dts: empty input")
    text = _strip_dts_comments(text)
    if re.search(r"/(delete-node|delete-property|plugin)/", text):
        raise Fail("dts: /delete-*/ or /plugin/ not modelled; fail closed")
    text = re.sub(r"^#.*$", "", text, flags=re.M)
    parts, cur, inq = [], "", False
    for ch in text:
        if ch == '"':
            inq = not inq
        if not inq and ch in "{};":
            parts.append((cur.strip(), ch))
            cur = ""
        else:
            cur += ch
    if inq:
        raise Fail("dts: unterminated string")
    nodes, labels, stack = {}, {}, []
    for stmt, delim in parts:
        if delim == "{":
            s = stmt.split(";")[-1].strip()
            if s == "/" or s.endswith("/dts-v1/"):
                stack.append("/")
                nodes.setdefault("/", {"props": set()})
            elif s.startswith("&"):
                lab = s[1:].strip()
                if lab not in labels:
                    raise Fail("dts: override of unknown label &%s" % lab)
                stack.append(labels[lab])
                nodes.setdefault(labels[lab], {"props": set()})
            else:
                m = re.match(r"(?:([\w-]+)\s*:\s*)?([\w@,.\-+]+)$", s)
                if not m:
                    raise Fail("dts: unparsable node header %r" % s[:80])
                lab, name = m.groups()
                parent = stack[-1] if stack else "/"
                path = parent.rstrip("/") + "/" + name
                stack.append(path)
                nodes.setdefault(path, {"props": set()})
                if lab:
                    if lab in labels and labels[lab] != path:
                        raise Fail("dts: label %s redefined %s -> %s"
                                   % (lab, labels[lab], path))
                    labels[lab] = path
        elif delim == "}":
            if not stack:
                raise Fail("dts: unbalanced closing brace")
            stack.pop()
        else:  # ';'
            if not stack or not stmt:
                continue
            rec = nodes.setdefault(stack[-1], {"props": set()})
            # dtc allows a label before a property definition
            # (flip: status = "okay";), and the labelled assignment
            # still wins in the DTB.  Strip the label, or the whole
            # statement falls through the property regex below and a
            # status/regulator/bootargs override is silently dropped.
            stmt = re.sub(r"^[\w-]+\s*:\s*", "", stmt, count=1)
            m = re.match(r"([#\w,.\-+]+)\s*(?:=(.*))?$", stmt,
                         flags=re.S)
            if not m:
                raise Fail("dts: unparsable property %r at %s"
                           % (stmt[:80], stack[-1]))
            prop, val = m.group(1), (m.group(2) or "").strip()
            rec["props"].add(prop)
            if prop == "status":
                sm = re.fullmatch(r'"([^"]*)"', val)
                if not sm:
                    raise Fail("dts: non-string status at %s" % stack[-1])
                rec["status"] = sm.group(1)  # last assignment wins
            elif prop == "reg" or prop in CELL_PROPS:
                # dtc cell lists are expressions: <0 ~0x11001000 0
                # 0x1000> and <0 -0x11001000 0 0x1000> are valid and
                # address elsewhere, but a findall of the numerals
                # drops the operator and the tuple still compares
                # equal to the R4/R7/R9/R10 pins (fail-open).
                # Only plain numeral cell groups are provable;
                # anything else (operator, parens, label, macro)
                # fails closed.
                if not re.fullmatch(
                        r"(?:<\s*(?:0[xX][0-9a-fA-F]+|\d+)"
                        r"(?:[\s,]+(?:0[xX][0-9a-fA-F]+|\d+))*\s*>"
                        r"\s*,?\s*)+", val):
                    raise Fail("dts: non-plain cell list for %s at %s: "
                               "%r" % (prop, stack[-1], val[:80]))
                cells = re.findall(r"0[xX][0-9a-fA-F]+|\d+", val)
                rec[prop] = tuple(int(c, 0) for c in cells)
            elif prop in ("stdout-path", "bootargs"):
                sm = re.search(r'"([^"]*)"', val)
                if sm:
                    rec[prop] = sm.group(1)
            elif prop == "compatible":
                rec["compatible"] = re.findall(r'"([^"]*)"', val)
            elif re.fullmatch(r"serial[0-3]", prop):
                rec[prop] = val.strip()  # &uartN label or quoted path
    if stack or "/" not in nodes:
        raise Fail("dts: unbalanced braces / no root node")
    return nodes


# ------------------------------------------------------------------- checks
def check(nodes, floors=False):
    """Return list of violation strings (empty = pass)."""
    bad = []
    if floors and len(nodes) < MIN_NODES:
        bad.append("R8 only %d nodes, want >=%d (truncated/stub tree?)"
                   % (len(nodes), MIN_NODES))
    status = {p: r["status"] for p, r in nodes.items() if "status" in r}
    okay = sorted(p for p, s in status.items() if s == "okay")
    if okay != [UART0]:
        bad.append("R1 explicit okay nodes %r, want exactly [%s]"
                   % (okay, UART0))
    for path in UARTS:
        if path not in nodes:
            bad.append("R1 uart node missing: %s" % path)
        elif path != UART0 and status.get(path) != "disabled":
            bad.append("R1 %s status=%r, want disabled"
                       % (path, status.get(path)))
    if floors and sum(1 for s in status.values()
                      if s == "disabled") < MIN_DISABLED:
        bad.append("R8 disabled census below floor %d" % MIN_DISABLED)
    for path, st in sorted(status.items()):
        if st not in ("okay", "disabled"):
            bad.append("R2 %s status=%r (only okay/disabled allowed; "
                       "'ok' also probes)" % (path, st))

    def ancestor_disabled(path):
        parts = path.split("/")
        return any(status.get("/".join(parts[:i])) == "disabled"
                   for i in range(2, len(parts)))

    for path, rec in sorted(nodes.items()):
        if "status" in rec or ancestor_disabled(path):
            continue
        if "compatible" in rec["props"] and not any(
                rx.search(path) for rx in IMPLICIT_OK_ALLOW):
            bad.append("R3 implicit-okay node (compatible, no status, "
                       "reg=%s): %s" % ("reg" in rec["props"], path))
        for prop in ("regulator-always-on", "regulator-boot-on"):
            if prop in rec["props"]:
                bad.append("R5 %s present on %s" % (prop, path))
    # R5 also under disabled parents: the property must not exist at all,
    # so a later parent flip cannot silently power a rail.
    for path, rec in sorted(nodes.items()):
        if ancestor_disabled(path) or "status" in rec:
            for prop in ("regulator-always-on", "regulator-boot-on"):
                if prop in rec["props"]:
                    bad.append("R5 %s present on %s" % (prop, path))
    for pool in RESERVED_POOLS:
        if status.get(pool) != "disabled":
            bad.append("R4 reserved pool %s status=%r, want disabled"
                       % (pool, status.get(pool)))
    if PMSG not in nodes:
        bad.append("R4 %s missing" % PMSG)
    elif tuple(nodes[PMSG].get("reg", ())) != PMSG_REG:
        bad.append("R4 %s reg=%r, want %r"
                   % (PMSG, nodes[PMSG].get("reg"), PMSG_REG))
    for path in nodes:
        if path.startswith("/reserved-memory/") and path != PMSG and \
                any(h in path.rsplit("/", 1)[-1] for h in LK_RESERVED_HINTS):
            bad.append("R4 LK-owned reserved region described: %s" % path)
    chosen = nodes.get("/chosen")
    if chosen is None:
        bad.append("R6 /chosen missing")
    else:
        if chosen.get("stdout-path") not in STDOUT_PATHS:
            bad.append("R6 chosen stdout-path=%r, want %r"
                       % (chosen.get("stdout-path"), STDOUT_PATHS[0]))
        if chosen.get("bootargs") != BOOTARGS:
            bad.append("R6 chosen bootargs=%r, want exact %r"
                       % (chosen.get("bootargs"), BOOTARGS))
    aliases = nodes.get("/aliases", {})
    for i in range(4):
        want = ("/soc/serial@1100%d000" % (i + 1), "&uart%d" % i,
                '"/soc/serial@1100%d000"' % (i + 1))
        if aliases.get("serial%d" % i) not in want:
            bad.append("R6 aliases serial%d=%r, want uart%d %s"
                       % (i, aliases.get("serial%d" % i), i, want[0]))
    uart0 = nodes.get(UART0, {})
    if tuple(uart0.get("reg", ())) != UART0_REG:
        bad.append("R7 uart0 reg=%r, want %r"
                   % (uart0.get("reg"), UART0_REG))
    if "mediatek,mt6577-uart" not in uart0.get("compatible", []):
        bad.append("R7 uart0 compatible=%r, want mediatek,mt6577-uart"
                   % uart0.get("compatible"))
    # R10: R4/R7 pin raw reg cell tuples; they only mean the pinned
    # addresses while the parent buses keep 2/2 cell sizes.  Flipping
    # /soc #address-cells to <1> reinterprets uart0 reg as addr 0 /
    # size 0x11001000 with the tuple unchanged.  Present-but-wrong
    # fails always; missing fails under floors (real tree), so
    # synthetic trees without the props still pass.
    for bus in ("/", "/soc", "/reserved-memory"):
        rec = nodes.get(bus, {})
        for prop in ("#address-cells", "#size-cells"):
            if prop in rec.get("props", ()) or floors:
                if tuple(rec.get(prop, ())) != (2,):
                    bad.append("R10 %s %s=%r, want (2,)"
                               % (bus, prop, rec.get(prop)))
    # R9 provider cells: larb/iommu/common (ver docstring)
    larb_ids, common_ids = [], []
    n_larb = n_iommu = n_common = 0
    for path, rec in sorted(nodes.items()):
        compats = rec.get("compatible", [])
        is_larb = "mediatek,mt6899-smi-larb" in compats
        if "#mediatek,larb-cells" in rec["props"] and not is_larb:
            bad.append("R9 %s: #mediatek,larb-cells fora de no "
                       "smi-larb" % path)
        if is_larb:
            n_larb += 1
            if tuple(rec.get("#mediatek,larb-cells", ())) != (1,):
                bad.append("R9 %s: #mediatek,larb-cells=%r, want "
                           "(1,)" % (path,
                                     rec.get("#mediatek,larb-cells")))
            lid = tuple(rec.get("mediatek,larb-id", ()))
            if len(lid) != 1 or lid[0] not in LARB_IDS:
                bad.append("R9 %s: mediatek,larb-id=%r fora do "
                           "censo fechado de 35" % (path, lid))
            else:
                larb_ids.append(lid[0])
        if IOMMU_COMPATS & set(compats):
            n_iommu += 1
            if tuple(rec.get("#iommu-cells", ())) != (1,):
                bad.append("R9 %s: #iommu-cells=%r, want (1,)"
                           % (path, rec.get("#iommu-cells")))
        if compats and compats[0] in ("mediatek,mt6899-smi-common",
                                      "mediatek,mt6991-smi-common"):
            n_common += 1
            cid = tuple(rec.get("mediatek,common-id", ()))
            if len(cid) != 1 or cid[0] not in (0, 1, 2):
                bad.append("R9 %s: mediatek,common-id=%r, want "
                           "0/1/2" % (path, cid))
            else:
                common_ids.append(cid[0])
                if (compats[0] == "mediatek,mt6991-smi-common") \
                        != (cid[0] == 2):
                    bad.append("R9 %s: mt6991<->common-id 2 "
                               "quebrado (%s id %d)"
                               % (path, compats[0], cid[0]))
    if len(larb_ids) != len(set(larb_ids)):
        bad.append("R9 larb-id duplicado: %r" % sorted(larb_ids))
    if floors:
        if (n_larb, n_iommu, n_common) != (35, 4, 3):
            bad.append("R9 censo larb/iommu/common = %d/%d/%d, "
                       "want 35/4/3" % (n_larb, n_iommu, n_common))
        if set(larb_ids) != set(LARB_IDS):
            bad.append("R9 larb-ids %r != censo fechado de 35"
                       % sorted(larb_ids))
        if sorted(common_ids) != [0, 1, 2]:
            bad.append("R9 common-ids %r != [0, 1, 2]"
                       % sorted(common_ids))
    return bad


def audit_script(script_text, nodes):
    """Diff a build script's hardcoded fdtget list vs the status census."""
    status_paths = {p for p, r in nodes.items() if "status" in r}
    for line in script_text.splitlines():
        code = line.split("#", 1)[0]
        if re.search(r"(check-rodin-status-coverage|"
                     r"check-rodin-dtb-status)\.py", code) and \
                ("$dtb" in code or "$pre" in code):
            return set(status_paths), [], []  # total-tree delegation
    listed = set()
    for m in re.finditer(r"for path in ([^;]+); do", script_text, re.S):
        listed.update(t for t in m.group(1).split() if t.startswith("/"))
    # uart loop + reserved-memory loop are spelled differently in the script
    if "serial@1100" in script_text:
        listed.update(UARTS)
    listed.update(p for p in RESERVED_POOLS if p in script_text)
    unchecked = sorted(status_paths - listed)
    stale = sorted(listed - status_paths)
    return listed, unchecked, stale


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("input", help="compiled .dtb or preprocessed .dts")
    ap.add_argument("--audit-script", metavar="PATH",
                    help="also fail if this script's hardcoded path list "
                         "does not cover every status node")
    args = ap.parse_args(argv)
    try:
        with open(args.input, "rb") as fh:
            data = fh.read()
        if data[:4] == b"\xd0\x0d\xfe\xed" or args.input.endswith(".dtb"):
            nodes = normalise_dtb(parse_dtb(data))
            kind = "dtb"
        else:
            nodes = parse_dts(data.decode("utf-8", "strict"))
            kind = "dts"
    except (OSError, UnicodeDecodeError, Fail) as exc:
        print("FAIL: %s" % exc, file=sys.stderr)
        return 1
    status = {p: r["status"] for p, r in nodes.items() if "status" in r}
    print("%s: %d nodes, %d with status (%d disabled, %d okay)"
          % (kind, len(nodes), len(status),
             sum(1 for s in status.values() if s == "disabled"),
             sum(1 for s in status.values() if s == "okay")))
    bad = check(nodes, floors=True)
    if args.audit_script:
        try:
            with open(args.audit_script) as fh:
                listed, unchecked, stale = audit_script(fh.read(), nodes)
        except OSError as exc:
            print("FAIL: %s" % exc, file=sys.stderr)
            return 1
        print("audit: script lists %d paths, census %d status nodes, "
              "unchecked %d, stale %d"
              % (len(listed), len(status), len(unchecked), len(stale)))
        for path in unchecked:
            bad.append("COVERAGE status node not checked by script: %s" % path)
        for path in stale:
            bad.append("COVERAGE script lists non-status/missing node: %s"
                       % path)
    for line in bad:
        print("FAIL: %s" % line, file=sys.stderr)
    if bad:
        return 1
    print("verify OK: exactly 1 okay node (%s), all %d other status nodes "
          "disabled, no implicit-okay/regulator/reserved violations"
          % (UART0, len(status) - 1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
